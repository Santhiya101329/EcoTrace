"""Centralized recursive JSON-safe serialization for PostgreSQL JSON/JSONB columns and IDs."""
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
import math
from typing import Any, Optional
from uuid import UUID


def as_str_id(value: Any) -> Optional[str]:
    """Convert UUID or string identifiers safely into Optional[str]."""
    if value is None:
        return None
    if isinstance(value, UUID):
        return str(value)
    text = str(value)
    return text if text != "" else None


def make_json_safe(value: Any) -> Any:
    """Recursively convert Python objects (UUID, datetime, date, Enum, etc.) into JSON-safe primitives."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else str(value)
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Enum):
        return make_json_safe(value.value)
    if isinstance(value, Decimal):
        fval = float(value)
        return fval if math.isfinite(fval) else str(value)
    if isinstance(value, dict):
        return {str(k): make_json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [make_json_safe(v) for v in value]
    return str(value)
