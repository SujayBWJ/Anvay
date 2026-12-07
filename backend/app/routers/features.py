from fastapi import APIRouter

from app.config import get_settings
from app.schemas import FeatureFlags

router = APIRouter()


@router.get("/features", response_model=FeatureFlags)
def get_features() -> FeatureFlags:
    settings = get_settings()
    return FeatureFlags(
        f4_insights=settings.ENABLE_F4,
        f5_drafting=settings.ENABLE_F5,
        f7_contribute=settings.ENABLE_F7,
    )
