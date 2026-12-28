"""Reusable SQLAlchemy pagination helper."""
import math
from typing import Tuple, TypeVar
from sqlalchemy.orm import Query

T = TypeVar("T")


def paginate_query(query: Query, page: int = 1, page_size: int = 20) -> Tuple[list, int, int]:
    total_records = query.count()
    total_pages = max(1, math.ceil(total_records / page_size)) if total_records > 0 else 0
    offset = (page - 1) * page_size
    items = query.offset(offset).limit(page_size).all() if total_records > 0 and offset < total_records else []
    return items, total_records, total_pages
