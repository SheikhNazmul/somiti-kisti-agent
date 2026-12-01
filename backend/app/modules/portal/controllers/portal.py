from fastapi import APIRouter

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


@portal_router.post("/set-password", status_code=204)
async def set_password(session: SessionDep, data: PortalSetPassword):
    """First time only: phone + NID last 4 prove who the member is."""
    await services.set_password(session, data)


@portal_router.post("/login", response_model=TokenOut)
async def login(session: SessionDep, data: PortalLogin):
    token = await services.login(session, data)
    return TokenOut(access_token=token)


@portal_router.get("/me", response_model=PortalMeOut)
async def my_passbook(session: SessionDep, member: CurrentMember):
    return await services.my_passbook(session, member)


@portal_router.post("/change-password", status_code=204)
async def change_password(
    session: SessionDep, member: CurrentMember, data: PortalChangePassword
):
    await services.change_password(session, member, data)


@portal_router.post("/ai-suggestion", response_model=PortalAiReply)
async def ai_suggestion(
    session: SessionDep, member: CurrentMember, data: PortalAiAsk
):
    """AI advice about the member's own loans, dues and savings."""
    return await services.ai_suggestion(session, member, data)
