from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.gata.models import GataGroup, GataMember

__all__ = ["list_member_groups"]


async def list_member_groups(
    session: AsyncSession, member_id: int
) -> list[GataGroup]:
    """Every savings group the member belongs to, oldest first."""
    result = await session.scalars(
        select(GataGroup)
        .join(GataMember, GataMember.group_id == GataGroup.id)
        .where(GataMember.member_id == member_id)
        .order_by(GataGroup.id)
    )
    return list(result)
