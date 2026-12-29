from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.schemas.scan import DashboardSummary
from app.services.product_service import ProductService

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummary)
def summary(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
) -> DashboardSummary:
    return ProductService(db).dashboard_summary(user.id)
