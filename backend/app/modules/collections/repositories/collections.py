import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.gata.models import GataPayment
from app.modules.installments.models import Installment, InstallmentPayment
from app.modules.loans.models import Loan
from app.modules.members.models import Member
from app.modules.users.models import User, UserRole
from app.modules.users.models.users import user_areas


async def collected_by_user_between(
    session: AsyncSession, user_id: uuid.UUID, start: date, end: date
) -> Decimal:
    installments = await session.scalar(
        select(func.coalesce(func.sum(InstallmentPayment.amount), 0)).where(
            InstallmentPayment.collected_by == user_id,
            InstallmentPayment.paid_on >= start,
            InstallmentPayment.paid_on <= end,
        )
    )
    gata = await session.scalar(
        select(func.coalesce(func.sum(GataPayment.amount), 0)).where(
            GataPayment.collected_by == user_id,
            GataPayment.paid_on >= start,
            GataPayment.paid_on <= end,
        )
    )
    return Decimal(installments) + Decimal(gata)


async def collected_by_user_total(
    session: AsyncSession, user_id: uuid.UUID
) -> Decimal:
    installments = await session.scalar(
        select(func.coalesce(func.sum(InstallmentPayment.amount), 0)).where(
            InstallmentPayment.collected_by == user_id
        )
    )
    gata = await session.scalar(
        select(func.coalesce(func.sum(GataPayment.amount), 0)).where(
            GataPayment.collected_by == user_id
        )
    )
    return Decimal(installments) + Decimal(gata)


async def collected_in_area_between(
    session: AsyncSession, area_id: int, start: date, end: date
) -> Decimal:
    installments = await session.scalar(
        select(func.coalesce(func.sum(InstallmentPayment.amount), 0))
        .join(User, InstallmentPayment.collected_by == User.id)
        .join(user_areas, user_areas.c.user_id == User.id)
        .where(
            user_areas.c.area_id == area_id,
            InstallmentPayment.paid_on >= start,
            InstallmentPayment.paid_on <= end,
        )
    )
    gata = await session.scalar(
        select(func.coalesce(func.sum(GataPayment.amount), 0))
        .join(User, GataPayment.collected_by == User.id)
        .join(user_areas, user_areas.c.user_id == User.id)
        .where(
            user_areas.c.area_id == area_id,
            GataPayment.paid_on >= start,
            GataPayment.paid_on <= end,
        )
    )
    return Decimal(installments) + Decimal(gata)


async def collected_all_between(
    session: AsyncSession, start: date, end: date
) -> Decimal:
    installments = await session.scalar(
        select(func.coalesce(func.sum(InstallmentPayment.amount), 0)).where(
            InstallmentPayment.paid_on >= start,
            InstallmentPayment.paid_on <= end,
        )
    )
    gata = await session.scalar(
        select(func.coalesce(func.sum(GataPayment.amount), 0)).where(
            GataPayment.paid_on >= start,
            GataPayment.paid_on <= end,
        )
    )
    return Decimal(installments) + Decimal(gata)


async def collected_all_total(session: AsyncSession) -> Decimal:
    installments = await session.scalar(
        select(func.coalesce(func.sum(InstallmentPayment.amount), 0))
    )
    gata = await session.scalar(
        select(func.coalesce(func.sum(GataPayment.amount), 0))
    )
    return Decimal(installments) + Decimal(gata)


async def collected_in_area_total(
    session: AsyncSession, area_id: int
) -> Decimal:
    installments = await session.scalar(
        select(func.coalesce(func.sum(InstallmentPayment.amount), 0))
        .join(User, InstallmentPayment.collected_by == User.id)
        .join(user_areas, user_areas.c.user_id == User.id)
        .where(user_areas.c.area_id == area_id)
    )
    gata = await session.scalar(
        select(func.coalesce(func.sum(GataPayment.amount), 0))
        .join(User, GataPayment.collected_by == User.id)
        .join(user_areas, user_areas.c.user_id == User.id)
        .where(user_areas.c.area_id == area_id)
    )
    return Decimal(installments) + Decimal(gata)


async def due_in_area_between(
    session: AsyncSession, area_id: int, start: date, end: date
) -> Decimal:
    total = await session.scalar(
        select(
            func.coalesce(
                func.sum(Installment.amount_due - Installment.amount_paid), 0
            )
        )
        .join(Loan, Installment.loan_id == Loan.id)
        .join(Member, Loan.member_id == Member.id)
        .where(
            Member.area_id == area_id,
            Installment.due_date >= start,
            Installment.due_date <= end,
            Installment.amount_paid < Installment.amount_due,
        )
    )
    return Decimal(total)


async def list_active_collectors(
    session: AsyncSession, area_ids: list[int] | None = None
) -> list[User]:
    statement = (
        select(User)
        .where(User.role == UserRole.collector, User.is_active.is_(True))
        .order_by(User.full_name)
    )
    if area_ids is not None:
        statement = (
            statement.join(user_areas, user_areas.c.user_id == User.id)
            .where(user_areas.c.area_id.in_(area_ids))
            .distinct()
        )
    return list(await session.scalars(statement))


async def list_active_managers(session: AsyncSession) -> list[User]:
    statement = (
        select(User)
        .where(User.role == UserRole.manager, User.is_active.is_(True))
        .order_by(User.full_name)
    )
    return list(await session.scalars(statement))
