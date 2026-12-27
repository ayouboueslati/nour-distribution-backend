from pydantic import BaseModel, EmailStr, ConfigDict, Field
from typing import Optional
from datetime import datetime


class ContactSettingsBase(BaseModel):
    phone: str = Field(..., min_length=1, max_length=100)
    phone_hours: Optional[str] = Field(None, max_length=100)
    email: EmailStr
    email_note: Optional[str] = Field(None, max_length=100)
    address_line1: str = Field(..., min_length=1, max_length=255)
    address_line2: Optional[str] = Field(None, max_length=255)
    weekday_hours: Optional[str] = Field(None, max_length=100)
    saturday_hours: Optional[str] = Field(None, max_length=100)
    sunday_hours: Optional[str] = Field(None, max_length=100)
    maps_url: Optional[str] = None


class ContactSettingsUpdate(ContactSettingsBase):
    pass


class ContactSettingsResponse(ContactSettingsBase):
    model_config = ConfigDict(from_attributes=True)
    updated_at: Optional[datetime] = None


class ContactMessageCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    subject: str = Field(..., min_length=2, max_length=200)
    message: str = Field(..., min_length=5, max_length=3000)


class ContactMessageResponse(BaseModel):
    success: bool
    message: str
