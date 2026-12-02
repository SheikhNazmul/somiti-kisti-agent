from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.areas.models import Area
from app.modules.members.models import Member
from app.modules.users.models import User, user_areas


async def get_area_by_id(session: AsyncSession, area_id: int) -> Area | None:
    return await session.get(Area, area_id)


async def get_area_by_name(
    session: AsyncSession, name: str
) -> Area | None:
    return await session.scalar(select(Area).where(Area.name == name))


async def list_areas(session: AsyncSession) -> list[Area]:
    result = await session.scalars(select(Area).order_by(Area.id))
    return list(result.all())


async def create_area(session: AsyncSession, area: Area) -> Area:
    session.add(area)
    await session.flush()
    await session.refresh(area)
    return area


async def delete_area(session: AsyncSession, area: Area) -> None:
    await session.delete(area)
    await session.flush()


async def count_members(session: AsyncSession, area_id: int) -> int:
    return await session.scalar(
        select(func.count())
        .select_from(Member)
        .where(Member.area_id == area_id)
    )


async def count_active_users(session: AsyncSession, area_id: int) -> int:
    """Active staff covering this area, by primary area or by the
    user_areas join table."""
    primary = select(User.id).where(
        User.is_active.is_(True), User.area_id == area_id
    )
    joined = (
        select(User.id)
        .join(user_areas, user_areas.c.user_id == User.id)
        .where(User.is_active.is_(True), user_areas.c.area_id == area_id)
    )
    ids = set((await session.scalars(primary)).all()) | set(
        (await session.scalars(joined)).all()
    )
    return len(ids)


async def detach_inactive_primary_users(
    session: AsyncSession, area_id: int
) -> None:
    """Inactive accounts keep a stale primary-area pointer that
    would block the delete on the foreign key; clear it. (Their
    user_areas rows cascade away with the area.)"""
    await session.execute(
        update(User)
        .where(User.area_id == area_id, User.is_active.is_(False))
        .values(area_id=None)
    )
