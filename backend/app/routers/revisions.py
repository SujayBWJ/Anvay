import hashlib
import logging
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError
from app.models import (
    ChecklistItem,
    CheckResult,
    CheckRun,
    FixRun,
    ReportRevision,
    User,
)
from app.schemas import (
    AppliedFix,
    FixResult,
    RevisionCheckResponse,
    RevisionHistoryItem,
    SkippedFix,
)
from app.schemas import (
    CheckRun as CheckRunSchema,
)
from app.schemas import (
    Revision as RevisionSchema,
)
from app.security.dependencies import current_user
from app.security.rate_limit import enforce_check_fix_limit, enforce_upload_limit
from app.security.upload_guard import read_docx_upload
from app.services.engine_adapter import (
    DocxError,
    check_report,
    fix_report,
    resolve_items,
    validate_docx,
)
from app.services.reporting import (
    check_run_to_schema,
    create_check_run,
    get_project_access,
    latest_check_run,
    pinned_profile,
    profile_document,
    project_revisions,
)
from app.services.telemetry import record_event
from app.storage import LocalDiskStorage

logger = logging.getLogger(__name__)
router = APIRouter()


def _revision_schema(
    db: Session,
    revision: ReportRevision,
    run: CheckRun | None = None,
) -> RevisionSchema:
    latest = run or latest_check_run(db, revision.id)
    if latest is None:
        raise AppError(500, "check_missing", "A revision has no persisted check run.")
    return RevisionSchema(
        id=revision.id,
        project_id=revision.project_id,
        number=revision.number,
        source=revision.source,
        created_at=revision.created_at,
        sha256=revision.sha256,
        latest_check_run_id=latest.id,
    )


def _next_revision_number(db: Session, project_id: UUID) -> int:
    revisions = project_revisions(db, project_id)
    return max((revision.number for revision in revisions), default=0) + 1


def _resolve_checklist(
    db: Session,
    project_id: UUID,
    results: list[dict[str, object]],
) -> None:
    items = db.scalars(
        select(ChecklistItem).where(ChecklistItem.project_id == project_id)
    ).all()
    engine_items = [
        {
            "id": str(item.id),
            "category": item.category,
            "status": item.status,
            "linked_rule_id": item.linked_rule_id,
            "resolved_by": item.resolved_by,
        }
        for item in items
    ]
    for change in resolve_items(engine_items, results):
        try:
            item_id = UUID(str(change["id"]))
        except (KeyError, ValueError, TypeError):
            continue
        item = next((candidate for candidate in items if candidate.id == item_id), None)
        if item is None or item.resolved_by == "manual":
            continue
        item.status = str(change["status"])
        item.resolved_by = change.get("resolved_by")
        record_event(db, None, "item_resolved", {"item_id": str(item.id)})


def _check_revision(
    db: Session,
    project_id: UUID,
    revision: ReportRevision,
    profile_version: int,
    profile: dict[str, object],
    path: Path,
    user_id: UUID,
) -> CheckRun:
    try:
        check_data = check_report(str(path), profile)
    except DocxError as error:
        raise AppError(400, error.code, error.message) from error
    run = create_check_run(db, revision, profile_version, check_data)
    results = check_data.get("results")
    if isinstance(results, list):
        _resolve_checklist(db, project_id, results)
    record_event(
        db,
        user_id,
        "check_run",
        {"revision_id": str(revision.id), "project_id": str(project_id)},
    )
    return run


@router.post(
    "/projects/{project_id}/revisions",
    response_model=RevisionCheckResponse,
    status_code=201,
)
async def upload_revision(
    project_id: UUID,
    request: Request,
    file: Annotated[UploadFile, File()],
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> RevisionCheckResponse:
    project = get_project_access(db, project_id, user, write=True)
    enforce_upload_limit(request, str(user.id))
    enforce_check_fix_limit(request, str(user.id))
    content = await read_docx_upload(file)
    storage = LocalDiskStorage()
    storage_key = storage.put(content)
    try:
        stored_path = storage.get(storage_key)
        try:
            validate_docx(str(stored_path))
        except DocxError as error:
            raise AppError(400, error.code, error.message) from error

        profile = pinned_profile(db, project)
        revision = ReportRevision(
            project_id=project.id,
            number=_next_revision_number(db, project.id),
            storage_key=storage_key,
            sha256=hashlib.sha256(content).hexdigest(),
            source="upload",
        )
        db.add(revision)
        db.flush()
        run = _check_revision(
            db,
            project.id,
            revision,
            profile.version,
            profile_document(profile),
            stored_path,
            user.id,
        )
        db.commit()
        db.refresh(revision)
        db.refresh(run)
        return RevisionCheckResponse(
            revision=_revision_schema(db, revision, run),
            check_run=check_run_to_schema(db, run),
        )
    except Exception:
        db.rollback()
        storage.delete(storage_key)
        raise


@router.get(
    "/projects/{project_id}/revisions",
    response_model=list[RevisionHistoryItem],
)
def list_revisions(
    project_id: UUID,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[RevisionHistoryItem]:
    project = get_project_access(db, project_id, user)
    history: list[RevisionHistoryItem] = []
    for revision in project_revisions(db, project.id):
        run = latest_check_run(db, revision.id)
        if run is not None:
            history.append(
                RevisionHistoryItem(
                    revision=_revision_schema(db, revision, run),
                    check_run=check_run_to_schema(db, run),
                )
            )
    return history


@router.get("/revisions/{revision_id}/checks", response_model=CheckRunSchema)
def get_revision_checks(
    revision_id: UUID,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
    run_id: UUID | None = None,
) -> CheckRunSchema:
    revision = db.get(ReportRevision, revision_id)
    if revision is None:
        raise AppError(404, "not_found", "The revision was not found.")
    get_project_access(db, revision.project_id, user)
    if run_id is None:
        run = latest_check_run(db, revision.id)
    else:
        run = db.scalar(
            select(CheckRun).where(
                CheckRun.id == run_id,
                CheckRun.revision_id == revision.id,
            )
        )
    if run is None:
        raise AppError(404, "not_found", "The check run was not found.")
    return check_run_to_schema(db, run)


@router.get("/revisions/{revision_id}/file")
def get_revision_file(
    revision_id: UUID,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> FileResponse:
    revision = db.get(ReportRevision, revision_id)
    if revision is None:
        raise AppError(404, "not_found", "The revision was not found.")
    get_project_access(db, revision.project_id, user)
    path = LocalDiskStorage().get(revision.storage_key)
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=f"revision-{revision.number}.docx",
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.post("/revisions/{revision_id}/fix", response_model=FixResult)
def fix_revision(
    revision_id: UUID,
    request: Request,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> FixResult:
    revision = db.get(ReportRevision, revision_id)
    if revision is None:
        raise AppError(404, "not_found", "The revision was not found.")
    project = get_project_access(db, revision.project_id, user, write=True)
    enforce_check_fix_limit(request, str(user.id))
    previous_run = latest_check_run(db, revision.id)
    if previous_run is None:
        raise AppError(409, "check_missing", "The revision has no check run to fix.")
    fixable = (
        db.scalar(
            select(CheckResult.id)
            .where(
                CheckResult.check_run_id == previous_run.id,
                CheckResult.status == "fail",
                CheckResult.fixable.is_(True),
            )
            .limit(1)
        )
        is not None
    )

    storage = LocalDiskStorage()
    original_path = storage.get(revision.storage_key)
    original_content = original_path.read_bytes()
    output_key: str | None = None
    work_key: str | None = None
    try:
        profile = pinned_profile(db, project)
        if fixable:
            work_key = storage.put(original_content)
            output_key = storage.put(b"")
            work_path = storage.get(work_key)
            output_path = storage.get(output_key)
            prior_check = check_run_to_schema(db, previous_run).model_dump(
                mode="json", by_alias=True
            )
            result = fix_report(
                str(work_path),
                str(output_path),
                profile_document(profile),
                prior_check,
            )
            if result.get("text_unchanged") is not True:
                logger.error("Unsafe fix refused for revision %s", revision.id)
                raise AppError(
                    500,
                    "fix_unsafe",
                    "The fixer could not confirm that report text was preserved.",
                )
            applied_data = result.get("applied", [])
            skipped_data = result.get("skipped", [])
            if not isinstance(applied_data, list) or not isinstance(skipped_data, list):
                raise AppError(
                    500, "engine_invalid_result", "The fixer returned invalid results."
                )
        else:
            output_key = storage.put(original_content)
            applied_data = []
            skipped_data = []

        output_path = storage.get(output_key)
        try:
            validate_docx(str(output_path))
        except DocxError as error:
            raise AppError(
                500, "fix_failed", "The fixed DOCX could not be validated."
            ) from error
        output_content = output_path.read_bytes()
        new_revision = ReportRevision(
            project_id=project.id,
            number=_next_revision_number(db, project.id),
            storage_key=output_key,
            sha256=hashlib.sha256(output_content).hexdigest(),
            source="fix",
        )
        db.add(new_revision)
        db.flush()
        run = _check_revision(
            db,
            project.id,
            new_revision,
            profile.version,
            profile_document(profile),
            output_path,
            user.id,
        )
        applied = [
            AppliedFix(
                rule_id=str(item["rule_id"]),
                change=str(item["change"]),
                before=str(item["before"]),
                after=str(item["after"]),
            )
            for item in applied_data
            if isinstance(item, dict)
        ]
        skipped = [
            SkippedFix(rule_id=str(item["rule_id"]), reason=str(item["reason"]))
            for item in skipped_data
            if isinstance(item, dict)
        ]
        db.add(
            FixRun(
                source_revision_id=revision.id,
                output_revision_id=new_revision.id,
                applied_rules_json=[item.model_dump() for item in applied],
            )
        )
        record_event(
            db,
            user.id,
            "fix_run",
            {"revision_id": str(new_revision.id), "project_id": str(project.id)},
        )
        db.commit()
        db.refresh(new_revision)
        db.refresh(run)
        return FixResult(
            revision=_revision_schema(db, new_revision, run),
            check_run=check_run_to_schema(db, run),
            applied=applied,
            skipped=skipped,
            text_unchanged=True,
        )
    except Exception:
        db.rollback()
        if output_key:
            storage.delete(output_key)
        raise
    finally:
        if work_key:
            storage.delete(work_key)
