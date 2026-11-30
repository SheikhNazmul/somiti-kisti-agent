import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.models import User, UserRole


async def get_user_by_email(
    session: AsyncSession, email: str
) -> User | None:
    return await session.scalar(select(User).where(User.email == email))


async def get_user_by_id(
    session: AsyncSession, user_id: uuid.UUID
) -> User | None:
    return await session.get(User, user_id)


async def create_user(session: AsyncSession, user: User) -> User:
    session.add(user)
    await session.flush()
    await session.refresh(user)
    return user


async def list_users(session: AsyncSession) -> list[User]:
    result = await session.scalars(
        select(User).order_by(User.created_at, User.email)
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
