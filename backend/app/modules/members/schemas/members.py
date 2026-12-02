import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.members.models import AccountType, MemberStatus


class MemberCreate(BaseModel):
    full_name: str = Field(min_length=3, max_length=120)
    name_bn: str | None = Field(default=None, max_length=120)
    phone: str = Field(min_length=6, max_length=20)
    nid_last4: str = Field(min_length=4, max_length=4)
    area_id: int
    account_type: AccountType
    joined_on: date


class MemberUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=3, max_length=120)
    name_bn: str | None = Field(default=None, max_length=120)
    phone: str | None = Field(default=None, min_length=6, max_length=20)
    nid_last4: str | None = Field(default=None, min_length=4, max_length=4)
    area_id: int | None = None
    joined_on: date | None = None
    is_active: bool | None = None


class AccountTypeUpdate(BaseModel):
    account_type: AccountType


class MemberOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    name_bn: str | None = None
    phone: str
    area_id: int
    account_type: AccountType
    joined_on: date
    is_active: bool
    status: MemberStatus = MemberStatus.active
    created_by: uuid.UUID | None = None


class MemberAdminOut(MemberOut):
    """The admin member view — the only one that carries the NID."""

    nid_last4: str


class MemberBalanceOut(BaseModel):
    member_id: int
    loan_total: Decimal
    total_paid: Decimal
    remaining: Decimal
    # Sum of the late fees the member's overdue installments carry
    # today, per the settings page's late-fee rule (0 when it is off).
    late_fee_total: Decimal = Decimal("0")
