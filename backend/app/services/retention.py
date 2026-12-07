import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select

from app.config import get_settings
from app.db import SessionLocal
from app.models import (
    Draft,
    Event,
    GuideComment,
    Project,
    ReportRevision,
    UserSession,
    utc_now,
)
from app.services.project_lifecycle import delete_project_data
from app.storage import LocalDiskStorage

logger = logging.getLogger(__name__)


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def purge_expired_data() -> dict[str, int]:
    settings = get_settings()
    if settings.RETENTION_DAYS < 0:
        raise ValueError("RETENTION_DAYS cannot be negative.")
    cutoff = utc_now() - timedelta(days=settings.RETENTION_DAYS)
    deleted_projects = 0
    with SessionLocal() as db:
        storage = LocalDiskStorage()
        projects = db.scalars(select(Project)).all()
        for project in projects:
            activity_dates = [project.created_at]
            for model in (ReportRevision, GuideComment, Draft):
                latest = db.scalar(
                    select(func.max(model.created_at)).where(
                        model.project_id == project.id
                    )
                )
                if latest is not None:
                    activity_dates.append(latest)
            latest_event = db.scalar(
                select(func.max(Event.created_at)).where(
                    Event.props_json["project_id"].as_string() == str(project.id)
                )
            )
            if latest_event is not None:
                activity_dates.append(latest_event)
            last_activity = max(_as_utc(value) for value in activity_dates)
            if last_activity < cutoff:
                delete_project_data(db, project, storage)
                db.commit()
                deleted_projects += 1

        now = utc_now()
        expired_sessions = int(
            db.scalar(
                select(func.count(UserSession.id)).where(
                    UserSession.expires_at <= now
                )
            )
            or 0
        )
        db.execute(delete(UserSession).where(UserSession.expires_at <= now))
        db.commit()

    logger.info(
        "Retention purge removed %d projects and %d expired sessions",
        deleted_projects,
        expired_sessions,
    )
    return {"projects": deleted_projects, "sessions": expired_sessions}


def main() -> None:
    counts = purge_expired_data()
    print(f"Purged {counts['projects']} projects and {counts['sessions']} sessions.")


if __name__ == "__main__":
    main()
