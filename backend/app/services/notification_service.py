"""In-app notification persistence (no fake SMS/email delivery claims)."""
from typing import Optional
from sqlalchemy.orm import Session

from app.models.entities import Notification


def create_notification(
    db: Session,
    *,
    user_id: str,
    title: str,
    body: str,
    notification_type: str = "info",
    related_entity_type: Optional[str] = None,
    related_entity_id: Optional[str] = None,
) -> Notification:
    note = Notification(
        user_id=user_id,
        title=title,
        body=body,
        notification_type=notification_type,
        related_entity_type=related_entity_type,
        related_entity_id=related_entity_id,
        channel="in_app",
        # Explicitly marked 'stored' until a client polls/displays it
        delivery_status="stored",
        is_read=False,
    )
    db.add(note)
    return note
