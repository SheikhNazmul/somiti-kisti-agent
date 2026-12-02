from fastapi import APIRouter, status

from app.modules.audit import services as audit_services
from app.modules.settings import services
from app.modules.settings.dependencies import AdminUser, SessionDep
from app.modules.settings.models import RuleNote, SomitiSettings
from app.modules.settings.schemas import (
    RuleNoteCreate,
    RuleNoteOut,
    RuleNoteUpdate,
    SettingsOut,
    SettingsUpdate,
)

__all__ = ["settings_router"]

settings_router = APIRouter(prefix="/settings", tags=["settings"])


@settings_router.get("", response_model=SettingsOut)
async def read_settings(
    session: SessionDep, admin: AdminUser
) -> SomitiSettings:
    return await services.get_settings(session)


@settings_router.put("", response_model=SettingsOut)
async def update_settings(
    data: SettingsUpdate, session: SessionDep, admin: AdminUser
) -> SomitiSettings:
    result = await services.update_settings(session, data)
    await audit_services.record(
        session,
        admin,
        "settings.update",
        "settings",
        1,
        {"fields": sorted(data.model_fields_set)},
    )
    return result


@settings_router.get("/notes", response_model=list[RuleNoteOut])
async def list_notes(
    session: SessionDep, admin: AdminUser
) -> list[RuleNote]:
    return await services.list_notes(session)


@settings_router.post(
    "/notes",
    response_model=RuleNoteOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_note(
    data: RuleNoteCreate, session: SessionDep, admin: AdminUser
) -> RuleNote:
    return await services.create_note(session, admin.id, data)


@settings_router.patch("/notes/{note_id}", response_model=RuleNoteOut)
async def update_note(
    note_id: int, data: RuleNoteUpdate, session: SessionDep, admin: AdminUser
) -> RuleNote:
    return await services.update_note(session, note_id, data)


@settings_router.delete(
    "/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_note(
    note_id: int, session: SessionDep, admin: AdminUser
) -> None:
    await services.delete_note(session, note_id)
