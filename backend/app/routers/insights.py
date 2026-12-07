from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.errors import AppError
from app.insights.aggregate import build_subject_insights
from app.schemas import Insights

router = APIRouter()


@router.get("/subjects/{subject_id}/insights", response_model=Insights)
def get_subject_insights(
    subject_id: UUID,
    db: Annotated[Session, Depends(get_db)],
) -> Insights:
    if not get_settings().ENABLE_F4:
        raise AppError(
            404, "feature_disabled", "PYQ insights are currently a Roadmap feature."
        )
    return build_subject_insights(db, subject_id)
