from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

__all__ = ["ComplaintCreate", "ComplaintOut"]


class ComplaintCreate(BaseModel):
    message: str = Field(min_length=5, max_length=2000)


class ComplaintOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    member_id: int
    member_name: str | None = None
    member_phone: str | None = None
    message: str
    status: str
    created_at: datetime
    resolved_at: datetime | None = None
