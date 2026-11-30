import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class MyCollectionsOut(BaseModel):
    today: date
    week_start: date
    week_end: date
    area_id: int | None
    collected_today: Decimal
    collected_this_week: Decimal
    collected_total: Decimal
    due_this_week: Decimal


class CollectorCollectionsOut(BaseModel):
    user_id: uuid.UUID
    full_name: str
    email: str
    area_id: int | None
    area_name: str | None
    area_names: list[str] = []
    collected_today: Decimal
    collected_this_week: Decimal
    collected_total: Decimal


class ManagerCollectionsOut(BaseModel):
    user_id: uuid.UUID
    full_name: str
    area_id: int | None
    area_name: str | None
    area_names: list[str] = []
    collected_today: Decimal
    collected_this_week: Decimal
    collected_total: Decimal


class AreaCollectionsOut(BaseModel):
    today: date
    week_start: date
    week_end: date
    grand_today: Decimal
    grand_total: Decimal
    collectors: list[CollectorCollectionsOut]
    other_managers: list[ManagerCollectionsOut]
