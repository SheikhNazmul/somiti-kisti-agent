from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError
from app.modules.settings import repositories
from app.modules.settings.models import LateFeeType, SomitiSettings
from app.modules.settings.schemas import SettingsUpdate

__all__ = ["compute_late_fee", "get_settings", "update_settings"]

CENT = Decimal("0.01")


async def get_settings(session: AsyncSession) -> SomitiSettings:
    """The one settings row, created with the defaults on first use."""
    row = await repositories.get_settings_row(session)
    if row is None:
        row = await repositories.add_settings(
            session, SomitiSettings(id=repositories.SETTINGS_ROW_ID)
        )
    return row


async def update_settings(
    session: AsyncSession, data: SettingsUpdate
) -> SomitiSettings:
    row = await get_settings(session)
    for field in (
        "grace_days",
        "max_term_installments",
        "default_service_charge_pct",
        "max_service_charge_pct",
        "late_fee_type",
        "late_fee_value",
        "late_fee_after_days",
    ):
        value = getattr(data, field)
        if value is not None:
            setattr(row, field, value)
    if row.default_service_charge_pct > row.max_service_charge_pct:
        raise ConflictError(
            "The default service charge cannot be higher than the "
            "maximum service charge"
        )
    await session.flush()
    await session.refresh(row)
    return row


def compute_late_fee(
    settings: SomitiSettings,
    amount_due: Decimal,
    amount_paid: Decimal,
    due_date: date,
    today: date,
) -> Decimal:
    """The late fee one installment carries today, per the settings.

    No fee while the installment is fully paid, while the fee is
    switched off, or until the configured number of days after the
    due date has passed. A flat fee is charged once; a percent fee is
    that percentage of the installment amount.
    """
    if settings.late_fee_type == LateFeeType.none:
        return Decimal("0.00")
    if amount_paid >= amount_due:
        return Decimal("0.00")
    if (today - due_date).days <= settings.late_fee_after_days:
        return Decimal("0.00")
    if settings.late_fee_type == LateFeeType.flat:
        return settings.late_fee_value
    return (amount_due * settings.late_fee_value / 100).quantize(
        CENT, rounding=ROUND_HALF_UP
    )
