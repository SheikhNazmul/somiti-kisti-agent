from fastapi import APIRouter

from app.modules.settings import services
from app.modules.settings.dependencies import (
    AdminUser,
    CurrentUser,
    SessionDep,
)
from app.modules.settings.models import SomitiSettings
from app.modules.settings.schemas import SettingsOut, SettingsUpdate

__all__ = ["settings_router"]

settings_router = APIRouter(prefix="/settings", tags=["settings"])


@settings_router.get("", response_model=SettingsOut)
async def read_settings(
    session: SessionDep, current_user: CurrentUser
) -> SomitiSettings:
    return await services.get_settings(session)


@settings_router.put("", response_model=SettingsOut)
async def update_settings(
    data: SettingsUpdate, session: SessionDep, admin: AdminUser
) -> SomitiSettings:
    return await services.update_settings(session, data)
