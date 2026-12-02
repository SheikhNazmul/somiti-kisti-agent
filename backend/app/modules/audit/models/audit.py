import uuid

from sqlalchemy import Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimeStampMixin

__all__ = ["AuditLog"]


class AuditLog(Base, TimeStampMixin):
    """One row per money- or state-changing action: who did it,
    what they did, and the numbers involved. Written in the same
    transaction as the action itself, so the trail cannot disagree
    with the books."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True, index=True
    )
    # A snapshot, not a join: the trail must stay readable even if
    # the account is later renamed or deactivated.
    actor_email: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    details: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
