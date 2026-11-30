from datetime import date
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dates import today_dhaka
from app.core.errors import ConflictError, NotFoundError
from app.modules.installments import repositories
from app.modules.installments.models import Installment, PaymentMethod
from app.modules.loans import repositories as loan_repositories
from app.modules.loans.models import LoanStatus
from app.modules.settings import services as settings_services
from app.modules.users.models import User


async def list_due(
    session: AsyncSession,
    on_date: date | None = None,
    area_id: int | None = None,
) -> list[Installment]:
    rows = await repositories.list_due(
        session, on_date or date.today(), area_id=area_id
    )
    settings = await settings_services.get_settings(session)
    today = today_dhaka()
    for row in rows:
        row.late_fee = settings_services.compute_late_fee(
            settings, row.amount_due, row.amount_paid, row.due_date, today
        )
    return rows


async def pay_installment(
    session: AsyncSession,
    installment_id: int,
    amount: Decimal,
    current_user: User,
    payment_method: PaymentMethod = PaymentMethod.cash,
    transaction_id: str | None = None,
    sender_number: str | None = None,
) -> Installment:
    installment = await repositories.get_installment_by_id(
        session, installment_id
    )
    if installment is None:
        raise NotFoundError("Installment not found")
    remaining = installment.amount_due - installment.amount_paid
    if amount > remaining:
        raise ConflictError("Payment is more than the amount due")
    installment.amount_paid += amount
    installment.collected_by = current_user.id
    installment.payment_method = payment_method
    installment.transaction_id = transaction_id
    installment.sender_number = sender_number
    if installment.amount_paid == installment.amount_due:
        installment.paid_on = today_dhaka()
    await session.flush()
    unpaid = await repositories.count_unpaid_for_loan(
        session, installment.loan_id
    )
    if unpaid == 0:
        loan = await loan_repositories.get_loan_by_id(
            session, installment.loan_id
        )
        if loan is not None and loan.status == LoanStatus.active:
            loan.status = LoanStatus.closed
            await session.flush()
    await session.refresh(installment)
    return installment
