from datetime import date
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dates import today_dhaka
from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.modules.installments import repositories
from app.modules.installments.models import (
    Installment,
    InstallmentPayment,
    PaymentMethod,
)
from app.modules.loans import repositories as loan_repositories
from app.modules.members import services as member_services
from app.modules.users import repositories as user_repositories
from app.modules.loans.models import LoanStatus
from app.modules.settings import services as settings_services
from app.modules.members import repositories as member_repositories
from app.modules.users.dependencies import user_can_access_area
from app.modules.users.models import User, UserRole


async def list_due(
    session: AsyncSession,
    on_date: date | None = None,
    area_id: int | None = None,
    viewer: User | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> list[Installment]:
    area_ids = (
        list(viewer.area_ids)
        if viewer is not None and viewer.role != UserRole.admin
        else None
    )
    rows = await repositories.list_due(
        session,
        on_date or today_dhaka(),
        area_id=area_id,
        area_ids=area_ids,
        limit=limit,
        offset=offset,
    )
    settings = await settings_services.get_settings(session)
    today = today_dhaka()
    for row in rows:
        # Reads never write: the fee is only shown here. It is
        # stored (frozen) when money moves — a payment, or a loan
        # being closed — never by a list, chat or MCP read.
        row.late_fee = late_fee_outstanding(row, settings, today)
    return rows


def late_fee_outstanding(
    installment: Installment, settings, today: date
) -> Decimal:
    """The part of the installment's late fee still unpaid.

    Pure: a stored (frozen) fee wins; an unassessed one is computed
    from the settings rule for display only, and nothing is saved.
    """
    if installment.late_fee_charged is not None:
        charged = installment.late_fee_charged
    else:
        charged = settings_services.compute_late_fee(
            settings,
            installment.amount_due,
            installment.amount_paid,
            installment.due_date,
            today,
        )
    return charged - (installment.late_fee_paid or Decimal("0"))


async def freeze_late_fee(
    session: AsyncSession,
    installment: Installment,
    settings=None,
    today: date | None = None,
) -> Decimal:
    """Store the installment's late fee if it has not been assessed
    yet, and return the part still unpaid.

    Called only when money moves (a payment) or a loan is closed:
    the fee is assessed once — when the settings rule first produces
    one, or as zero when the principal is settled, so a settled
    installment is never charged afterwards — and never changes
    afterwards, even if the settings change.
    """
    if installment.late_fee_charged is None:
        if settings is None:
            settings = await settings_services.get_settings(session)
        fee = settings_services.compute_late_fee(
            settings,
            installment.amount_due,
            installment.amount_paid,
            installment.due_date,
            today or today_dhaka(),
        )
        if fee > 0 or installment.amount_paid >= installment.amount_due:
            installment.late_fee_charged = fee
            await session.flush()
    return late_fee_outstanding(
        installment,
        settings or await settings_services.get_settings(session),
        today or today_dhaka(),
    )


async def pay_installment(
    session: AsyncSession,
    installment_id: int,
    amount: Decimal,
    current_user: User,
    payment_method: PaymentMethod = PaymentMethod.cash,
    transaction_id: str | None = None,
    sender_number: str | None = None,
) -> Installment:
    installment = await repositories.get_installment_for_update(
        session, installment_id
    )
    if installment is None:
        raise NotFoundError("Installment not found")
    loan = await loan_repositories.get_loan_by_id(session, installment.loan_id)
    member = (
        await member_repositories.get_member_by_id(session, loan.member_id)
        if loan is not None
        else None
    )
    if member is None or not user_can_access_area(
        current_user, member.area_id
    ):
        raise ForbiddenError("You do not cover this member's area")
    fee_outstanding = await freeze_late_fee(session, installment)
    principal_remaining = installment.amount_due - installment.amount_paid
    if amount > principal_remaining + fee_outstanding:
        raise ConflictError("Payment is more than the amount due")
    # The fee is collected first; only the rest pays the installment.
    fee_part = min(amount, fee_outstanding)
    installment.late_fee_paid = (
        installment.late_fee_paid or Decimal("0")
    ) + fee_part
    principal_part = amount - fee_part
    await repositories.add_payment(
        session,
        InstallmentPayment(
            installment_id=installment.id,
            amount=amount,
            paid_on=today_dhaka(),
            collected_by=current_user.id,
            payment_method=payment_method,
            transaction_id=transaction_id,
            sender_number=sender_number,
        ),
    )
    installment.amount_paid += principal_part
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
    fees_left = await repositories.fee_outstanding_for_loan(
        session, installment.loan_id
    )
    if unpaid == 0 and fees_left == 0:
        if loan is not None and loan.status == LoanStatus.active:
            loan.status = LoanStatus.closed
            await session.flush()
    await session.refresh(installment)
    return installment


async def list_member_payments(
    session: AsyncSession,
    member_id: int,
    viewer: User | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> list[dict]:
    """The member's per-payment ledger for the passbook pages. With a
    viewer, the member's area must be one the viewer covers."""
    await member_services.get_member(session, member_id, viewer=viewer)
    rows = await repositories.list_payments_for_member(
        session, member_id, limit=limit, offset=offset
    )
    collector_ids = {
        payment.collected_by
        for payment, _number in rows
        if payment.collected_by is not None
    }
    collectors = await user_repositories.get_users_by_ids(
        session, collector_ids
    )
    out = []
    for payment, number in rows:
        collector = (
            collectors.get(payment.collected_by)
            if payment.collected_by is not None
            else None
        )
        out.append(
            {
                "installment_number": number,
                "amount": payment.amount,
                "paid_on": payment.paid_on,
                "payment_method": payment.payment_method,
                "transaction_id": payment.transaction_id,
                "sender_number": payment.sender_number,
                "collected_by_name": collector.full_name if collector else None,
            }
        )
    return out
