from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field

from app.modules.installments.schemas import InstallmentOut
from app.modules.loans.schemas import LoanOut
from app.modules.members.schemas import MemberBalanceOut, MemberOut

__all__ = [
    "PortalAiAsk",
    "PortalAiReply",
    "PortalChangePassword",
    "PortalGroupOut",
    "PortalLogin",
    "PortalMeOut",
    "PortalPaymentOut",
    "PortalSetPassword",
    "PortalWinningOut",
]


class PortalSetPassword(BaseModel):
    """First-time setup: the member proves who he is with the phone
    number on his member record plus his NID's last 4 digits, then
    chooses his own password."""

    phone: str = Field(min_length=6, max_length=20)
    nid_last4: str = Field(min_length=4, max_length=4)
    new_password: str = Field(min_length=6, max_length=128)


class PortalLogin(BaseModel):
    phone: str = Field(min_length=6, max_length=20)
    password: str = Field(min_length=1, max_length=128)


class PortalChangePassword(BaseModel):
    old_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=6, max_length=128)


class PortalGroupOut(BaseModel):
    group_id: int
    name: str
    amount: Decimal
    frequency: str
    status: str
    current_round: int
    total_rounds: int
    paid_this_round: bool


class PortalWinningOut(BaseModel):
    group_id: int
    group_name: str
    round_number: int
    amount: Decimal
    payment_method: str | None
    paid_on: date | None


class PortalPaymentOut(BaseModel):
    """One payment the member actually made — from the payment
    ledger, so partial payments appear with their own date."""

    installment_number: int
    amount: Decimal
    paid_on: date
    payment_method: str
    transaction_id: str | None
    collected_by_name: str | None


class PortalMeOut(BaseModel):
    """Everything the member's own passbook page shows — his data only."""

    member: MemberOut
    area_name: str | None
    balance: MemberBalanceOut
    loans: list[LoanOut]
    due_installments: list[InstallmentOut]
    groups: list[PortalGroupOut]
    winnings: list[PortalWinningOut]
    payments: list[PortalPaymentOut] = []


class PortalAiAsk(BaseModel):
    """A member asks the AI for a suggestion about his own somiti
    account — his loans, installments or savings."""

    question: str = Field(min_length=3, max_length=500)


class PortalAiReply(BaseModel):
    reply: str
