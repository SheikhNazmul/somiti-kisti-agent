from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.dates import today_dhaka
from app.core.errors import ConflictError
from app.integrations.sms import client as sms_client
from app.modules.installments import services as installment_services
from app.modules.loans import repositories as loan_repositories
from app.modules.members import repositories as member_repositories
from app.modules.reminders import repositories
from app.modules.reminders.models import SmsLog
from app.modules.reminders.schemas import ReminderSummaryOut
from app.modules.users.models import User

__all__ = ["send_due_reminders"]


def _message(member_name: str, count: int, total) -> str:
    return (
        f"প্রিয় {member_name}, আপনার {count}টি কিস্তি বকেয়া আছে, "
        f"মোট {total:.0f} টাকা। অনুগ্রহ করে দ্রুত কালেক্টরের কাছে "
        f"কিস্তি জমা দিন। — Kisti Apa সমিতি"
    )


async def send_due_reminders(
    session: AsyncSession, staff: User
) -> ReminderSummaryOut:
    """One SMS to every member with a due installment, telling him how
    many installments he owes and the total. Every attempt is logged.
    Without a configured gateway nothing is sent at all."""
    if not get_settings().SMS_CONFIGURED:
        raise ConflictError(
            "SMS gateway is not configured. Set SMS_API_KEY and "
            "SMS_SENDER_ID first."
        )
    due = await installment_services.list_due(
        session, on_date=today_dhaka(), viewer=staff
    )
    by_member: dict[int, dict] = {}
    loans: dict[int, int] = {}
    for row in due:
        if row.loan_id not in loans:
            loan = await loan_repositories.get_loan_by_id(session, row.loan_id)
            if loan is None:
                continue
            loans[row.loan_id] = loan.member_id
        member_id = loans[row.loan_id]
        entry = by_member.setdefault(member_id, {"count": 0, "total": row.amount_due.__class__(0)})
        entry["count"] += 1
        entry["total"] += row.amount_due - row.amount_paid

    from datetime import datetime, time, timedelta

    from app.core.dates import DHAKA

    day_start = datetime.combine(today_dhaka(), time.min, tzinfo=DHAKA)
    day_end = day_start + timedelta(days=1)
    members_by_id = await member_repositories.get_members_by_ids(
        session, list(by_member)
    )
    sent = 0
    failed = 0
    skipped = 0
    for member_id, entry in by_member.items():
        member = members_by_id.get(member_id)
        if member is None:
            continue
        if await repositories.has_sent_in_window(
            session, member.id, day_start, day_end
        ):
            skipped += 1
            continue
        message = _message(member.full_name, entry["count"], entry["total"])
        status = "sent"
        response_text: str | None = None
        try:
            response_text = await sms_client.send_sms(member.phone, message)
            sent += 1
        except Exception as err:  # one bad number must not stop the run
            status = "failed"
            response_text = str(getattr(err, "message", err))[:200]
            failed += 1
        await repositories.add_log(
            session,
            SmsLog(
                member_id=member.id,
                phone=member.phone,
                message=message,
                status=status,
                provider_response=response_text,
                sent_by=staff.id,
            ),
        )
    return ReminderSummaryOut(
        members_due=len(by_member), sent=sent, failed=failed, skipped=skipped
    )
