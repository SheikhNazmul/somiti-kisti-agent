from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.gata.models import GataFrequency, GataGroupStatus, PaymentMethod


class GataGroupCreate(BaseModel):
    name: str = Field(min_length=3, max_length=120)
    amount: Decimal = Field(gt=0)
    frequency: GataFrequency = GataFrequency.weekly
    total_slots: int = Field(gt=0)
    start_date: date


class GataGroupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    amount: Decimal
    frequency: GataFrequency
    total_slots: int
    start_date: date
    status: GataGroupStatus


class GataMemberAdd(BaseModel):
    member_id: int


class GataMemberOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    group_id: int
    member_id: int
    position: int
    has_won: bool
    won_round: int | None


class GataPaymentCreate(BaseModel):
    member_id: int
    round_number: int = Field(ge=1)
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


class GataPaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    group_id: int
    member_id: int
    round_number: int
    amount: Decimal
    paid_on: date
    collected_by: UUID | None
    payment_method: PaymentMethod
    transaction_id: str | None
    sender_number: str | None


class GataPayoutCreate(BaseModel):
    payment_method: PaymentMethod = PaymentMethod.cash
    transaction_id: str | None = Field(default=None, max_length=64)
    receiver_number: str | None = Field(default=None, max_length=20)

    @model_validator(mode="after")
    def _require_transaction_id_for_mobile(self):
        if self.payment_method != PaymentMethod.cash and not (
            self.transaction_id and self.transaction_id.strip()
        ):
            raise ValueError(
                "A transaction ID is required for bKash/Nagad payments"
            )
        return self


class GataPayoutOut(BaseModel):
    group_id: int
    round_number: int
    winner_member_id: int
    winner_name: str
    payout_amount: Decimal
    group_status: GataGroupStatus
    payment_method: PaymentMethod
    transaction_id: str | None
    receiver_number: str | None
    paid_by_name: str
    paid_by_role: str
    paid_on: date


class GataPayoutHistoryOut(BaseModel):
    """One won round. Payment fields are null for rounds won before
    payout recording existed — the UI shows those as not recorded."""

    round_number: int
    winner_member_id: int
    winner_name: str
    amount: Decimal
    payment_method: PaymentMethod | None
    transaction_id: str | None
    receiver_number: str | None
    paid_by_name: str | None
    paid_by_role: str | None
    paid_on: date | None
    candidate_ids: list[int] | None = None
    candidate_names: list[str] = []
    drawn_at: datetime | None = None


class GataStatusOut(BaseModel):
    group_id: int
    status: GataGroupStatus
    current_round: int
    total_rounds: int
    winners_count: int
    paid_member_ids: list[int]
    unpaid_member_ids: list[int]
    unpaid_member_names: list[str]
    not_won_member_ids: list[int]
