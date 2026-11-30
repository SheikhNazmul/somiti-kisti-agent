from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

__all__ = ["RuleNoteCreate", "RuleNoteOut", "RuleNoteUpdate"]


class RuleNoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    content: str
    is_active: bool
    updated_at: datetime | None = None


class RuleNoteCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    content: str = Field(min_length=5, max_length=5000)


class RuleNoteUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    content: str | None = Field(default=None, min_length=5, max_length=5000)
    is_active: bool | None = None
