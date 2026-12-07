from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Event


def calls_today(db: Session, user_id: UUID) -> int:
    midnight = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    return int(
        db.scalar(
            select(func.count(Event.id)).where(
                Event.user_id == user_id,
                Event.name == "llm_call",
                Event.created_at >= midnight,
            )
        )
        or 0
    )
