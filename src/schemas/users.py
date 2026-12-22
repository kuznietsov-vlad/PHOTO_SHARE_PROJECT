from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from src.database.models import RoleEnum
from src.schemas.auth import USERNAME_PATTERN


class UserPublicProfileSchema(BaseModel):
    username: str
    full_name: str | None = None
    bio: str | None = None
    avatar_url: str | None = None
    role: RoleEnum
    created_at: datetime
    photos_count: int = 0

    model_config = ConfigDict(from_attributes=True)


class UserMeSchema(BaseModel):
    id: int
    username: str
    email: EmailStr
    full_name: str | None = None
    bio: str | None = None
    avatar_url: str | None = None
    role: RoleEnum
    is_active: bool
    created_at: datetime
    updated_at: datetime
    photos_count: int = 0

    model_config = ConfigDict(from_attributes=True)


class UserUpdateMeSchema(BaseModel):
    username: str | None = Field(
        default=None, min_length=3, max_length=50, pattern=USERNAME_PATTERN
    )
    full_name: str | None = Field(default=None, max_length=100)
    bio: str | None = Field(default=None, max_length=500)
    avatar_url: str | None = Field(default=None, max_length=512, pattern=r"^https?://")

    @field_validator("username")
    @classmethod
    def username_not_null(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("Username cannot be null")
        return value


class UserStatusUpdateSchema(BaseModel):
    is_active: bool


class UserRoleUpdateSchema(BaseModel):
    role: RoleEnum