from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.reminders.models import SmsLog

__all__ = ["add_log", "has_sent_in_window"]


async def add_log(session: AsyncSession, log: SmsLog) -> SmsLog:
    session.add(log)
    await session.flush()
    return log


async def has_sent_in_window(
    session: AsyncSession, member_id: int, start, end
) -> bool:
    """True when a reminder SMS already went to this member inside the
    [start, end) window — the same-day duplicate guard."""
    from sqlalchemy import select

    result = await session.execute(
        select(SmsLog.id)
        .where(
            SmsLog.member_id == member_id,
            SmsLog.status == "sent",
            SmsLog.created_at >= start,
            SmsLog.created_at < end,
        )
        .limit(1)
    )
    return result.scalar_one_or_none() is not None
