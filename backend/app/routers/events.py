from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError
from app.models import User
from app.schemas import EventCreate
from app.security.dependencies import optional_current_user
from app.services.telemetry import (
    ALLOWED_EVENT_NAMES,
    record_event,
    validate_event_props,
)

router = APIRouter()


@router.post("/events", status_code=status.HTTP_201_CREATED)
def create_event(
    body: EventCreate,
    user: Annotated[User | None, Depends(optional_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str]:
    if body.name not in ALLOWED_EVENT_NAMES:
        raise AppError(400, "invalid_event", "The event name is not allowed.")
    props = validate_event_props(body.props)
    record_event(db, user.id if user else None, body.name, props)
    db.commit()
    return {"status": "ok"}
