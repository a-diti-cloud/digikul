from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.users.schemas import UserPublic


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str


class CourseCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field("", max_length=10000)
    prerequisites: str | None = Field(None, max_length=3000)
    category_id: int | None = None
    delivery_mode: Literal["SELF_PACED", "INSTRUCTOR_LED"] = "SELF_PACED"


class CourseUpdate(BaseModel):
    title: str | None = Field(None, min_length=3, max_length=200)
    description: str | None = Field(None, max_length=10000)
    prerequisites: str | None = Field(None, max_length=3000)
    category_id: int | None = None
    delivery_mode: Literal["SELF_PACED", "INSTRUCTOR_LED"] | None = None


class CourseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    description: str
    prerequisites: str | None
    delivery_mode: str
    status: str
    category: CategoryOut | None
    owner: UserPublic
    created_at: datetime
    published_at: datetime | None
    enrollment_count: int = 0
    lesson_count: int = 0


class SessionCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    starts_at: datetime
    ends_at: datetime
    meeting_url: str | None = Field(None, max_length=500)
    location: str | None = Field(None, max_length=200)
    notes: str | None = Field(None, max_length=2000)

    @model_validator(mode="after")
    def check(self):
        if self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be after starts_at")
        if self.meeting_url and not self.meeting_url.lower().startswith(("http://", "https://")):
            raise ValueError("meeting_url must start with http:// or https://")
        return self


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    course_id: int
    title: str
    starts_at: datetime
    ends_at: datetime
    meeting_url: str | None
    location: str | None
    notes: str | None


class AnnouncementCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=5000)


class AnnouncementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    body: str
    created_at: datetime
