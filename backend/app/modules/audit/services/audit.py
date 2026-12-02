from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit import repositories
from app.modules.audit.models import AuditLog
from app.modules.users.models import User

__all__ = ["list_logs", "record"]


async def record(
    session: AsyncSession,
    actor: User | None,
    action: str,
    entity_type: str,
    entity_id: object = None,
    details: dict | None = None,
) -> None:
    """Write one audit row in the caller's transaction. Controllers
    call this right after the action succeeds; if the request later
    fails, the row rolls back with everything else."""
    await repositories.add_log(
        session,
        AuditLog(
            actor_id=actor.id if actor is not None else None,
            actor_email=actor.email if actor is not None else None,
            action=action,
            entity_type=entity_type,
            entity_id=None if entity_id is None else str(entity_id),
            details=details,
        ),
    )


async def list_logs(
    session: AsyncSession, limit: int = 100, offset: int = 0
) -> list[AuditLog]:
    return await repositories.list_logs(session, limit=limit, offset=offset)
