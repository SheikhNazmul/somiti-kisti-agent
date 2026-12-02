from fastapi import APIRouter

from app.core.rate_limit import RateLimiter
from app.modules.portal import services
from app.modules.portal.dependencies import CurrentMember, SessionDep
from app.modules.portal.schemas import (
    PortalAiAsk,
    PortalAiReply,
    PortalChangePassword,
    PortalLogin,
    PortalMeOut,
    PortalSetPassword,
)
from app.modules.users.schemas import TokenOut

__all__ = ["portal_router"]

portal_router = APIRouter(prefix="/portal", tags=["portal"])

# Brute-force guards. Set-password is the sensitive one: phone + NID
# last 4 are the only proof, so attempts per phone are capped per day.
portal_login_limiter = RateLimiter(
    5, 900.0, "Too many login attempts for this number. "
    "Please wait a few minutes and try again."
)
set_password_limiter = RateLimiter(
    5, 86400.0, "Too many attempts today. Please try again tomorrow."
)
change_password_limiter = RateLimiter(
    5, 900.0, "Too many password change attempts. "
    "Please wait a few minutes and try again."
)
ai_suggestion_minute_limiter = RateLimiter(
    5, 60.0, "You are asking too quickly. Please wait a moment."
)
ai_suggestion_day_limiter = RateLimiter(
    50, 86400.0, "You have reached today's question limit."
)


@portal_router.post("/set-password", status_code=204)
async def set_password(session: SessionDep, data: PortalSetPassword):
    """First time only: phone + NID last 4 prove who the member is."""
    set_password_limiter.hit(data.phone)
    await services.set_password(session, data)


@portal_router.post("/login", response_model=TokenOut)
async def login(session: SessionDep, data: PortalLogin):
    portal_login_limiter.hit(data.phone)
    token = await services.login(session, data)
    portal_login_limiter.reset(data.phone)
    return TokenOut(access_token=token)


@portal_router.get("/me", response_model=PortalMeOut)
async def my_passbook(session: SessionDep, member: CurrentMember):
    return await services.my_passbook(session, member)


@portal_router.post("/change-password", status_code=204)
async def change_password(
    session: SessionDep, member: CurrentMember, data: PortalChangePassword
):
    change_password_limiter.hit(str(member.id))
    await services.change_password(session, member, data)


@portal_router.post("/ai-suggestion", response_model=PortalAiReply)
async def ai_suggestion(
    session: SessionDep, member: CurrentMember, data: PortalAiAsk
):
    """AI advice about the member's own loans, dues and savings."""
    ai_suggestion_minute_limiter.hit(str(member.id))
    ai_suggestion_day_limiter.hit(str(member.id))
    return await services.ai_suggestion(session, member, data)
