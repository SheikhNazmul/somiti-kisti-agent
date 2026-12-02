import enum
import uuid
from datetime import date

from sqlalchemy import Boolean, Date, Enum, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimeStampMixin


class AccountType(str, enum.Enum):
    loan = "loan"
    gata = "gata"
    both = "both"


class MemberStatus(str, enum.Enum):
    # A manager's proposal waits as pending until an admin approves
    # (active) or rejects it. Only active members can borrow or join
    # a circle. Members an admin creates are active at once.
    active = "active"
    pending = "pending"
    rejected = "rejected"


class Member(Base, TimeStampMixin):
    __tablename__ = "members"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(
        String(120), nullable=False, index=True
    )
    name_bn: Mapped[str | None] = mapped_column(String(120), nullable=True)
    phone: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    nid_last4: Mapped[str] = mapped_column(String(4), nullable=False)
    area_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("areas.id"), nullable=False
    )
    account_type: Mapped[AccountType] = mapped_column(
        Enum(AccountType, name="account_type", native_enum=False, length=10),
        nullable=False,
    )
    joined_on: Mapped[date] = mapped_column(Date, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    status: Mapped[MemberStatus] = mapped_column(
        Enum(MemberStatus, name="member_status", native_enum=False, length=20),
        nullable=False,
        default=MemberStatus.active,
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    # Member portal login: the member sets this himself the first time,
    # proving who he is with his phone number + NID last 4. Null means
    # he has not set a portal password yet.
    password_hash: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    token_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
