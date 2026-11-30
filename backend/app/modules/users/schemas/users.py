import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.modules.users.models import UserRole


class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=3, max_length=120)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    role: UserRole
    is_active: bool
    area_id: int | None
    area_ids: list[int] = []
    created_by: uuid.UUID | None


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


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=3, max_length=120)
    role: UserRole | None = None
    is_active: bool | None = None
    area_ids: list[int] | None = None
    area_id: int | None = None


class PasswordReset(BaseModel):
    new_password: str = Field(min_length=8)
