from pydantic import BaseModel


class SignupRequest(BaseModel):
    username: str
    email: str
    password: str
    role: str = "user"


class SigninRequest(BaseModel):
    username: str
    password: str


class ListCreate(BaseModel):
    name: str


class ListUpdate(BaseModel):
    name: str


class ItemCreate(BaseModel):
    text: str


class ItemUpdate(BaseModel):
    text: str | None = None
    done: bool | None = None
