import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

__all__ = ["AuditLogOut"]


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_id: uuid.UUID | None
    actor_email: str | None
    action: str
    entity_type: str
    entity_id: str | None
    details: dict | None
    created_at: datetime
