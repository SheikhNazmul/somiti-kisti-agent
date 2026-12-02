from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.models import AuditLog

__all__ = ["add_log", "list_logs"]


async def add_log(session: AsyncSession, log: AuditLog) -> AuditLog:
    session.add(log)
    await session.flush()
    return log


async def list_logs(
    session: AsyncSession, limit: int = 100, offset: int = 0
) -> list[AuditLog]:
    result = await session.scalars(
        select(AuditLog)
        .order_by(AuditLog.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(result.all())
