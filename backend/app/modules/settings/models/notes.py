import uuid

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimeStampMixin

__all__ = ["RuleNote"]


class RuleNote(Base, TimeStampMixin):
    """One rule or piece of information the admin adds himself.

    The built-in rule book (knowledge documents) covers how the system
    works; these notes are the somiti's own additions — a holiday
    change, a local practice, anything the staff should know. Saving a
    note also puts it into the knowledge base, so the AI assistant can
    answer managers and collectors from it.
    """

    __tablename__ = "rule_notes"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
