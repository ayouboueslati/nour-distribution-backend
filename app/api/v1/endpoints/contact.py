import logging
from email.message import EmailMessage

import aiosmtplib
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.v1.deps import require_manager
from app.core.config import settings
from app.core.database import get_db
from app.core.errors import server_error
from app.models.admin_notification import AdminNotification, NotificationPriority, NotificationType
from app.models.contact_settings import ContactSettings
from app.models.user import User
from app.schemas.contact import (
    ContactMessageCreate,
    ContactMessageResponse,
    ContactSettingsResponse,
    ContactSettingsUpdate,
)

logger = logging.getLogger("nour_distribution")
router = APIRouter()


def _get_or_create_settings(db: Session) -> ContactSettings:
    record = db.query(ContactSettings).first()
    if record:
        return record

    record = ContactSettings(
        phone=settings.COMPANY_PHONE,
        phone_hours="Lun-Ven, 9h-18h",
        email=settings.COMPANY_EMAIL,
        email_note="Réponse sous 24h",
        address_line1=settings.COMPANY_ADDRESS,
        address_line2="Tunisie",
        weekday_hours="09:00 - 18:00",
        saturday_hours="09:00 - 14:00",
        sunday_hours="Fermé",
        maps_url=f"https://www.google.com/maps/search/?api=1&query={settings.COMPANY_ADDRESS.replace(' ', '+')}",
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.get("/settings", response_model=ContactSettingsResponse)
async def get_contact_settings(db: Session = Depends(get_db)):
    """Public endpoint returning company contact details."""
    try:
        return _get_or_create_settings(db)
    except HTTPException:
        raise
    except Exception as e:
        raise server_error(e, "Error retrieving contact settings")


@router.put("/settings", response_model=ContactSettingsResponse)
async def update_contact_settings(
    payload: ContactSettingsUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_manager),
):
    """Update company contact details - Manager+ only."""
    try:
        record = _get_or_create_settings(db)
        for field, value in payload.model_dump().items():
            setattr(record, field, value.strip() if isinstance(value, str) else value)
        db.commit()
        db.refresh(record)
        return record
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise server_error(e, "Error updating contact settings")


@router.post("/message", response_model=ContactMessageResponse)
async def submit_contact_message(
    payload: ContactMessageCreate,
    db: Session = Depends(get_db),
):
    """Receive a message from the public /contact form, notify admins, and email if SMTP is configured."""
    try:
        contact = _get_or_create_settings(db)

        # 1. Create an in-app admin notification so messages are never lost
        notification = AdminNotification(
            notification_type=NotificationType.ORDER_STATUS,
            priority=NotificationPriority.MEDIUM,
            title=f"Nouveau message contact : {payload.subject}",
            message=f"De : {payload.name} ({payload.email})\n\n{payload.message}",
            target_roles=["super_admin", "admin", "manager"],
            is_read=False,
        )
        db.add(notification)
        db.commit()

        # 2. Best-effort email forward via configured SMTP
        if settings.EMAIL_ENABLED and settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
            try:
                msg = EmailMessage()
                msg["Subject"] = f"[Contact] {payload.subject}"
                msg["From"] = settings.FROM_EMAIL or settings.SMTP_USERNAME
                msg["To"] = contact.email
                msg["Reply-To"] = payload.email
                msg.set_content(
                    f"Nom : {payload.name}\n"
                    f"Email : {payload.email}\n"
                    f"Sujet : {payload.subject}\n\n"
                    f"Message :\n{payload.message}\n"
                )
                await aiosmtplib.send(
                    msg,
                    hostname=settings.SMTP_SERVER,
                    port=settings.SMTP_PORT,
                    username=settings.SMTP_USERNAME,
                    password=settings.SMTP_PASSWORD,
                    start_tls=True,
                )
            except Exception as mail_err:
                logger.warning("Failed to send contact email via SMTP: %s", mail_err)

        return ContactMessageResponse(
            success=True,
            message="Votre message a bien été envoyé. Notre équipe vous répondra dans les plus brefs délais.",
        )
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise server_error(e, "Error submitting contact message")
