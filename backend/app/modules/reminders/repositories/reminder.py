from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.reminders.models import SmsLog

__all__ = ["add_log"]


async def add_log(session: AsyncSession, log: SmsLog) -> SmsLog:
    session.add(log)
    await session.flush()
    return log
