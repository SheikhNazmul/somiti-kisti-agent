from fastapi import APIRouter, File, UploadFile, status

from app.core.errors import ConflictError

from app.modules.knowledge import services
from app.modules.knowledge.schemas import (
    IngestResponse,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
)
from app.modules.knowledge.schemas.pdf_documents import KnowledgeDocumentOut
from app.modules.knowledge.services import pdf_documents as document_services
from app.modules.knowledge.dependencies import SessionDep, AdminUser, CurrentUser

knowledge_router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@knowledge_router.post("/ingest", response_model=IngestResponse)
async def ingest(session: SessionDep, admin: AdminUser) -> IngestResponse:
    """Rebuild the knowledge base from the rule documents (admin only)."""
    result = await services.ingest_knowledge(session)
    return IngestResponse(**result)


@knowledge_router.post("/search", response_model=KnowledgeSearchResponse)
async def search(
    data: KnowledgeSearchRequest,
    session: SessionDep,
    current_user: CurrentUser,
) -> KnowledgeSearchResponse:
    """Find the rule sections closest to a question (used by the chat)."""
    result = await services.search_knowledge(session, data.query)
    return KnowledgeSearchResponse(**result)


@knowledge_router.post(
    "/documents",
    response_model=KnowledgeDocumentOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_document(
    session: SessionDep,
    admin: AdminUser,
    file: UploadFile = File(...),
):
    """Add a PDF to the knowledge base so the AI can answer from it.

    The upload is read in chunks and stopped as soon as it passes
    the size limit, so a huge file never sits whole in memory."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > document_services.MAX_PDF_BYTES:
            raise ConflictError("The PDF is larger than 10 MB")
        chunks.append(chunk)
    data = b"".join(chunks)
    return await document_services.add_document(
        session, admin, file.filename or "document.pdf", data
    )


@knowledge_router.get("/documents", response_model=list[KnowledgeDocumentOut])
async def list_documents(session: SessionDep, admin: AdminUser):
    """The PDFs the admin has added to the knowledge base."""
    return await document_services.list_documents(session)


@knowledge_router.delete(
    "/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_document(
    document_id: int, session: SessionDep, admin: AdminUser
) -> None:
    """Remove a PDF and its chunks; the AI stops answering from it."""
    await document_services.delete_document(session, document_id)
