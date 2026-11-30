import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.integrations.embeddings import client as embeddings
from app.modules.knowledge import repositories as knowledge_repositories
from app.modules.settings import repositories
from app.modules.settings.models import RuleNote
from app.modules.settings.schemas import RuleNoteCreate, RuleNoteUpdate

__all__ = ["create_note", "delete_note", "list_notes", "update_note"]


def _source(note_id: int) -> str:
    return f"rule-note-{note_id}"


async def _sync_chunk(session: AsyncSession, note: RuleNote) -> None:
    """Keep the note's knowledge chunk in step with the note itself.

    An active note becomes one searchable chunk (its title and text),
    so the AI assistant answers staff questions from it. An inactive
    or deleted note leaves the knowledge base again.
    """
    source = _source(note.id)
    if not note.is_active:
        await knowledge_repositories.upsert_chunks(session, source, [], [])
        return
    text = f"{note.title}\n{note.content}"
    vectors = await embeddings.embed_texts([text])
    await knowledge_repositories.upsert_chunks(
        session, source, [text], vectors
    )


async def list_notes(session: AsyncSession) -> list[RuleNote]:
    return await repositories.list_notes(session)


async def create_note(
    session: AsyncSession, actor_id: uuid.UUID, data: RuleNoteCreate
) -> RuleNote:
    note = RuleNote(
        title=data.title, content=data.content, created_by=actor_id
    )
    await repositories.add_note(session, note)
    await _sync_chunk(session, note)
    return note


async def update_note(
    session: AsyncSession, note_id: int, data: RuleNoteUpdate
) -> RuleNote:
    note = await repositories.get_note(session, note_id)
    if note is None:
        raise NotFoundError("Rule note not found")
    if data.title is not None:
        note.title = data.title
    if data.content is not None:
        note.content = data.content
    if data.is_active is not None:
        note.is_active = data.is_active
    await session.flush()
    await _sync_chunk(session, note)
    await session.refresh(note)
    return note


async def delete_note(session: AsyncSession, note_id: int) -> None:
    note = await repositories.get_note(session, note_id)
    if note is None:
        raise NotFoundError("Rule note not found")
    await knowledge_repositories.upsert_chunks(
        session, _source(note.id), [], []
    )
    await repositories.delete_note(session, note)
