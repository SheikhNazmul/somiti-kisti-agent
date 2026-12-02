from fastapi import APIRouter, Query

from app.modules.audit import services
from app.modules.audit.dependencies import AdminUser, SessionDep
from app.modules.audit.schemas import AuditLogOut

__all__ = ["audit_router"]

audit_router = APIRouter(prefix="/audit-logs", tags=["audit"])


@audit_router.get("", response_model=list[AuditLogOut])
async def list_logs(
    session: SessionDep,
    admin: AdminUser,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    return await services.list_logs(session, limit=limit, offset=offset)
