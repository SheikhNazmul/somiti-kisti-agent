import enum
from decimal import Decimal

from sqlalchemy import Enum, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimeStampMixin

__all__ = ["LateFeeType", "SomitiSettings"]


class LateFeeType(str, enum.Enum):
    """How an overdue installment is charged: not at all, one flat
    amount, or a percentage of the installment amount."""

    none = "none"
    flat = "flat"
    percent = "percent"


class SomitiSettings(Base, TimeStampMixin):
    """The somiti's own loan rules, kept as a single row (id = 1).

    An admin edits these numbers on the settings page; every new loan
    is then created under them. The defaults follow the framework the
    Microcredit Regulatory Authority (MRA) publishes for microcredit:
    a minimum grace period of 15 days before the first installment and
    the standard 46 weekly installments of a one-year loan. The MRA
    fixes no late-fee figure, so the late fee defaults to none — the
    somiti sets its own here when it wants one.
    """

    __tablename__ = "somiti_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    installment_frequency: Mapped[str] = mapped_column(
        String(10), nullable=False, default="weekly"
    )
    grace_days: Mapped[int] = mapped_column(
        Integer, nullable=False, default=15
    )
    max_term_installments: Mapped[int] = mapped_column(
        Integer, nullable=False, default=46
    )
    default_service_charge_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("10")
    )
    max_service_charge_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("24")
    )
    late_fee_type: Mapped[LateFeeType] = mapped_column(
        Enum(LateFeeType, name="late_fee_type", native_enum=False, length=10),
        nullable=False,
        default=LateFeeType.none,
    )
    late_fee_value: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("0")
    )
    late_fee_after_days: Mapped[int] = mapped_column(
        Integer, nullable=False, default=7
    )
