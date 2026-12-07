from fastapi import APIRouter
from sqlalchemy.exc import SQLAlchemyError

from app.config import get_settings
from app.db import initialize_database
from app.errors import AppError
from app.schemas import Health
from app.services.engine_adapter import ENGINE_KIND

router = APIRouter()


@router.get("/health", response_model=Health)
def get_health() -> Health:
    try:
        initialize_database()
    except SQLAlchemyError as error:
        raise AppError(
            503,
            "database_unavailable",
            "The database is unavailable.",
        ) from error

    settings = get_settings()
    llm_configured = bool(
        settings.LLM_PROVIDER == "anthropic"
        and settings.LLM_API_KEY
        and settings.LLM_MODEL
    )
    return Health(
        status="ok",
        db="ok",
        engine=ENGINE_KIND,
        llm="configured" if llm_configured else "not_configured",
    )
