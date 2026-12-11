from pydantic import BaseModel, Field

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class RegisterIn(BaseModel):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=254)
    password: str = Field(min_length=10, max_length=128)
    display_name: str = Field(default="", max_length=50)


class LoginIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=128)


class VerifyIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)


class ResendIn(BaseModel):
    email: str = Field(max_length=254)


class GreetIn(BaseModel):
    greeting: str = Field(min_length=1, max_length=40)
