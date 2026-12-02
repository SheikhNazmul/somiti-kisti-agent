from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.gata.models import (
    GataGroup,
    GataGroupStatus,
    GataMember,
    GataPayment,
    GataPayout,
)


async def get_group_by_id(
    session: AsyncSession, group_id: int
) -> GataGroup | None:
    return await session.get(GataGroup, group_id)


async def get_group_for_update(
    session: AsyncSession, group_id: int
) -> GataGroup | None:
    """The group row under a SELECT ... FOR UPDATE lock — two payout
    taps at the same moment queue up, and the second one then meets
    the already-recorded payout instead of racing the first."""
    return await session.scalar(
        select(GataGroup).where(GataGroup.id == group_id).with_for_update()
    )


async def get_group_by_name(
    session: AsyncSession, name: str
) -> GataGroup | None:
    return await session.scalar(
        select(GataGroup).where(GataGroup.name == name)
    )


async def list_groups(
    session: AsyncSession,
    status: GataGroupStatus | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[GataGroup]:
    query = select(GataGroup)
    if status is not None:
        query = query.where(GataGroup.status == status)
    query = query.order_by(GataGroup.id).limit(limit).offset(offset)
    result = await session.scalars(query)
    return list(result.all())


async def add_group(session: AsyncSession, group: GataGroup) -> GataGroup:
    session.add(group)
    await session.flush()
    return group


async def list_members(
    session: AsyncSession, group_id: int
) -> list[GataMember]:
    result = await session.scalars(
        select(GataMember)
        .where(GataMember.group_id == group_id)
        .order_by(GataMember.position)
    )
    return list(result.all())


async def count_members(session: AsyncSession, group_id: int) -> int:
    result = await session.execute(
        select(func.count())
        .select_from(GataMember)
        .where(GataMember.group_id == group_id)
    )
    return result.scalar_one()


async def get_gata_member(
    session: AsyncSession, group_id: int, member_id: int
) -> GataMember | None:
    return await session.scalar(
        select(GataMember).where(
            GataMember.group_id == group_id,
            GataMember.member_id == member_id,
        )
    )


async def add_gata_member(
    session: AsyncSession, gata_member: GataMember
) -> GataMember:
    session.add(gata_member)
    await session.flush()
    return gata_member


async def get_payment(
    session: AsyncSession, group_id: int, member_id: int, round_number: int
) -> GataPayment | None:
    return await session.scalar(
        select(GataPayment).where(
            GataPayment.group_id == group_id,
            GataPayment.member_id == member_id,
            GataPayment.round_number == round_number,
        )
    )


async def list_payments_for_round(
    session: AsyncSession, group_id: int, round_number: int
) -> list[GataPayment]:
    result = await session.scalars(
        select(GataPayment).where(
            GataPayment.group_id == group_id,
            GataPayment.round_number == round_number,
        )
    )
    return list(result.all())


async def add_payment(
    session: AsyncSession, payment: GataPayment
) -> GataPayment:
    session.add(payment)
    await session.flush()
    return payment


async def add_payout(session: AsyncSession, payout: GataPayout) -> GataPayout:
    session.add(payout)
    await session.flush()
    return payout


async def list_payouts(
    session: AsyncSession, group_id: int
) -> list[GataPayout]:
    result = await session.scalars(
        select(GataPayout)
        .where(GataPayout.group_id == group_id)
        .order_by(GataPayout.round_number)
    )
    return list(result.all())


async def sum_collected_between(
    session: AsyncSession, start: date, end: date
) -> tuple[Decimal, int]:
    """Total gata money collected between two dates, and how many
    payments were made in that period."""
    result = await session.execute(
        select(
            func.coalesce(func.sum(GataPayment.amount), 0),
            func.count(),
        ).where(
            GataPayment.paid_on >= start,
            GataPayment.paid_on <= end,
        )
    )
    total, count = result.one()
    return Decimal(total), count


async def sum_collected_by_user_between(
    session: AsyncSession, user_id, start: date, end: date
) -> tuple[Decimal, int]:
    """One collector's own gata collections in a period."""
    result = await session.execute(
        select(
            func.coalesce(func.sum(GataPayment.amount), 0),
            func.count(),
        ).where(
            GataPayment.collected_by == user_id,
            GataPayment.paid_on >= start,
            GataPayment.paid_on <= end,
        )
    )
    total, count = result.one()
    return Decimal(total), count
