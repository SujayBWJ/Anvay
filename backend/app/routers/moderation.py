import hashlib
from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Body, Depends, File, Form, Query, Request, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.errors import AppError
from app.models import (
    ModerationEvent,
    Resource,
    ResourceFlag,
    Subject,
    User,
)
from app.routers.resources import _resource_schema
from app.schemas import (
    ModerationApproval,
    ModerationItem,
    ModerationReason,
    ResourceFlagCreate,
    ResourceFlagView,
)
from app.schemas import (
    Resource as ResourceSchema,
)
from app.security.dependencies import current_user, require_role
from app.security.rate_limit import enforce_flag_limit, enforce_upload_limit
from app.security.upload_guard import read_pdf_upload
from app.services.telemetry import record_event
from app.storage import LocalDiskStorage

router = APIRouter()
_admin_user = require_role("admin")
_student_user = require_role("student")


def _ensure_enabled() -> None:
    if not get_settings().ENABLE_F7:
        raise AppError(404, "feature_disabled", "Contribute and moderate is currently a Roadmap feature.")


def _admin_event(
    db: Session,
    resource_id: UUID,
    actor_id: UUID,
    action: str,
    note: str,
) -> None:
    db.add(
        ModerationEvent(
            resource_id=resource_id,
            actor_id=actor_id,
            action=action,
            note=note,
        )
    )


@router.post("/resources", response_model=ResourceSchema, status_code=201)
async def contribute_resource(
    request: Request,
    file: Annotated[UploadFile, File()],
    subject_id: Annotated[UUID, Form()],
    resource_type: Annotated[Literal["pyq", "notes"], Form(alias="type")],
    title: Annotated[str, Form(min_length=1, max_length=240)],
    academic_year: Annotated[int, Form(ge=1900, le=2200)],
    exam_session: Annotated[str, Form(min_length=1, max_length=80)],
    exam_type: Annotated[
        Literal["semester_end", "internal", "supplementary"], Form()
    ],
    source_label: Annotated[str, Form(min_length=1, max_length=160)],
    rights_confirmed: Annotated[bool, Form()],
    user: Annotated[User, Depends(_student_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResourceSchema:
    _ensure_enabled()
    if user.status != "active":
        raise AppError(403, "registration_required", "A registered account is required.")
    if not rights_confirmed:
        raise AppError(400, "rights_required", "Confirm that you have the right to share this PDF.")
    title = title.strip()
    exam_session = exam_session.strip()
    source_label = source_label.strip()
    if not title or not exam_session or not source_label:
        raise AppError(422, "validation_error", "Resource metadata cannot be blank.")
    enforce_upload_limit(request, str(user.id))
    if db.get(Subject, subject_id) is None:
        raise AppError(404, "not_found", "The subject was not found.")
    content = await read_pdf_upload(file)
    digest = hashlib.sha256(content).hexdigest()
    duplicate = db.scalar(
        select(Resource).where(Resource.sha256 == digest).limit(1)
    )
    storage = LocalDiskStorage()
    storage_key = storage.put(content)
    try:
        resource = Resource(
            subject_id=subject_id,
            type=resource_type,
            title=title,
            description="",
            exam_session=exam_session,
            exam_type=exam_type,
            academic_year=academic_year,
            source_label=source_label,
            provenance="contributed",
            status="pending_review",
            storage_key=storage_key,
            mime_type="application/pdf",
            size_bytes=len(content),
            sha256=digest,
            uploader_id=user.id,
            duplicate_of=duplicate.id if duplicate else None,
        )
        db.add(resource)
        db.flush()
        db.add(
            ModerationEvent(
                resource_id=resource.id,
                actor_id=user.id,
                action="submit",
                note="",
            )
        )
        db.commit()
        db.refresh(resource)
        return _resource_schema(db, resource)
    except Exception:
        db.rollback()
        storage.delete(storage_key)
        raise


@router.get("/moderation/queue", response_model=list[ModerationItem])
def moderation_queue(
    user: Annotated[User, Depends(_admin_user)],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
) -> list[ModerationItem]:
    _ensure_enabled()
    rows = db.execute(
        select(Resource, User)
        .join(User, User.id == Resource.uploader_id)
        .where(Resource.status == "pending_review")
        .order_by(Resource.id)
        .limit(limit)
        .offset(offset)
    ).all()
    items: list[ModerationItem] = []
    for resource, uploader in rows:
        submitted_at = db.scalar(
            select(ModerationEvent.created_at)
            .where(
                ModerationEvent.resource_id == resource.id,
                ModerationEvent.action == "submit",
            )
            .order_by(ModerationEvent.created_at)
            .limit(1)
        )
        if submitted_at is None:
            raise AppError(500, "submission_time_missing", "A pending resource has no submission timestamp.")
        items.append(
            ModerationItem(
                resource=_resource_schema(db, resource),
                uploader_display_name=uploader.display_name,
                duplicate_of=resource.duplicate_of,
                created_at=submitted_at,
            )
        )
    return items


def _find_pending(db: Session, resource_id: UUID) -> Resource:
    resource = db.get(Resource, resource_id)
    if resource is None:
        raise AppError(404, "not_found", "The resource was not found.")
    if resource.status != "pending_review":
        raise AppError(409, "invalid_status", "The resource is not awaiting review.")
    return resource


@router.post("/resources/{resource_id}/approve", response_model=ResourceSchema)
def approve_resource(
    resource_id: UUID,
    user: Annotated[User, Depends(_admin_user)],
    db: Annotated[Session, Depends(get_db)],
    body: Annotated[ModerationApproval | None, Body()] = None,
) -> ResourceSchema:
    _ensure_enabled()
    resource = _find_pending(db, resource_id)
    if body is not None:
        for field, value in body.model_dump(exclude_unset=True).items():
            if value is not None:
                setattr(resource, field, value.strip() if isinstance(value, str) else value)
    if not resource.title.strip() or not resource.exam_session.strip() or not resource.source_label.strip():
        raise AppError(422, "validation_error", "Resource metadata cannot be blank.")
    resource.title = resource.title.strip()
    resource.exam_session = resource.exam_session.strip()
    resource.source_label = resource.source_label.strip()
    resource.status = "published"
    resource.published_at = datetime.now(UTC)
    resource.reviewed_by = user.id
    _admin_event(db, resource.id, user.id, "approve", "")
    db.commit()
    db.refresh(resource)
    return _resource_schema(db, resource)


@router.post("/resources/{resource_id}/reject", response_model=ResourceSchema)
def reject_resource(
    resource_id: UUID,
    body: ModerationReason,
    user: Annotated[User, Depends(_admin_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResourceSchema:
    _ensure_enabled()
    if not body.reason.strip():
        raise AppError(422, "validation_error", "A moderation reason cannot be blank.")
    resource = _find_pending(db, resource_id)
    resource.status = "rejected"
    resource.reviewed_by = user.id
    _admin_event(db, resource.id, user.id, "reject", body.reason.strip())
    db.commit()
    db.refresh(resource)
    return _resource_schema(db, resource)


@router.post("/resources/{resource_id}/unpublish", response_model=ResourceSchema)
def unpublish_resource(
    resource_id: UUID,
    body: ModerationReason,
    user: Annotated[User, Depends(_admin_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResourceSchema:
    _ensure_enabled()
    if not body.reason.strip():
        raise AppError(422, "validation_error", "A moderation reason cannot be blank.")
    resource = db.get(Resource, resource_id)
    if resource is None:
        raise AppError(404, "not_found", "The resource was not found.")
    if resource.status != "published":
        raise AppError(409, "invalid_status", "Only published resources can be unpublished.")
    resource.status = "unpublished"
    _admin_event(db, resource.id, user.id, "unpublish", body.reason.strip())
    db.commit()
    db.refresh(resource)
    return _resource_schema(db, resource)


@router.post(
    "/resources/{resource_id}/flags",
    response_model=ResourceFlagView,
    status_code=201,
)
def flag_resource(
    resource_id: UUID,
    body: ResourceFlagCreate,
    request: Request,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResourceFlagView:
    _ensure_enabled()
    resource = db.get(Resource, resource_id)
    if resource is None or resource.status != "published":
        raise AppError(404, "not_found", "The resource was not found.")
    if not body.reason.strip():
        raise AppError(422, "validation_error", "A flag reason cannot be blank.")
    enforce_flag_limit(request, str(user.id))
    flag = ResourceFlag(
        resource_id=resource.id,
        reporter_id=user.id,
        reason=body.reason.strip(),
        status="open",
    )
    db.add(flag)
    record_event(db, user.id, "flag_created", {"resource_id": str(resource.id)})
    db.commit()
    db.refresh(flag)
    return ResourceFlagView(
        id=flag.id,
        resource_id=flag.resource_id,
        reporter_id=flag.reporter_id,
        reason=flag.reason,
        status=flag.status,
        resolved_by=flag.resolved_by,
        resolved_at=flag.resolved_at,
    )


@router.get("/moderation/flags", response_model=list[ResourceFlagView])
def list_flags(
    _: Annotated[User, Depends(_admin_user)],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
) -> list[ResourceFlagView]:
    _ensure_enabled()
    flags = db.scalars(
        select(ResourceFlag)
        .order_by(ResourceFlag.status, ResourceFlag.id)
        .limit(limit)
        .offset(offset)
    )
    return [
        ResourceFlagView(
            id=flag.id,
            resource_id=flag.resource_id,
            reporter_id=flag.reporter_id,
            reason=flag.reason,
            status=flag.status,
            resolved_by=flag.resolved_by,
            resolved_at=flag.resolved_at,
        )
        for flag in flags
    ]
