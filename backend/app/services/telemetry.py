import math
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.errors import AppError
from app.models import Event

ALLOWED_EVENT_NAMES = {
    "search",
    "resource_open",
    "resource_download",
    "check_run",
    "fix_run",
    "item_resolved",
    "comment_parsed",
    "draft_created",
    "llm_call",
    "flag_created",
}
_CONTENT_KEYS = {
    "comment",
    "comments",
    "content",
    "document",
    "draft",
    "input",
    "input_text",
    "output",
    "output_text",
    "prompt",
    "raw_text",
    "report",
    "text",
    "token",
}


def validate_event_props(
    props: dict[str, Any],
) -> dict[str, str | int | float | bool | None]:
    if len(props) > 30:
        raise AppError(400, "invalid_event", "Event properties exceed the allowed count.")
    for key, value in props.items():
        if not isinstance(key, str) or any(
            marker in key.casefold() for marker in _CONTENT_KEYS
        ):
            raise AppError(400, "invalid_event", "Event properties cannot contain document content.")
        if not isinstance(value, (str, int, float, bool, type(None))):
            raise AppError(400, "invalid_event", "Event properties must be short scalar values.")
        if isinstance(value, str) and len(value) > 100:
            raise AppError(400, "invalid_event", "Event property strings cannot exceed 100 characters.")
        if isinstance(value, float) and not math.isfinite(value):
            raise AppError(400, "invalid_event", "Event numbers must be finite.")
    return safe_event_props(props)


def safe_event_props(
    props: dict[str, Any],
) -> dict[str, str | int | float | bool | None]:
    result: dict[str, str | int | float | bool | None] = {}
    for key, value in props.items():
        if (
            isinstance(key, str)
            and len(key) <= 40
            and not any(marker in key.casefold() for marker in _CONTENT_KEYS)
            and isinstance(value, (str, int, float, bool, type(None)))
            and (not isinstance(value, str) or len(value) <= 100)
            and (not isinstance(value, float) or math.isfinite(value))
        ):
            result[key] = value
    return result


def record_event(
    db: Session,
    user_id: UUID | None,
    name: str,
    props: dict[str, Any] | None = None,
) -> None:
    if name not in ALLOWED_EVENT_NAMES:
        raise ValueError(f"Unsupported telemetry event: {name}")
    db.add(
        Event(
            user_id=user_id,
            name=name,
            props_json=safe_event_props(props or {}),
        )
    )
