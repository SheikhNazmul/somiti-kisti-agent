import enum
import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimeStampMixin


class PaymentMethod(str, enum.Enum):
    """How a payment was received: cash in hand, or a manual
    mobile-banking transfer (bKash / Nagad) with its transaction id."""

    cash = "cash"
    bkash = "bkash"
    nagad = "nagad"


class Installment(Base, TimeStampMixin):
    __tablename__ = "installments"
    __table_args__ = (
        UniqueConstraint("loan_id", "number", name="uq_installments_loan_number"),
        CheckConstraint(
            "amount_due > 0", name="ck_installments_amount_due_positive"
        ),
        CheckConstraint(
            "amount_paid >= 0", name="ck_installments_amount_paid_non_negative"
        ),
        CheckConstraint(
            "amount_paid <= amount_due",
            name="ck_installments_amount_paid_not_over_due",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    loan_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("loans.id", ondelete="CASCADE"),
        nullable=False,
    )
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    amount_due: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    amount_paid: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0")
    )
    # The late fee is assessed once, when it first falls due, and
    # then frozen in late_fee_charged (NULL = not assessed yet);
    # late_fee_paid tracks how much of it the member has paid. The
    # fee is collected before the installment itself.
    late_fee_charged: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2), nullable=True
    )
    late_fee_paid: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0"), server_default="0"
    )
    paid_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    collected_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    # The most recent payment's method; for bKash/Nagad the transaction
    # id (and the sender's number when given) are kept with it.
    payment_method: Mapped[PaymentMethod] = mapped_column(
        Enum(PaymentMethod, name="payment_method", native_enum=False, length=10),
        nullable=False,
        default=PaymentMethod.cash,
        server_default=PaymentMethod.cash.value,
    )
    transaction_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    sender_number: Mapped[str | None] = mapped_column(
        String(20), nullable=True
    )


class InstallmentPayment(Base, TimeStampMixin):
    """One row per collection against an installment.

    An installment can be paid in parts; until now only the running
    total survived, so a partial payment's date, method and collector
    were lost. This table is the real ledger: Installment.amount_paid
    stays as the sum of these rows, and collection totals are read
    from here.
    """

    __tablename__ = "installment_payments"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_installment_payments_amount_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    installment_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("installments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    paid_on: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    collected_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    payment_method: Mapped[PaymentMethod] = mapped_column(
        Enum(PaymentMethod, name="payment_method", native_enum=False, length=10),
        nullable=False,
        default=PaymentMethod.cash,
        server_default=PaymentMethod.cash.value,
    )
    transaction_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    sender_number: Mapped[str | None] = mapped_column(
        String(20), nullable=True
    )
