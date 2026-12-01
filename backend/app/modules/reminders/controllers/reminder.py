from fastapi import APIRouter

from app.core.config import get_settings
from app.modules.reminders import services
from app.modules.reminders.dependencies import (
    AdminOrManagerUser,
    SessionDep,
)
from app.modules.reminders.schemas import (
    ReminderStatusOut,
    ReminderSummaryOut,
)

__all__ = ["reminders_router"]

reminders_router = APIRouter(prefix="/reminders", tags=["reminders"])


@reminders_router.get("/status", response_model=ReminderStatusOut)
async def reminder_status(staff: AdminOrManagerUser):
    """Whether an SMS gateway is configured — the page shows a notice
    instead of a send button when it is not."""
    return ReminderStatusOut(configured=get_settings().SMS_CONFIGURED)


@reminders_router.post("/due", response_model=ReminderSummaryOut)
async def send_due_reminders(
    session: SessionDep, staff: AdminOrManagerUser
):
    """Text every member who has a due installment."""
    return await services.send_due_reminders(session, staff)
