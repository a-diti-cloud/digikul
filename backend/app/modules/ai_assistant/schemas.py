from typing import Literal

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: int | None = None
    mode: Literal["auto", "navigation", "learning"] = "auto"
    course_id: int | None = None
