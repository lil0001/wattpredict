from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)


class OrganizationOut(BaseModel):
    id: int
    name: str
    plan: str
    role: str


class MemberOut(BaseModel):
    user_id: int
    email: EmailStr
    role: str


class RoleUpdate(BaseModel):
    role: Literal["admin", "member"]