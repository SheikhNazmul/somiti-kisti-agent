import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import (
    ConflictError,
    NotFoundError,
    UnauthorizedError,
)
from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.modules.users import repositories
from app.modules.users.models import User, UserRole
from app.modules.users.schemas import (
    PasswordReset,
    UserCreate,
    UserRegister,
    UserUpdate,
)

INVALID_CREDENTIALS_MESSAGE = "Invalid email or password"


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
    session: AsyncSession, data: UserCreate
) -> User:
    email = str(data.email).lower()
    existing = await repositories.get_user_by_email(session, email)
    if existing is not None:
        raise ConflictError("Email already registered")
    user = User(
        email=email,
        password_hash=hash_password(data.password),
        full_name=data.full_name,
        role=data.role,
    )
    return await repositories.create_user(session, user)


async def list_users(session: AsyncSession) -> list[User]:
    return await repositories.list_users(session)


async def update_user(
    session: AsyncSession,
    actor: User,
    user_id: uuid.UUID,
    data: UserUpdate,
) -> User:
    user = await repositories.get_user_by_id(session, user_id)
    if user is None:
        raise NotFoundError("User not found")
    new_role = data.role if data.role is not None else user.role
    new_active = data.is_active if data.is_active is not None else user.is_active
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
    if data.full_name is not None:
        user.full_name = data.full_name
    user.role = new_role
    user.is_active = new_active
    return await repositories.update_user(session, user)


async def reset_password(
    session: AsyncSession, user_id: uuid.UUID, data: PasswordReset
) -> User:
    user = await repositories.get_user_by_id(session, user_id)
    if user is None:
        raise NotFoundError("User not found")
    user.password_hash = hash_password(data.new_password)
    return await repositories.update_user(session, user)
