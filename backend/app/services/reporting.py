from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models import (
    CheckResult as CheckResultModel,
)
from app.models import (
    CheckRun as CheckRunModel,
)
from app.models import (
    Project,
    ProjectShare,
    ReportProfile,
    ReportRevision,
    User,
    UserRole,
)
from app.schemas import CheckResult, CheckRun, CheckSummary, Profile
from app.schemas import Project as ProjectSchema
from app.services.engine_adapter import RULE_CATALOGUE as ENGINE_RULE_CATALOGUE

if isinstance(ENGINE_RULE_CATALOGUE, dict):
    RULE_CATALOGUE = ENGINE_RULE_CATALOGUE
else:
    RULE_CATALOGUE = {
        str(item["rule_id"]): str(item["name"])
        for item in ENGINE_RULE_CATALOGUE
    }


def problem(status_code: int = 404) -> AppError:
    return AppError(status_code, "not_found", "The requested resource was not found.")


def get_project_access(
    db: Session,
    project_id: UUID,
    user: User,
    *,
    write: bool = False,
) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise problem()
    if project.owner_id == user.id:
        return project
    if not write:
        is_guide = db.scalar(
            select(UserRole.user_id).where(
                UserRole.user_id == user.id,
                UserRole.role == "guide",
            )
        )
        is_shared = db.scalar(
            select(ProjectShare.project_id).where(
                ProjectShare.project_id == project.id,
                ProjectShare.guide_id == user.id,
            )
        )
        if is_guide is not None and is_shared is not None:
            return project
    raise problem()


def profile_to_schema(profile: ReportProfile) -> Profile:
    return Profile(
        id=profile.id,
        name=profile.name,
        version=profile.version,
        is_active=profile.is_active,
        rules=profile.rules_json,
        required_sections=profile.sections_json,
    )


def profile_document(profile: ReportProfile) -> dict[str, object]:
    return {
        **profile.rules_json,
        "id": str(profile.id),
        "name": profile.name,
        "version": profile.version,
        "required_sections": profile.sections_json,
    }


def pinned_profile(db: Session, project: Project) -> ReportProfile:
    profile = db.scalar(
        select(ReportProfile).where(
            ReportProfile.id == project.profile_id,
            ReportProfile.version == project.profile_version,
        )
    )
    if profile is None:
        raise AppError(
            500, "profile_missing", "The project's pinned report profile is missing."
        )
    return profile


def create_check_run(
    db: Session,
    revision: ReportRevision,
    profile_version: int,
    result: dict[str, object],
) -> CheckRunModel:
    summary = result.get("summary")
    results = result.get("results")
    warnings = result.get("warnings", [])
    if not isinstance(summary, dict) or not isinstance(results, list):
        raise AppError(
            500, "engine_invalid_result", "The report engine returned an invalid check."
        )
    required_counts = ("pass", "fail", "cannot_check", "total")
    if any(not isinstance(summary.get(key), int) for key in required_counts):
        raise AppError(
            500,
            "engine_invalid_result",
            "The report engine returned an invalid summary.",
        )
    run = CheckRunModel(
        revision_id=revision.id,
        profile_version=profile_version,
        summary_json={**summary, "warnings": warnings},
    )
    db.add(run)
    db.flush()
    for item in results:
        if not isinstance(item, dict):
            raise AppError(
                500,
                "engine_invalid_result",
                "The report engine returned an invalid result.",
            )
        rule_id = item.get("rule_id")
        if rule_id not in RULE_CATALOGUE:
            raise AppError(
                500,
                "engine_invalid_result",
                "The report engine returned an unknown rule.",
            )
        db.add(
            CheckResultModel(
                check_run_id=run.id,
                rule_id=str(rule_id),
                status=str(item.get("status", "cannot_check")),
                location_ref=item.get("location_ref"),
                detail=str(item.get("detail", "")),
                fixable=bool(item.get("fixable", False)),
            )
        )
    return run


def check_run_to_schema(db: Session, run: CheckRunModel) -> CheckRun:
    data = run.summary_json
    check_results = db.scalars(
        select(CheckResultModel)
        .where(CheckResultModel.check_run_id == run.id)
        .order_by(CheckResultModel.rule_id)
    )
    return CheckRun(
        id=run.id,
        revision_id=run.revision_id,
        profile_version=run.profile_version,
        created_at=run.created_at,
        summary=CheckSummary(
            pass_count=int(data["pass"]),
            fail=int(data["fail"]),
            cannot_check=int(data["cannot_check"]),
            total=int(data["total"]),
        ),
        warnings=list(data.get("warnings", [])),
        results=[
            CheckResult(
                rule_id=item.rule_id,
                name=RULE_CATALOGUE[item.rule_id],
                status=item.status,
                location_ref=item.location_ref,
                detail=item.detail,
                fixable=item.fixable,
            )
            for item in check_results
        ],
    )


def latest_check_run(db: Session, revision_id: UUID) -> CheckRunModel | None:
    return db.scalar(
        select(CheckRunModel)
        .where(CheckRunModel.revision_id == revision_id)
        .order_by(CheckRunModel.created_at.desc(), CheckRunModel.id.desc())
        .limit(1)
    )


def project_to_schema(db: Session, project: Project) -> ProjectSchema:
    profile = pinned_profile(db, project)
    latest_number = db.scalar(
        select(func.max(ReportRevision.number)).where(
            ReportRevision.project_id == project.id
        )
    )
    guide = db.get(User, project.guide_id) if project.guide_id else None
    from app.schemas import Guide

    return ProjectSchema(
        id=project.id,
        title=project.title,
        profile_id=project.profile_id,
        profile_version=project.profile_version,
        profile_name=profile.name,
        guide=Guide(id=guide.id, display_name=guide.display_name) if guide else None,
        latest_revision_number=latest_number or 0,
        created_at=project.created_at,
    )


def project_revisions(db: Session, project_id: UUID) -> Sequence[ReportRevision]:
    return db.scalars(
        select(ReportRevision)
        .where(ReportRevision.project_id == project_id)
        .order_by(ReportRevision.number.desc())
    ).all()
