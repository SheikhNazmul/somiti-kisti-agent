from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.settings.models import RuleNote

__all__ = ["add_note", "delete_note", "get_note", "list_notes"]


async def list_notes(session: AsyncSession) -> list[RuleNote]:
    result = await session.scalars(
        select(RuleNote).order_by(RuleNote.id)
    )
    return list(result)


async def get_note(session: AsyncSession, note_id: int) -> RuleNote | None:
    return await session.get(RuleNote, note_id)


async def add_note(session: AsyncSession, note: RuleNote) -> RuleNote:
    session.add(note)
    await session.flush()
    await session.refresh(note)
    return note


async def delete_note(session: AsyncSession, note: RuleNote) -> None:
    await session.delete(note)
    await session.flush()
