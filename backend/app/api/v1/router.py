from fastapi import APIRouter, Depends
from sqlalchemy import text

from app.core.config import Settings, get_settings
from app.db.session import SessionDep
from app.modules.areas.controllers import areas_router
from app.modules.chat.controllers import chat_router
from app.modules.complaints.controllers import (
    complaints_router,
    portal_complaints_router,
)
from app.modules.collections.controllers import collections_router
from app.modules.gata.controllers import gata_router
from app.modules.installments.controllers import installments_router
from app.modules.knowledge.controllers import knowledge_router
from app.modules.loans.controllers import loans_router
from app.modules.members.controllers import members_router
from app.modules.portal.controllers import portal_router
from app.modules.reminders.controllers import reminders_router
from app.modules.settings.controllers import settings_router
from app.modules.users.controllers import auth_router, users_router

api_router = APIRouter(prefix="/api/v1")


@api_router.get("/health")
async def health(settings: Settings = Depends(get_settings)) -> dict[str, str]:
    return {"status": "ok", "app": settings.APP_NAME}


@api_router.get("/health/db")
async def health_db(session: SessionDep) -> dict[str, str]:
    result = await session.execute(text("SELECT version();"))
    version = result.scalar_one()

    ext = await session.execute(
        text("SELECT extname FROM pg_extension WHERE extname = 'vector';")
    )
    has_vector = ext.scalar_one_or_none() is not None

    return {
        "database": "connected",
        "version": version,
        "has_vector": "yes" if has_vector else "no",
    }


api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(collections_router)
api_router.include_router(areas_router)
api_router.include_router(members_router)
api_router.include_router(portal_router)
api_router.include_router(portal_complaints_router)
api_router.include_router(complaints_router)
api_router.include_router(reminders_router)
api_router.include_router(loans_router)
api_router.include_router(installments_router)
api_router.include_router(gata_router)
api_router.include_router(chat_router)
api_router.include_router(knowledge_router)
api_router.include_router(settings_router)
