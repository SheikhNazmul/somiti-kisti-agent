from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.knowledge.models import KnowledgeDocument


async def create_document(
    session: AsyncSession, document: KnowledgeDocument
) -> KnowledgeDocument:
    session.add(document)
    await session.flush()
    await session.refresh(document)
    return document


async def list_documents(
    session: AsyncSession,
) -> list[KnowledgeDocument]:
    result = await session.scalars(
        select(KnowledgeDocument).order_by(KnowledgeDocument.id)
    )
    return list(result.all())


async def get_document(
    session: AsyncSession, document_id: int
) -> KnowledgeDocument | None:
    return await session.get(KnowledgeDocument, document_id)


async def delete_document(
    session: AsyncSession, document: KnowledgeDocument
) -> None:
    await session.delete(document)
    await session.flush()
