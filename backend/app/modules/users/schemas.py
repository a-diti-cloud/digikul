from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    full_name: str
    bio: str | None = None
    is_active: bool
    roles: list[str]
    created_at: datetime


class UserPublic(BaseModel):
    """Safe to show to anyone (e.g. instructor info on a course page)."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    bio: str | None = None


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=1, max_length=150)
    bio: str | None = Field(None, max_length=2000)


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)
