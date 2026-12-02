import enum
import uuid

from sqlalchemy import (
    Boolean,
    Column,
    Enum,
    ForeignKey,
    Integer,
    String,
    Table,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimeStampMixin

# The areas a manager or collector works in. A manager may cover at
# most 5 areas and a collector at most 2 (the caps are enforced in the
# users service); admins need no area. users.area_id stays as the
# primary (first) area for the places that show a single area.
user_areas = Table(
    "user_areas",
    Base.metadata,
    Column(
        "user_id",
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "area_id",
        Integer,
        ForeignKey("areas.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class UserRole(str, enum.Enum):
    admin = "admin"
    collector = "collector"
    manager = "manager"


class User(Base, TimeStampMixin):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role", native_enum=False, length=20),
        nullable=False,
        default=UserRole.collector,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    # The one owner account (see the seed): its role can never be
    # changed and it can never be deactivated through the API.
    is_owner: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    token_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    area_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("areas.id"), nullable=True
    )
    areas: Mapped[list["Area"]] = relationship(  # noqa: F821
        "Area", secondary=user_areas, lazy="selectin"
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    # A collector's supervisor: the manager he works under. Only
    # collectors have one; the users service checks that the named
    # supervisor is an active manager covering one of his areas.
    manager_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )

    @property
    def area_ids(self) -> list[int]:
        """All assigned area ids (area_id alone is only the primary)."""
        return [area.id for area in self.areas]
