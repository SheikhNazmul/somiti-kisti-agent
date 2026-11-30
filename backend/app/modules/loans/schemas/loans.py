from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.loans.models import LoanStatus


class LoanCreate(BaseModel):
    member_id: int
    principal: Decimal = Field(gt=0)
    # Optional: when omitted, the settings page's default service
    # charge applies. The settings also cap the term and the charge.
    service_charge_pct: Decimal | None = Field(
        default=None, ge=0, le=50
    )
    num_installments: int = Field(gt=0)
    start_date: date


class LoanStatusUpdate(BaseModel):
    status: LoanStatus


class LoanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    member_id: int
    principal: Decimal
    service_charge_pct: Decimal
    total_payable: Decimal
    num_installments: int
    installment_amount: Decimal
    start_date: date
    status: LoanStatus
