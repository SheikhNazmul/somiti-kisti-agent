from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.installments.models import Installment, InstallmentPayment
from app.modules.loans.models import Loan
from app.modules.members.models import Member


async def get_installment_by_id(
    session: AsyncSession, installment_id: int
) -> Installment | None:
    return await session.get(Installment, installment_id)


async def get_installment_for_update(
    session: AsyncSession, installment_id: int
) -> Installment | None:
    """The same row under a SELECT ... FOR UPDATE lock, so two
    payments arriving at the same moment queue up instead of both
    reading the same amount_paid and one overwriting the other."""
    return await session.scalar(
        select(Installment)
        .where(Installment.id == installment_id)
        .with_for_update()
    )


async def list_due(
    session: AsyncSession,
    on_date: date,
    area_id: int | None = None,
    area_ids: list[int] | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> list[Installment]:
    query = (
        select(Installment)
        .join(Loan, Installment.loan_id == Loan.id)
        .where(
            Installment.due_date <= on_date,
            Installment.amount_paid < Installment.amount_due,
        )
    )
    if area_id is not None or area_ids is not None:
        query = query.join(Member, Loan.member_id == Member.id)
    if area_id is not None:
        query = query.where(Member.area_id == area_id)
    if area_ids is not None:
        query = query.where(Member.area_id.in_(area_ids))
    query = query.order_by(Installment.due_date, Installment.id).offset(offset)
    if limit is not None:
        query = query.limit(limit)
    result = await session.scalars(query)
    return list(result.all())


async def count_unpaid_for_loan(session: AsyncSession, loan_id: int) -> int:
    result = await session.scalars(
        select(Installment).where(
            Installment.loan_id == loan_id,
            Installment.amount_paid < Installment.amount_due,
        )
    )
    return len(result.all())


async def list_installments_for_loan(
    session: AsyncSession, loan_id: int
) -> list[Installment]:
    result = await session.scalars(
        select(Installment)
        .where(Installment.loan_id == loan_id)
        .order_by(Installment.number)
    )
    return list(result.all())


async def fee_outstanding_for_loan(
    session: AsyncSession, loan_id: int
) -> Decimal:
    total = await session.scalar(
        select(
            func.coalesce(
                func.sum(
                    Installment.late_fee_charged - Installment.late_fee_paid
                ),
                0,
            )
        ).where(
            Installment.loan_id == loan_id,
            Installment.late_fee_charged.is_not(None),
        )
    )
    return Decimal(total)


async def fee_outstanding_for_member(
    session: AsyncSession, member_id: int
) -> Decimal:
    total = await session.scalar(
        select(
            func.coalesce(
                func.sum(
                    Installment.late_fee_charged - Installment.late_fee_paid
                ),
                0,
            )
        )
        .join(Loan, Installment.loan_id == Loan.id)
        .where(
            Loan.member_id == member_id,
            Installment.late_fee_charged.is_not(None),
        )
    )
    return Decimal(total)


async def count_payments_for_loan(
    session: AsyncSession, loan_id: int
) -> int:
    total = await session.scalar(
        select(func.count(InstallmentPayment.id))
        .join(Installment, InstallmentPayment.installment_id == Installment.id)
        .where(Installment.loan_id == loan_id)
    )
    return int(total or 0)


async def sum_collected_between(
    session: AsyncSession, start: date, end: date
) -> tuple[Decimal, int]:
    """Total installment money collected between two dates, and how
    many payments were taken in that period — read from the payment
    ledger, so partial payments count on the day they were taken."""
    result = await session.execute(
        select(
            func.coalesce(func.sum(InstallmentPayment.amount), 0),
            func.count(),
        ).where(
            InstallmentPayment.paid_on >= start,
            InstallmentPayment.paid_on <= end,
        )
    )
    total, count = result.one()
    return Decimal(total), count


async def add_payment(
    session: AsyncSession, payment: InstallmentPayment
) -> InstallmentPayment:
    session.add(payment)
    await session.flush()
    return payment


async def list_payments_for_member(
    session: AsyncSession,
    member_id: int,
    limit: int | None = None,
    offset: int = 0,
) -> list[tuple[InstallmentPayment, int]]:
    """The member's payment ledger, oldest first, each row paired
    with its installment number."""
    query = (
        select(InstallmentPayment, Installment.number)
        .join(Installment, InstallmentPayment.installment_id == Installment.id)
        .join(Loan, Installment.loan_id == Loan.id)
        .where(Loan.member_id == member_id)
        .order_by(InstallmentPayment.paid_on, InstallmentPayment.id)
        .offset(offset)
    )
    if limit is not None:
        query = query.limit(limit)
    result = await session.execute(query)
    return [(row[0], row[1]) for row in result.all()]


async def sum_collected_by_user_between(
    session: AsyncSession, user_id, start: date, end: date
) -> tuple[Decimal, int]:
    """One collector's own installment collections in a period, from
    the payment ledger."""
    result = await session.execute(
        select(
            func.coalesce(func.sum(InstallmentPayment.amount), 0),
            func.count(),
        ).where(
            InstallmentPayment.collected_by == user_id,
            InstallmentPayment.paid_on >= start,
            InstallmentPayment.paid_on <= end,
        )
    )
    total, count = result.one()
    return Decimal(total), count
