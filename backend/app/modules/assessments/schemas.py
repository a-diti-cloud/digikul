from typing import Literal

from pydantic import BaseModel, Field, model_validator


class OptionIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    is_correct: bool = False


class QuestionIn(BaseModel):
    kind: Literal["MCQ", "TRUE_FALSE", "DESCRIPTIVE"]
    text: str = Field(min_length=1, max_length=5000)
    points: float = Field(1, gt=0, le=1000)
    options: list[OptionIn] = []
    correct_bool: bool | None = None  # for TRUE_FALSE

    @model_validator(mode="after")
    def check(self):
        if self.kind == "MCQ":
            if not 2 <= len(self.options) <= 8:
                raise ValueError("MCQ questions need 2 to 8 options")
            if sum(o.is_correct for o in self.options) != 1:
                raise ValueError("MCQ questions need exactly one correct option")
        elif self.kind == "TRUE_FALSE":
            if self.correct_bool is None:
                raise ValueError("TRUE_FALSE questions need correct_bool")
        elif self.options:
            raise ValueError("DESCRIPTIVE questions have no options")
        return self


class QuizCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(None, max_length=3000)
    time_limit_minutes: int | None = Field(None, ge=1, le=600)
    max_attempts: int = Field(1, ge=1, le=20)
    is_published: bool = False
    questions: list[QuestionIn] = Field(min_length=1, max_length=100)


class QuizUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None, max_length=3000)
    time_limit_minutes: int | None = Field(None, ge=1, le=600)
    max_attempts: int | None = Field(None, ge=1, le=20)
    is_published: bool | None = None


class AnswerIn(BaseModel):
    question_id: int
    selected_option_id: int | None = None
    answer_text: str | None = Field(None, max_length=20000)


class SubmitRequest(BaseModel):
    answers: list[AnswerIn] = []


class ManualGrade(BaseModel):
    answer_id: int
    points: float = Field(ge=0)
    feedback: str | None = Field(None, max_length=3000)


class GradeRequest(BaseModel):
    grades: list[ManualGrade] = Field(min_length=1)
    feedback: str | None = Field(None, max_length=3000)
