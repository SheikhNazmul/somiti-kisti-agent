import re
from io import BytesIO

from pypdf import PdfReader
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.integrations.embeddings import client as embeddings
from app.modules.knowledge import repositories
from app.modules.knowledge.models import KnowledgeDocument
from app.modules.knowledge.repositories import pdf_documents as doc_repositories
from app.modules.users.models import User

MAX_PDF_BYTES = 10 * 1024 * 1024  # 10 MB
MIN_TEXT_CHARS = 50
CHUNK_CHARS = 1000
CHUNK_OVERLAP = 150


def extract_pdf_text(data: bytes) -> str:
    """Pull the text out of a PDF's pages.

    Works for PDFs that carry real text. A scanned PDF is only
    pictures of pages — it has no text to pull, and the caller turns
    that into a clear error for the admin.
    """
    try:
        reader = PdfReader(BytesIO(data))
        pages = [page.extract_text() or "" for page in reader.pages]
    except Exception:
        raise ConflictError("This file could not be read as a PDF") from None
    return "\n".join(pages)


def chunk_text(
    text: str, size: int = CHUNK_CHARS, overlap: int = CHUNK_OVERLAP
) -> list[str]:
    """Split a long text into overlapping chunks of about `size` chars.

    Paragraphs are kept whole where they fit; a paragraph longer
    than the limit is cut with an overlap so a rule that straddles
    a cut still appears complete in one of the two chunks.
    """
    text = re.sub(r"[ \t]+", " ", text).strip()
    paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        if len(paragraph) > size:
            if current:
                chunks.append(current)
                current = ""
            start = 0
            while start < len(paragraph):
                chunks.append(paragraph[start : start + size])
                start += size - overlap
            continue
        joined = f"{current}\n{paragraph}" if current else paragraph
        if len(joined) > size and current:
            chunks.append(current)
            current = paragraph
        else:
            current = joined
    if current:
        chunks.append(current)
    return [chunk for chunk in chunks if len(chunk) >= 20]


async def add_document(
    session: AsyncSession, actor: User, filename: str, data: bytes
) -> KnowledgeDocument:
    """Store an uploaded PDF in the knowledge base.

    The text is embedded chunk by chunk under the source "pdf-{id}",
    the same store the rule book uses, so the chat's search finds
    the document with no extra work. Everything happens in one
    transaction: if the embedding step fails, no half-stored
    document is left behind.
    """
    if not filename.lower().endswith(".pdf"):
        raise ConflictError("Only PDF files can be added")
    if len(data) > MAX_PDF_BYTES:
        raise ConflictError("The PDF is larger than 10 MB")
    text = extract_pdf_text(data)
    if len(text.strip()) < MIN_TEXT_CHARS:
        raise ConflictError(
            "No readable text was found in this PDF "
            "(a scanned PDF cannot be read)"
        )
    chunks = chunk_text(text)
    if not chunks:
        raise ConflictError("No readable text was found in this PDF")
    document = await doc_repositories.create_document(
        session,
        KnowledgeDocument(
            filename=filename[:255], chunk_count=0, created_by=actor.id
        ),
    )
    vectors = await embeddings.embed_texts(chunks)
    count = await repositories.upsert_chunks(
        session, f"pdf-{document.id}", chunks, vectors
    )
    document.chunk_count = count
    await session.commit()
    await session.refresh(document)
    return document


async def list_documents(session: AsyncSession) -> list[KnowledgeDocument]:
    return await doc_repositories.list_documents(session)


async def delete_document(session: AsyncSession, document_id: int) -> None:
    document = await doc_repositories.get_document(session, document_id)
    if document is None:
        raise NotFoundError("Document not found")
    # An empty upsert removes the document's chunks, so the AI stops
    # answering from it; then the document row itself goes.
    await repositories.upsert_chunks(session, f"pdf-{document.id}", [], [])
    await doc_repositories.delete_document(session, document)
    await session.commit()
