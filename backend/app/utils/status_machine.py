"""Strict pickup status state machine enforced server-side."""
from typing import Dict, Set

from app.core.exceptions import InvalidTransitionError

ALLOWED_TRANSITIONS: Dict[str, Set[str]] = {
    "pending": {"approved", "needs_review", "rejected", "cancelled"},
    "needs_review": {"approved", "rejected", "cancelled"},
    "approved": {"assigned", "assignment_failed", "cancelled"},
    "assignment_failed": {"assigned", "approved", "cancelled"},
    "assigned": {"on_the_way", "approved", "assignment_failed", "cancelled"},
    "on_the_way": {"collected", "assigned", "cancelled"},
    "collected": {"received"},
    "received": {"processed"},
    "processed": set(),
    "rejected": set(),
    "cancelled": set(),
}

VALID_CATEGORIES = [
    "Laptop",
    "Smartphone",
    "Tablet",
    "Monitor",
    "Television",
    "Printer",
    "Battery",
    "Cables & Accessories",
    "Small Appliance",
    "Networking Gear",
]

JOURNEY_STAGES = [
    "pending",
    "approved",
    "assigned",
    "on_the_way",
    "collected",
    "received",
    "processed",
]


def ensure_valid_transition(from_status: str, to_status: str) -> None:
    allowed = ALLOWED_TRANSITIONS.get(from_status, set())
    if to_status not in allowed:
        raise InvalidTransitionError(from_status, to_status)
