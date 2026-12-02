import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.models import User, UserRole
from app.modules.users.models.users import user_areas


async def get_user_by_email(
    session: AsyncSession, email: str
) -> User | None:
    return await session.scalar(select(User).where(User.email == email))


async def get_user_by_id(
    session: AsyncSession, user_id: uuid.UUID
) -> User | None:
    return await session.get(User, user_id)


async def get_users_by_ids(
    session: AsyncSession, user_ids
) -> dict[uuid.UUID, User]:
    """Many users in one query, keyed by id — the batch form of
    get_user_by_id, for lists that would otherwise query per row."""
    ids = set(user_ids)
    if not ids:
        return {}
    result = await session.execute(select(User).where(User.id.in_(ids)))
    return {user.id: user for user in result.scalars().all()}


async def create_user(session: AsyncSession, user: User) -> User:
    session.add(user)
    await session.flush()
    await session.refresh(user)
    return user


async def list_users(
    session: AsyncSession, limit: int = 100, offset: int = 0
) -> list[User]:
    result = await session.scalars(
        select(User).order_by(User.created_at, User.email).limit(limit).offset(offset)
    )
    return list(result)


async def count_active_admins(
    session: AsyncSession, exclude_id: uuid.UUID | None = None
) -> int:
    statement = (
        select(func.count())
        .select_from(User)
        .where(User.role == UserRole.admin, User.is_active.is_(True))
    )
    if exclude_id is not None:
        statement = statement.where(User.id != exclude_id)
    return int(await session.scalar(statement) or 0)


async def update_user(session: AsyncSession, user: User) -> User:
    session.add(user)
    await session.flush()
    await session.refresh(user)
    return user


async def list_users_created_by(
    session: AsyncSession,
    creator_id: uuid.UUID,
    limit: int = 100,
    offset: int = 0,
) -> list[User]:
    result = await session.scalars(
        select(User)
        .where((User.created_by == creator_id) | (User.id == creator_id))
        .order_by(User.created_at, User.email)
        .limit(limit)
        .offset(offset)
    )
    return list(result)


async def get_active_manager_for_area(
    session: AsyncSession,
    area_id: int,
    exclude_id: uuid.UUID | None = None,
) -> User | None:
    statement = (
        select(User)
        .join(user_areas, user_areas.c.user_id == User.id)
        .where(
            User.role == UserRole.manager,
            user_areas.c.area_id == area_id,
            User.is_active.is_(True),
        )
    )
    if exclude_id is not None:
        statement = statement.where(User.id != exclude_id)
    return await session.scalar(statement)


async def list_users_by_manager(
    session: AsyncSession, manager_id: uuid.UUID
) -> list[User]:
    result = await session.scalars(
        select(User).where(User.manager_id == manager_id)
    )
    return list(result.all())
