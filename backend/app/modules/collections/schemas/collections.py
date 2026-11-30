import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class MyCollectionsOut(BaseModel):
    week_start: date
    week_end: date
    area_id: int | None
    collected_this_week: Decimal
    collected_total: Decimal
    due_this_week: Decimal


class CollectorCollectionsOut(BaseModel):
    user_id: uuid.UUID
    full_name: str
    email: str
    area_id: int | None
    area_name: str | None
    collected_this_week: Decimal


class ManagerCollectionsOut(BaseModel):
    user_id: uuid.UUID
    full_name: str
    area_id: int | None
    area_name: str | None
    collected_this_week: Decimal


class AreaCollectionsOut(BaseModel):
    week_start: date
    week_end: date
    collectors: list[CollectorCollectionsOut]
    other_managers: list[ManagerCollectionsOut]
