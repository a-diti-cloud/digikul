from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ModuleCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)


class ModuleUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=200)


class LessonCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    is_preview: bool = False
    is_published: bool = False
    is_required: bool = True


class LessonUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    is_preview: bool | None = None
    is_published: bool | None = None
    is_required: bool | None = None


class OrderRequest(BaseModel):
    ids: list[int]


class MaterialCreate(BaseModel):
    kind: Literal["TEXT", "VIDEO"]
    title: str = Field(min_length=1, max_length=200)
    text_content: str | None = Field(None, max_length=100000)
    url: str | None = Field(None, max_length=500)

    @model_validator(mode="after")
    def check(self):
        if self.kind == "TEXT" and not (self.text_content or "").strip():
            raise ValueError("TEXT materials need text_content")
        if self.kind == "VIDEO":
            if not self.url or not self.url.lower().startswith(("http://", "https://")):
                raise ValueError("VIDEO materials need an http(s) url")
        return self


class MaterialUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    text_content: str | None = Field(None, max_length=100000)
    url: str | None = Field(None, max_length=500)


class MaterialOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    lesson_id: int
    kind: str
    title: str
    text_content: str | None
    url: str | None
    original_filename: str | None
    position: int


class LessonOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    module_id: int
    course_id: int = 0
    title: str
    position: int
    is_preview: bool
    is_published: bool
    is_required: bool
    access: str = ""
    materials: list[MaterialOut] = []


class OutlineLesson(BaseModel):
    id: int
    title: str
    position: int
    is_preview: bool
    is_published: bool
    is_required: bool
    completed: bool = False


class OutlineModule(BaseModel):
    id: int
    title: str
    position: int
    lessons: list[OutlineLesson]
