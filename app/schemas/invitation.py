from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr


class InvitationCreate(BaseModel):
    email: EmailStr
    role: Literal["admin", "member"] = "member"


class InvitationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    role: str
    status: str
    expires_at: datetime


class InvitationCreated(InvitationOut):
    token: str


class InvitationAccept(BaseModel):
    token: str