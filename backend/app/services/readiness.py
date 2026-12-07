from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ChecklistItem, CheckResult, CheckRun, ReportRevision
from app.schemas import Readiness


def project_readiness(db: Session, project_id: UUID) -> Readiness:
    latest_revision = db.scalar(
        select(ReportRevision)
        .where(ReportRevision.project_id == project_id)
        .order_by(ReportRevision.number.desc())
        .limit(1)
    )
    rule_pass_count = 0
    rule_total = 0
    revision_number = 0
    if latest_revision is not None:
        revision_number = latest_revision.number
        latest_run = db.scalar(
            select(CheckRun)
            .where(CheckRun.revision_id == latest_revision.id)
            .order_by(CheckRun.created_at.desc(), CheckRun.id.desc())
            .limit(1)
        )
        if latest_run is not None:
            rule_pass_count = int(
                db.scalar(
                    select(func.count(CheckResult.id)).where(
                        CheckResult.check_run_id == latest_run.id,
                        CheckResult.status == "pass",
                    )
                )
                or 0
            )
            rule_total = int(
                db.scalar(
                    select(func.count(CheckResult.id)).where(
                        CheckResult.check_run_id == latest_run.id
                    )
                )
                or 0
            )
    open_items = int(
        db.scalar(
            select(func.count(ChecklistItem.id)).where(
                ChecklistItem.project_id == project_id,
                ChecklistItem.status == "open",
            )
        )
        or 0
    )
    return Readiness(
        rule_pass_count=rule_pass_count,
        rule_total=rule_total,
        open_items=open_items,
        revision_number=revision_number,
        project_id=project_id,
    )

