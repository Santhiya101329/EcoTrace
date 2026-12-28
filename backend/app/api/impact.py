"""Environmental impact analytics endpoint (role-isolated & honest estimates)."""
from typing import Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_optional
from app.core.database import get_db
from app.models.entities import User
from app.services.impact_service import compute_impact_dashboard

router = APIRouter(prefix="/dashboard", tags=["Impact Analytics"])


@router.get("/impact")
def get_impact_dashboard(
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    return compute_impact_dashboard(db, current_user=current_user)
