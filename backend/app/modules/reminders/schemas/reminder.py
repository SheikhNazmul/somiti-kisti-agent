from pydantic import BaseModel

__all__ = ["ReminderStatusOut", "ReminderSummaryOut"]


class ReminderStatusOut(BaseModel):
    configured: bool


class ReminderSummaryOut(BaseModel):
    """What one reminder run did: how many members owed money, and how
    many SMS actually went out."""

    members_due: int
    sent: int
    failed: int
    skipped: int = 0
