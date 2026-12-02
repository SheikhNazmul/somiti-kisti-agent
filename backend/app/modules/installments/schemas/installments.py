import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.installments.models import PaymentMethod


class InstallmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    loan_id: int
    number: int
    due_date: date
    amount_due: Decimal
    amount_paid: Decimal
    paid_on: date | None
    collected_by: uuid.UUID | None
    payment_method: PaymentMethod
    transaction_id: str | None
    sender_number: str | None
    # Computed from the settings page's late-fee rule; not stored.
    late_fee: Decimal = Decimal("0")


class InstallmentPay(BaseModel):
    amount: Decimal = Field(gt=0)
    payment_method: PaymentMethod = PaymentMethod.cash
    transaction_id: str | None = Field(default=None, max_length=64)
    sender_number: str | None = Field(default=None, max_length=20)

    @model_validator(mode="after")
    def _require_transaction_id_for_mobile(self):
        if self.payment_method != PaymentMethod.cash and not (
            self.transaction_id and self.transaction_id.strip()
        ):
            raise ValueError(
                "A transaction ID is required for bKash/Nagad payments"
            )
        return self


class MemberPaymentOut(BaseModel):
    """One row of a member's payment ledger (the passbook history)."""

    installment_number: int
    amount: Decimal
    paid_on: date
    payment_method: PaymentMethod
    transaction_id: str | None = None
    sender_number: str | None = None
    collected_by_name: str | None = None
