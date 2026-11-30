from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.settings.models import LateFeeType

__all__ = ["SettingsOut", "SettingsUpdate"]


class SettingsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    installment_frequency: str
    grace_days: int
    max_term_installments: int
    default_service_charge_pct: Decimal
    max_service_charge_pct: Decimal
    late_fee_type: LateFeeType
    late_fee_value: Decimal
    late_fee_after_days: int
    updated_at: datetime | None = None


class SettingsUpdate(BaseModel):
    grace_days: int | None = Field(default=None, ge=0, le=60)
    max_term_installments: int | None = Field(default=None, ge=1, le=104)
    default_service_charge_pct: Decimal | None = Field(
        default=None, ge=0, le=50
    )
    max_service_charge_pct: Decimal | None = Field(
        default=None, ge=0, le=50
    )
    late_fee_type: LateFeeType | None = None
    late_fee_value: Decimal | None = Field(default=None, ge=0)
    late_fee_after_days: int | None = Field(default=None, ge=0, le=90)
