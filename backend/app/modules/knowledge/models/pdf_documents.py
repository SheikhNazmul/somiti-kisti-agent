import uuid

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimeStampMixin


class KnowledgeDocument(Base, TimeStampMixin):
    """A PDF the admin uploaded so the AI can answer from it.

    The file itself is not kept: its text is split into chunks and
    stored as embeddings in knowledge_chunks under the source
    "pdf-{id}". Deleting the document removes those chunks, and the
    AI stops answering from it.
    """

    __tablename__ = "knowledge_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    chunk_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
