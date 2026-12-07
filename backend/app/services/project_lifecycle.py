
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.models import (
    ChecklistItem,
    CheckResult,
    CheckRun,
    Draft,
    Event,
    FixRun,
    GuideComment,
    Project,
    ProjectShare,
    ReportRevision,
)
from app.storage import LocalDiskStorage


def delete_project_data(
    db: Session,
    project: Project,
    storage: LocalDiskStorage,
) -> int:
    revisions = db.scalars(
        select(ReportRevision).where(ReportRevision.project_id == project.id)
    ).all()
    revision_ids = [revision.id for revision in revisions]
    for revision in revisions:
        storage.delete(revision.storage_key)

    if revision_ids:
        run_ids = db.scalars(
            select(CheckRun.id).where(CheckRun.revision_id.in_(revision_ids))
        ).all()
        if run_ids:
            db.execute(delete(CheckResult).where(CheckResult.check_run_id.in_(run_ids)))
        db.execute(
            delete(FixRun).where(
                or_(
                    FixRun.source_revision_id.in_(revision_ids),
                    FixRun.output_revision_id.in_(revision_ids),
                )
            )
        )
        db.execute(delete(CheckRun).where(CheckRun.revision_id.in_(revision_ids)))
        db.execute(delete(ReportRevision).where(ReportRevision.id.in_(revision_ids)))
    db.execute(delete(ChecklistItem).where(ChecklistItem.project_id == project.id))
    db.execute(delete(GuideComment).where(GuideComment.project_id == project.id))
    db.execute(delete(Draft).where(Draft.project_id == project.id))
    db.execute(delete(ProjectShare).where(ProjectShare.project_id == project.id))
    events = db.scalars(select(Event)).all()
    for event in events:
        if event.props_json.get("project_id") == str(project.id):
            db.delete(event)
    db.delete(project)
    return len(revisions)
