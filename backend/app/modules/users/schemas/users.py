import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.modules.users.models import UserRole


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    role: UserRole
    is_active: bool
    is_owner: bool = False
    area_id: int | None
    area_ids: list[int] = []
    created_by: uuid.UUID | None
    manager_id: uuid.UUID | None = None


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=3, max_length=120)
    role: UserRole
    # All the areas the account works in (manager at most 5, collector
    # at most 2). area_id alone is still accepted as a one-area list.
    area_ids: list[int] = Field(default_factory=list)
    area_id: int | None = None
    # For a collector: the manager who supervises him.
    manager_id: uuid.UUID | None = None


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=3, max_length=120)
    role: UserRole | None = None
    is_active: bool | None = None
    area_ids: list[int] | None = None
    area_id: int | None = None
    # Applied only when the field is sent at all: sending null clears
    # a collector's supervisor, leaving it out keeps the current one.
    manager_id: uuid.UUID | None = None


class ChangePasswordIn(BaseModel):
    old_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=8, max_length=200)


class PasswordReset(BaseModel):
    new_password: str = Field(min_length=8)
