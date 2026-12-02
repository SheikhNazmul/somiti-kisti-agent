import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
    ValidationError,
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
    UserUpdate,
)

INVALID_CREDENTIALS_MESSAGE = "Invalid email or password"

# How many areas one account may cover: a manager at most 5, a
# collector at most 2. Admins work everywhere and get no areas.
MAX_AREAS_BY_ROLE = {UserRole.manager: 5, UserRole.collector: 2}


def _requested_area_ids(data: UserCreate | UserUpdate) -> list[int]:
    """The areas a create/update asks for, de-duplicated, in order.

    area_ids is the list form; a lone area_id still counts as a
    one-area list so older clients keep working.
    """
    ids = list(data.area_ids or [])
    if not ids and data.area_id is not None:
        ids = [data.area_id]
    unique: list[int] = []
    for area_id in ids:
        if area_id not in unique:
            unique.append(area_id)
    return unique


async def _validate_area_ids(
    session: AsyncSession,
    role: UserRole,
    area_ids: list[int],
    *,
    active: bool,
    exclude_id: uuid.UUID | None = None,
) -> list[Area]:
    """Check an area assignment and return the Area rows for it.

    Admins get no areas. Managers and collectors need at least one
    area and may not pass their role's cap; every area must exist,
    and an active manager must be the only active manager of each
    of his areas.
    """
    if role == UserRole.admin:
        return []
    if not area_ids:
        raise ConflictError(
            "An area is required for manager and collector accounts"
        )
    cap = MAX_AREAS_BY_ROLE[role]
    if len(area_ids) > cap:
        raise ConflictError(
            f"A {role.value} can have at most {cap} areas"
        )
    areas: list[Area] = []
    for area_id in area_ids:
        area = await session.get(Area, area_id)
        if area is None:
            raise NotFoundError("Area not found")
        areas.append(area)
    if role == UserRole.manager and active:
        for area_id in area_ids:
            current = await repositories.get_active_manager_for_area(
                session, area_id, exclude_id=exclude_id
            )
            if current is not None:
                raise ConflictError("This area already has a manager")
    return areas


async def _validate_supervisor(
    session: AsyncSession,
    manager_id: uuid.UUID | None,
    area_ids: list[int],
) -> uuid.UUID | None:
    """Check a collector's chosen supervisor and return it unchanged.

    The supervisor must be an active manager, and he must cover at
    least one of the collector's areas — a supervisor from another
    area could never oversee this collector's work.
    """
    if manager_id is None:
        return None
    supervisor = await repositories.get_user_by_id(session, manager_id)
    if supervisor is None:
        raise NotFoundError("Supervisor not found")
    if supervisor.role != UserRole.manager:
        raise ConflictError("The supervisor must be a manager")
    if not supervisor.is_active:
        raise ConflictError("The supervisor account is not active")
    supervisor_areas = supervisor.area_ids or (
        [supervisor.area_id] if supervisor.area_id is not None else []
    )
    if not set(supervisor_areas) & set(area_ids):
        raise ConflictError(
            "The supervisor does not cover any of these areas"
        )
    return manager_id


def _is_owner(user: User) -> bool:
    """The owner is the account the seed stamps with is_owner (the
    OWNER_EMAIL account). A column, not an email match, so ownership
    is explicit in the data and survives an email change."""
    return bool(user.is_owner)


async def login_user(session: AsyncSession, email: str, password: str) -> str:
    user = await repositories.get_user_by_email(session, email.lower())
    if (
        user is None
        or not user.is_active
        or not verify_password(password, user.password_hash)
    ):
        raise UnauthorizedError(INVALID_CREDENTIALS_MESSAGE)
    return create_access_token(user.id, user.token_version)


async def create_user_with_role(
    session: AsyncSession, actor: User, data: UserCreate
) -> User:
    if data.role == UserRole.admin and not _is_owner(actor):
        raise ForbiddenError("Only the owner can create admin accounts")
    area_ids = _requested_area_ids(data)
    areas = await _validate_area_ids(
        session, data.role, area_ids, active=True
    )
    manager_id = None
    if data.role == UserRole.collector:
        manager_id = await _validate_supervisor(
            session, data.manager_id, area_ids
        )
    email = str(data.email).lower()
    existing = await repositories.get_user_by_email(session, email)
    if existing is not None:
        raise ConflictError("Email already registered")
    user = User(
        email=email,
        password_hash=hash_password(data.password),
        full_name=data.full_name,
        role=data.role,
        area_id=area_ids[0] if areas else None,
        created_by=actor.id,
        manager_id=manager_id,
    )
    user.areas = areas
    return await repositories.create_user(session, user)

async def list_users(
    session: AsyncSession, actor: User, limit: int = 100, offset: int = 0
) -> list[User]:
    if _is_owner(actor):
        return await repositories.list_users(session, limit=limit, offset=offset)
    return await repositories.list_users_created_by(
        session, actor.id, limit=limit, offset=offset
    )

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
    if user.is_owner:
        # Nobody — not even the owner themself through this API —
        # can change the owner's role or deactivate the account.
        if data.role is not None and data.role != user.role:
            raise ForbiddenError("The owner's role cannot be changed")
        if data.is_active is False:
            raise ForbiddenError("The owner account cannot be deactivated")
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
    if data.area_ids is not None or data.area_id is not None:
        new_area_ids = _requested_area_ids(data)
    else:
        new_area_ids = user.area_ids or (
            [user.area_id] if user.area_id is not None else []
        )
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
    areas = await _validate_area_ids(
        session,
        new_role,
        new_area_ids,
        active=new_active,
        exclude_id=user.id,
    )
    if "manager_id" in data.model_fields_set:
        new_manager_id = data.manager_id
    else:
        new_manager_id = user.manager_id
    if new_role != UserRole.collector:
        new_manager_id = None
    else:
        new_manager_id = await _validate_supervisor(
            session, new_manager_id, new_area_ids
        )
    if data.full_name is not None:
        user.full_name = data.full_name
    if user.is_active and new_active is False:
        # Deactivating the account kills every token it already holds.
        user.token_version += 1
    was_manager = user.role == UserRole.manager
    user.role = new_role
    user.is_active = new_active
    user.area_id = new_area_ids[0] if areas else None
    user.areas = areas
    user.manager_id = new_manager_id
    updated = await repositories.update_user(session, user)
    if was_manager:
        await _clear_orphaned_supervisors(
            session,
            user,
            still_manager=new_role == UserRole.manager and new_active,
            area_ids=new_area_ids,
        )
    return updated


async def _clear_orphaned_supervisors(
    session: AsyncSession,
    manager: User,
    *,
    still_manager: bool,
    area_ids: list[int],
) -> None:
    """Collectors point at their supervisor with manager_id. When
    the manager is deactivated, stops being a manager, or their
    areas no longer cover a collector, that pointer must clear —
    otherwise collectors report to someone who cannot supervise
    them."""
    collectors = await repositories.list_users_by_manager(
        session, manager.id
    )
    for collector in collectors:
        shared = set(collector.area_ids or []) & set(area_ids)
        if not still_manager or not shared:
            collector.manager_id = None
            await repositories.update_user(session, collector)

async def change_password(
    session: AsyncSession,
    user: User,
    old_password: str,
    new_password: str,
) -> None:
    """A staff member changes their own password: the old one must
    match, and every existing token dies with the change."""
    if not verify_password(old_password, user.password_hash):
        # 400, not 401: the caller's token is fine — the frontend
        # treats any 401 as a dead session and would log them out
        # instead of showing this message.
        raise ValidationError("The current password is wrong")
    user.password_hash = hash_password(new_password)
    user.token_version += 1
    await repositories.update_user(session, user)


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
    # A password reset kills every token the account already holds.
    user.token_version += 1
    return await repositories.update_user(session, user)
