from sqlalchemy import Column, String, Text
from .base import BaseModel


class ContactSettings(BaseModel):
    __tablename__ = "contact_settings"

    phone = Column(String(100), nullable=False)
    phone_hours = Column(String(100), nullable=True)
    email = Column(String(255), nullable=False)
    email_note = Column(String(100), nullable=True)
    address_line1 = Column(String(255), nullable=False)
    address_line2 = Column(String(255), nullable=True)
    weekday_hours = Column(String(100), nullable=True)
    saturday_hours = Column(String(100), nullable=True)
    sunday_hours = Column(String(100), nullable=True)
    maps_url = Column(Text, nullable=True)
