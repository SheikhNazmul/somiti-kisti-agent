from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.dates import today_dhaka
from app.core.errors import ConflictError, UnauthorizedError
from app.core.security import hash_password, verify_password
from app.modules.areas import repositories as area_repositories
from app.modules.gata import services as gata_services
from app.modules.installments import services as installment_services
from app.modules.installments.schemas import InstallmentOut
from app.modules.loans import services as loan_services
from app.modules.loans.schemas import LoanOut
from app.modules.members import repositories as member_repositories
from app.modules.members import services as member_services
from app.modules.members.models import Member, MemberStatus
from app.modules.members.schemas import MemberOut
from app.modules.portal import repositories
from app.modules.portal.schemas import (
    PortalChangePassword,
    PortalGroupOut,
    PortalLogin,
    PortalMeOut,
    PortalSetPassword,
    PortalWinningOut,
)

__all__ = [
    "change_password",
    "login",
    "my_passbook",
    "set_password",
]


def _enum_value(value) -> str:
    return str(getattr(value, "value", value))


def _member_token(member_id: int) -> str:
    """A JWT the staff dependency cannot accept: its subject is
    'member:<id>', not a user UUID, so a member token never opens a
    staff endpoint."""
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.JWT_EXPIRE_MINUTES
    )
    payload = {"sub": f"member:{member_id}", "kind": "member", "exp": expire}
    return jwt.encode(
        payload,
        settings.JWT_SECRET.get_secret_value(),
        algorithm=settings.JWT_ALGORITHM,
    )


async def set_password(session: AsyncSession, data: PortalSetPassword) -> None:
    """First-time setup. One generic error covers an unknown phone, a
    wrong NID and a not-yet-approved member, so the endpoint cannot be
    used to probe which phone numbers belong to members."""
    member = await member_repositories.get_member_by_phone(session, data.phone)
    if (
        member is None
        or member.nid_last4 != data.nid_last4
        or member.status != MemberStatus.active
        or not member.is_active
    ):
        raise UnauthorizedError(
            "Phone number or NID does not match our records"
        )
    if member.password_hash:
        raise ConflictError(
            "Password already set. Log in, or ask the somiti office for help."
        )
    member.password_hash = hash_password(data.new_password)
    await session.flush()


async def login(session: AsyncSession, data: PortalLogin) -> str:
    member = await member_repositories.get_member_by_phone(session, data.phone)
    if (
        member is None
        or not member.password_hash
        or member.status != MemberStatus.active
        or not member.is_active
        or not verify_password(data.password, member.password_hash)
    ):
        raise UnauthorizedError("Phone number or password is incorrect")
    return _member_token(member.id)


async def change_password(
    session: AsyncSession, member: Member, data: PortalChangePassword
) -> None:
    if not member.password_hash or not verify_password(
        data.old_password, member.password_hash
    ):
        raise UnauthorizedError("Current password is incorrect")
    member.password_hash = hash_password(data.new_password)
    await session.flush()


async def my_passbook(session: AsyncSession, member: Member) -> PortalMeOut:
    """The member's own statement, composed from the same services the
    staff pages use — the numbers can never disagree."""
    balance = await member_services.get_balance(session, member.id)
    loans = await loan_services.list_loans(
        session, member_id=member.id, limit=200
    )
    loan_ids = {loan.id for loan in loans}
    due = [
        row
        for row in await installment_services.list_due(
            session, on_date=today_dhaka()
        )
        if row.loan_id in loan_ids
    ]
    area = await area_repositories.get_area_by_id(session, member.area_id)

    groups: list[PortalGroupOut] = []
    winnings: list[PortalWinningOut] = []
    for group in await repositories.list_member_groups(session, member.id):
        status = await gata_services.get_status(session, group.id)
        groups.append(
            PortalGroupOut(
                group_id=group.id,
                name=group.name,
                amount=group.amount,
                frequency=_enum_value(group.frequency),
                status=_enum_value(group.status),
                current_round=status.current_round,
                total_rounds=status.total_rounds,
                paid_this_round=member.id in status.paid_member_ids,
            )
        )
        for row in await gata_services.list_payout_history(session, group.id):
            if row.winner_member_id == member.id:
                winnings.append(
                    PortalWinningOut(
                        group_id=group.id,
                        group_name=group.name,
                        round_number=row.round_number,
                        amount=row.amount,
                        payment_method=(
                            _enum_value(row.payment_method)
                            if row.payment_method is not None
                            else None
                        ),
                        paid_on=row.paid_on,
                    )
                )

    return PortalMeOut(
        member=MemberOut.model_validate(member),
        area_name=area.name if area is not None else None,
        balance=balance,
        loans=[LoanOut.model_validate(loan) for loan in loans],
        due_installments=[
            InstallmentOut.model_validate(row) for row in due
        ],
        groups=groups,
        winnings=winnings,
    )
