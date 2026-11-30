from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.settings.models import SomitiSettings

__all__ = ["SETTINGS_ROW_ID", "add_settings", "get_settings_row"]

SETTINGS_ROW_ID = 1


async def get_settings_row(
    session: AsyncSession,
) -> SomitiSettings | None:
    return await session.scalar(
        select(SomitiSettings).where(SomitiSettings.id == SETTINGS_ROW_ID)
    )


async def add_settings(
    session: AsyncSession, row: SomitiSettings
) -> SomitiSettings:
    session.add(row)
    await session.flush()
    await session.refresh(row)
    return row
