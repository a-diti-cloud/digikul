from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AssignmentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    instructions: str = Field("", max_length=20000)
    due_at: datetime | None = None
    max_points: float = Field(100, gt=0, le=10000)
    accepts_text: bool = True
    accepts_file: bool = False
    max_submissions: int = Field(1, ge=1, le=20)
    allow_late: bool = False
    is_published: bool = True

    @model_validator(mode="after")
    def need_format(self):
        if not (self.accepts_text or self.accepts_file):
            raise ValueError("Choose at least one accepted submission format (text and/or file).")
        return self


class AssignmentUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    instructions: str | None = Field(None, max_length=20000)
    due_at: datetime | None = None
    max_points: float | None = Field(None, gt=0, le=10000)
    accepts_text: bool | None = None
    accepts_file: bool | None = None
    max_submissions: int | None = Field(None, ge=1, le=20)
    allow_late: bool | None = None
    is_published: bool | None = None


class AssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    course_id: int
    title: str
    instructions: str
    due_at: datetime | None
    max_points: float
    accepts_text: bool
    accepts_file: bool
    max_submissions: int
    allow_late: bool
    is_published: bool
    created_at: datetime


class SubmissionGrade(BaseModel):
    points: float = Field(ge=0)
    feedback: str | None = Field(None, max_length=5000)
