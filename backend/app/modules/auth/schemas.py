from pydantic import BaseModel, EmailStr, Field, field_validator

from app.modules.users.schemas import UserOut


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=150)
    roles: list[str] = Field(default_factory=lambda: ["STUDENT"])

    @field_validator("roles")
    @classmethod
    def only_self_service_roles(cls, v: list[str]) -> list[str]:
        v = sorted(set(v))
        if not v or any(r not in ("STUDENT", "INSTRUCTOR") for r in v):
            raise ValueError("roles must be STUDENT and/or INSTRUCTOR (administrators are created by seeding)")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
