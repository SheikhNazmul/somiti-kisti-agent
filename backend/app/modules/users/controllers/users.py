import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Depends, Request, status
from fastapi.security import OAuth2PasswordRequestForm

from app.core.rate_limit import RateLimiter, client_ip
from app.db.session import SessionDep
from app.modules.audit import services as audit_services
from app.modules.users import services
from app.modules.users.dependencies import AdminUser, CurrentUser
from app.modules.users.models import User
from app.modules.users.schemas import (
    ChangePasswordIn,
    PasswordReset,
    TokenOut,
    UserCreate,
    UserOut,
    UserUpdate,
)

auth_router = APIRouter(prefix="/auth", tags=["auth"])

# Brute-force guards for the staff login: few attempts per email,
# a looser cap per IP (one office can share an IP legitimately).
login_email_limiter = RateLimiter(
    5, 900.0, "Too many login attempts for this email. "
    "Please wait a few minutes and try again."
)
login_ip_limiter = RateLimiter(
    20, 60.0, "Too many login attempts. Please wait a moment."
)
change_password_limiter = RateLimiter(
    5, 900.0, "Too many password change attempts. "
    "Please wait a few minutes and try again."
)


@auth_router.post("/login", response_model=TokenOut)
async def login(
    request: Request,
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: SessionDep,
) -> TokenOut:
    login_ip_limiter.hit(client_ip(request))
    email_key = form.username.lower()
    login_email_limiter.hit(email_key)
    access_token = await services.login_user(
        session, form.username, form.password
    )
    login_email_limiter.reset(email_key)
    return TokenOut(access_token=access_token)


@auth_router.post(
    "/change-password", status_code=status.HTTP_204_NO_CONTENT
)
async def change_password(
    data: ChangePasswordIn,
    session: SessionDep,
    current_user: CurrentUser,
) -> None:
    change_password_limiter.hit(str(current_user.id))
    await services.change_password(
        session, current_user, data.old_password, data.new_password
    )


@auth_router.get("/me", response_model=UserOut)
async def me(current_user: CurrentUser) -> User:
    return current_user


users_router = APIRouter(prefix="/users", tags=["users"])


@users_router.post(
    "", response_model=UserOut, status_code=status.HTTP_201_CREATED
)
async def create_user(
    data: UserCreate, session: SessionDep, admin: AdminUser
) -> User:
    result = await services.create_user_with_role(session, admin, data)
    await audit_services.record(
        session,
        admin,
        "user.create",
        "user",
        result.id,
        {
            "email": result.email,
            "role": str(getattr(result.role, "value", result.role)),
        },
    )
    return result


@users_router.get("", response_model=list[UserOut])
async def list_users(
    session: SessionDep,
    admin: AdminUser,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    return await services.list_users(session, admin, limit=limit, offset=offset)


@users_router.patch("/{user_id}", response_model=UserOut)
async def update_user(
    user_id: uuid.UUID,
    data: UserUpdate,
    session: SessionDep,
    admin: AdminUser,
) -> User:
    result = await services.update_user(session, admin, user_id, data)
    await audit_services.record(
        session,
        admin,
        "user.update",
        "user",
        user_id,
        {"fields": sorted(data.model_fields_set)},
    )
    return result


@users_router.post("/{user_id}/reset-password", response_model=UserOut)
async def reset_password(
    user_id: uuid.UUID,
    data: PasswordReset,
    session: SessionDep,
    admin: AdminUser,
) -> User:
    result = await services.reset_password(session, admin, user_id, data)
    await audit_services.record(
        session, admin, "user.reset_password", "user", user_id
    )
    return result
