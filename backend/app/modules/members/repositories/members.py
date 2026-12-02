import uuid
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.gata.models import GataGroup, GataGroupStatus, GataMember
from app.modules.installments.models import Installment
from app.modules.loans.models import Loan
from app.modules.complaints.models import Complaint
from app.modules.gata.models import GataPayment
from app.modules.reminders.models import SmsLog
from app.modules.members.models import AccountType, Member, MemberStatus


async def get_member_by_id(
    session: AsyncSession, member_id: int
) -> Member | None:
    return await session.get(Member, member_id)


async def get_members_by_ids(
    session: AsyncSession, member_ids
) -> dict[int, Member]:
    """Many members in one query, keyed by id — the batch form of
    get_member_by_id, for lists that would otherwise query per row."""
    ids = set(member_ids)
    if not ids:
        return {}
    result = await session.execute(select(Member).where(Member.id.in_(ids)))
    return {member.id: member for member in result.scalars().all()}


async def get_member_by_phone(
    session: AsyncSession, phone: str
) -> Member | None:
    return await session.scalar(select(Member).where(Member.phone == phone))


async def list_members(
    session: AsyncSession,
    search: str | None = None,
    area_id: int | None = None,
    account_type: AccountType | None = None,
    limit: int = 50,
    offset: int = 0,
    status: MemberStatus | None = None,
    only_active: bool = False,
    include_own_for: uuid.UUID | None = None,
    restrict_area_ids: list[int] | None = None,
) -> list[Member]:
    query = select(Member)
    # Who may see not-yet-approved members: an admin sees everyone
    # (no visibility filter); a manager also sees his own proposals
    # (include_own_for); everyone else sees active members only.
    if only_active:
        query = query.where(Member.status == MemberStatus.active)
    elif include_own_for is not None:
        query = query.where(
            or_(
                Member.status == MemberStatus.active,
                Member.created_by == include_own_for,
            )
        )
    if search:
        pattern = f"%{search}%"
        query = query.where(
            or_(
                Member.full_name.ilike(pattern),
                Member.name_bn.ilike(pattern),
                Member.phone.ilike(pattern),
            )
        )
    if restrict_area_ids is not None:
        area_cond = Member.area_id.in_(restrict_area_ids)
        if include_own_for is not None:
            area_cond = or_(
                area_cond, Member.created_by == include_own_for
            )
        query = query.where(area_cond)
    if area_id is not None:
        query = query.where(Member.area_id == area_id)
    if account_type is not None:
        query = query.where(Member.account_type == account_type)
    if status is not None:
        query = query.where(Member.status == status)
    query = query.order_by(Member.id).limit(limit).offset(offset)
    result = await session.scalars(query)
    return list(result.all())


async def create_member(session: AsyncSession, member: Member) -> Member:
    session.add(member)
    await session.flush()
    await session.refresh(member)
    return member


async def delete_member(session: AsyncSession, member: Member) -> None:
    await session.delete(member)
    await session.flush()


async def has_active_loan(session: AsyncSession, member_id: int) -> bool:
    loan_id = await session.scalar(
        select(Loan.id).where(
            Loan.member_id == member_id, Loan.status == LoanStatus.active
        )
    )
    return loan_id is not None


async def is_in_running_gata(session: AsyncSession, member_id: int) -> bool:
    gata_member_id = await session.scalar(
        select(GataMember.id)
        .join(GataGroup, GataMember.group_id == GataGroup.id)
        .where(
            GataMember.member_id == member_id,
            GataGroup.status == GataGroupStatus.running,
        )
    )
    return gata_member_id is not None


async def loan_balance(
    session: AsyncSession, member_id: int
) -> tuple[Decimal, Decimal]:
    total = await session.scalar(
        select(func.coalesce(func.sum(Loan.total_payable), 0)).where(
            Loan.member_id == member_id
        )
    )
    paid = await session.scalar(
        select(func.coalesce(func.sum(Installment.amount_paid), 0))
        .join(Loan, Installment.loan_id == Loan.id)
        .where(Loan.member_id == member_id)
    )
    return Decimal(total), Decimal(paid)


async def unpaid_installments_for_member(
    session: AsyncSession, member_id: int
) -> list[Installment]:
    return list(
        await session.scalars(
            select(Installment)
            .join(Loan, Installment.loan_id == Loan.id)
            .where(
                Loan.member_id == member_id,
                Installment.amount_paid < Installment.amount_due,
            )
        )
    )


async def count_member_history(
    session: AsyncSession, member_id: int
) -> dict[str, int]:
    """How many records would be lost if this member were deleted:
    loans, circle payments, complaints and SMS logs."""
    async def _count(model, column) -> int:
        total = await session.scalar(
            select(func.count(model.id)).where(column == member_id)
        )
        return int(total or 0)

    return {
        "loans": await _count(Loan, Loan.member_id),
        "gata_payments": await _count(GataPayment, GataPayment.member_id),
        "complaints": await _count(Complaint, Complaint.member_id),
        "sms_logs": await _count(SmsLog, SmsLog.member_id),
    }
