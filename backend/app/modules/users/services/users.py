import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
)
from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.modules.areas.models import Area
from app.modules.users import repositories
from app.modules.users.models import User, UserRole
from app.modules.users.schemas import (
    PasswordReset,
    UserCreate,
    UserRegister,
    UserUpdate,
)

INVALID_CREDENTIALS_MESSAGE = "Invalid email or password"


def _is_owner(user: User) -> bool:
    """The owner is the signed-in user whose email matches OWNER_EMAIL."""
    return user.email.lower() == get_settings().OWNER_EMAIL.lower()


async def register_user(session: AsyncSession, data: UserRegister) -> User:
    email = str(data.email).lower()
    existing = await repositories.get_user_by_email(session, email)
    if existing is not None:
        raise ConflictError("Email already registered")
    user = User(
        email=email,
        password_hash=hash_password(data.password),
        full_name=data.full_name,
        role=UserRole.collector,
    )
    return await repositories.create_user(session, user)


async def login_user(session: AsyncSession, email: str, password: str) -> str:
    user = await repositories.get_user_by_email(session, email.lower())
    if (
        user is None
        or not user.is_active
        or not verify_password(password, user.password_hash)
    ):
        raise UnauthorizedError(INVALID_CREDENTIALS_MESSAGE)
    return create_access_token(user.id)


async def create_user_with_role(
    session: AsyncSession, actor: User, data: UserCreate
) -> User:
    if data.role == UserRole.admin and not _is_owner(actor):
        raise ForbiddenError("Only the owner can create admin accounts")
    if data.role in (UserRole.manager, UserRole.collector):
        if data.area_id is None:
            raise ConflictError(
                "An area is required for manager and collector accounts"
            )
        if await session.get(Area, data.area_id) is None:
            raise NotFoundError("Area not found")
        if data.role == UserRole.manager:
            current = await repositories.get_active_manager_for_area(
                session, data.area_id
            )
            if current is not None:
                raise ConflictError("This area already has a manager")
    email = str(data.email).lower()
    existing = await repositories.get_user_by_email(session, email)
    if existing is not None:
        raise ConflictError("Email already registered")
    user = User(
        email=email,
        password_hash=hash_password(data.password),
        full_name=data.full_name,
        role=data.role,
        area_id=data.area_id if data.role != UserRole.admin else None,
        created_by=actor.id,
    )
    return await repositories.create_user(session, user)

async def list_users(session: AsyncSession, actor: User) -> list[User]:
    if _is_owner(actor):
        return await repositories.list_users(session)
    return await repositories.list_users_created_by(session, actor.id)

async def update_user(
    session: AsyncSession,
    actor: User,
    user_id: uuid.UUID,
    data: UserUpdate,
) -> User:
    user = await repositories.get_user_by_id(session, user_id)
    if user is None:
        raise NotFoundError("User not found")
    if user.role == UserRole.admin and not _is_owner(actor):
        raise ForbiddenError("Only the owner can modify admin accounts")
    if (
        not _is_owner(actor)
        and user.id != actor.id
        and user.created_by != actor.id
    ):
        raise ForbiddenError("You can only manage users you created")
    if (
        data.role == UserRole.admin
        and user.role != UserRole.admin
        and not _is_owner(actor)
    ):
        raise ForbiddenError("Only the owner can create admin accounts")
    new_role = data.role if data.role is not None else user.role
    new_active = data.is_active if data.is_active is not None else user.is_active
    new_area = data.area_id if data.area_id is not None else user.area_id
    if user.id == actor.id and new_active is False:
        raise ConflictError("You cannot deactivate your own account")
    loses_admin = user.role == UserRole.admin and (
        new_role != UserRole.admin or new_active is False
    )
    if loses_admin:
        others = await repositories.count_active_admins(
            session, exclude_id=user.id
        )
        if others == 0:
            raise ConflictError("At least one active admin is required")
    if new_role in (UserRole.manager, UserRole.collector) and new_area is None:
        raise ConflictError(
            "An area is required for manager and collector accounts"
        )
    if new_role == UserRole.manager and new_active:
        current = await repositories.get_active_manager_for_area(
            session, new_area, exclude_id=user.id
        )
        if current is not None:
            raise ConflictError("This area already has a manager")
    if data.full_name is not None:
        user.full_name = data.full_name
    user.role = new_role
    user.is_active = new_active
    if data.area_id is not None:
        user.area_id = data.area_id
    return await repositories.update_user(session, user)

async def reset_password(
    session: AsyncSession,
    actor: User,
    user_id: uuid.UUID,
    data: PasswordReset,
) -> User:
    user = await repositories.get_user_by_id(session, user_id)
    if user is None:
        raise NotFoundError("User not found")
    if user.role == UserRole.admin and not _is_owner(actor):
        raise ForbiddenError("Only the owner can modify admin accounts")
    if (
        not _is_owner(actor)
        and user.id != actor.id
        and user.created_by != actor.id
    ):
        raise ForbiddenError("You can only manage users you created")
    user.password_hash = hash_password(data.new_password)
    return await repositories.update_user(session, user)
