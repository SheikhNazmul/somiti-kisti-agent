from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dates import today_dhaka
from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.modules.areas import repositories as area_repositories
from app.modules.members import repositories
from app.modules.members.models import AccountType, Member, MemberStatus
from app.modules.installments import repositories as installment_repositories
from app.modules.installments import services as installment_services
from app.modules.settings import services as settings_services
from app.modules.users.dependencies import user_can_access_area
from app.modules.users.models import User, UserRole
from app.modules.members.schemas import (
    MemberBalanceOut,
    MemberCreate,
    MemberUpdate,
)

LOAN_TYPES = {AccountType.loan, AccountType.both}
GATA_TYPES = {AccountType.gata, AccountType.both}


async def create_member(
    session: AsyncSession, actor: User, data: MemberCreate
) -> Member:
    """Add a member: an admin's member is active at once, a manager's
    is a proposal that waits for an admin's approval."""
    area = await area_repositories.get_area_by_id(session, data.area_id)
    if area is None:
        raise NotFoundError("Area not found")
    if actor.role != UserRole.admin and not user_can_access_area(
        actor, data.area_id
    ):
        raise ForbiddenError("You cannot add members outside your areas")
    existing = await repositories.get_member_by_phone(session, data.phone)
    if existing is not None:
        raise ConflictError("A member with this phone already exists")
    member = Member(
        full_name=data.full_name,
        name_bn=data.name_bn,
        phone=data.phone,
        nid_last4=data.nid_last4,
        area_id=data.area_id,
        account_type=data.account_type,
        joined_on=data.joined_on,
        status=(
            MemberStatus.active
            if actor.role == UserRole.admin
            else MemberStatus.pending
        ),
        created_by=actor.id,
    )
    return await repositories.create_member(session, member)


async def get_member(
    session: AsyncSession, member_id: int, viewer: User | None = None
) -> Member:
    member = await repositories.get_member_by_id(session, member_id)
    if member is None:
        raise NotFoundError("Member not found")
    if viewer is not None and not user_can_access_area(viewer, member.area_id):
        raise ForbiddenError("You do not cover this member's area")
    return member


async def list_members(
    session: AsyncSession,
    search: str | None = None,
    area_id: int | None = None,
    account_type: AccountType | None = None,
    limit: int = 50,
    offset: int = 0,
    status: MemberStatus | None = None,
    viewer: User | None = None,
) -> list[Member]:
    # No viewer (internal callers such as the chat tools) and
    # collectors see active members only; a manager also sees his
    # own proposals; an admin sees everyone.
    only_active = viewer is None or viewer.role == UserRole.collector
    include_own_for = (
        viewer.id
        if viewer is not None and viewer.role == UserRole.manager
        else None
    )
    restrict_area_ids = (
        list(viewer.area_ids)
        if viewer is not None and viewer.role != UserRole.admin
        else None
    )
    return await repositories.list_members(
        session,
        search=search,
        area_id=area_id,
        account_type=account_type,
        limit=limit,
        offset=offset,
        status=status,
        only_active=only_active,
        include_own_for=include_own_for,
        restrict_area_ids=restrict_area_ids,
    )


async def approve_member(session: AsyncSession, member_id: int) -> Member:
    member = await get_member(session, member_id)
    if member.status != MemberStatus.pending:
        raise ConflictError("This member is not waiting for approval")
    member.status = MemberStatus.active
    await session.flush()
    await session.refresh(member)
    return member


async def reject_member(session: AsyncSession, member_id: int) -> Member:
    member = await get_member(session, member_id)
    if member.status != MemberStatus.pending:
        raise ConflictError("This member is not waiting for approval")
    member.status = MemberStatus.rejected
    await session.flush()
    await session.refresh(member)
    return member


async def update_member(
    session: AsyncSession, member_id: int, data: MemberUpdate
) -> Member:
    member = await get_member(session, member_id)
    if data.phone is not None and data.phone != member.phone:
        existing = await repositories.get_member_by_phone(session, data.phone)
        if existing is not None:
            raise ConflictError("A member with this phone already exists")
        member.phone = data.phone
    if data.area_id is not None and data.area_id != member.area_id:
        area = await area_repositories.get_area_by_id(session, data.area_id)
        if area is None:
            raise NotFoundError("Area not found")
        member.area_id = data.area_id
    for field in ("full_name", "name_bn", "nid_last4", "joined_on", "is_active"):
        value = getattr(data, field)
        if value is not None:
            setattr(member, field, value)
    await session.flush()
    await session.refresh(member)
    return member


async def delete_member(session: AsyncSession, member_id: int) -> None:
    member = await get_member(session, member_id)
    # Deleting a member cascades to their loans, payments, circle
    # history, complaints and SMS logs. A member with any history is
    # kept — reject the proposal or leave the record — never erased.
    history = await repositories.count_member_history(session, member.id)
    if any(history.values()):
        raise ConflictError(
            "This member has loans, payments or messages and "
            "cannot be deleted"
        )
    await repositories.delete_member(session, member)


async def change_account_type(
    session: AsyncSession, member_id: int, new_type: AccountType
) -> Member:
    member = await get_member(session, member_id)
    current = member.account_type
    if new_type == current:
        return member
    drops_loan = current in LOAN_TYPES and new_type not in LOAN_TYPES
    drops_gata = current in GATA_TYPES and new_type not in GATA_TYPES
    if drops_gata and await repositories.is_in_running_gata(session, member_id):
        raise ConflictError(
            "Member is in a running gata group and cannot leave gata"
        )
    if drops_loan and await repositories.has_active_loan(session, member_id):
        raise ConflictError(
            "Member has an active loan and cannot leave loan"
        )
    member.account_type = new_type
    await session.flush()
    await session.refresh(member)
    return member


async def get_balance(
    session: AsyncSession, member_id: int, viewer: User | None = None
) -> MemberBalanceOut:
    await get_member(session, member_id, viewer=viewer)
    total, paid = await repositories.loan_balance(session, member_id)
    # Assess any fee that has fallen due (it is stored from then
    # on), then report what is still unpaid — a fee no longer
    # vanishes when the installment itself gets paid.
    settings = await settings_services.get_settings(session)
    today = today_dhaka()
    for row in await repositories.unpaid_installments_for_member(
        session, member_id
    ):
        await installment_services.assess_late_fee(
            session, row, settings=settings, today=today
        )
    late_fee_total = (
        await installment_repositories.fee_outstanding_for_member(
            session, member_id
        )
    )
    return MemberBalanceOut(
        member_id=member_id,
        loan_total=total,
        total_paid=paid,
        remaining=total - paid,
        late_fee_total=late_fee_total,
    )
