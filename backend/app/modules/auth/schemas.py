from pydantic import BaseModel, Field


class AuthState(BaseModel):
    needs_setup: bool
    signed_in: bool


class Device(BaseModel):
    id: int
    name: str
    current: bool
    signed_in_at: str | None
    last_seen_at: str | None


class Password(BaseModel):
    password: str = Field(min_length=1, max_length=200)


class NewPassword(BaseModel):
    password: str = Field(min_length=10, max_length=200)


class PasswordChange(BaseModel):
    current: str = Field(max_length=200)
    new: str = Field(min_length=10, max_length=200)
