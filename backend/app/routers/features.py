from fastapi import APIRouter

from app.schemas import FeatureFlags

router = APIRouter()


@router.get("/features", response_model=FeatureFlags)
def get_features() -> FeatureFlags:
    return FeatureFlags(
        f4_insights=False,
        f5_drafting=False,
        f7_contribute=False,
    )
