import os
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Annotated, BinaryIO, Literal
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import String, cast, exists, func, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.config import PROJECT_ROOT, get_settings
from app.db import get_db
from app.errors import AppError
from app.models import Resource as ResourceModel
from app.models import ResourceTag, Subject, User, UserRole
from app.schemas import Resource as ResourceSchema
from app.schemas import ResourceSearchResponse
from app.security.dependencies import optional_current_user
from app.services.telemetry import record_event

router = APIRouter()
_RANGE_PATTERN = re.compile(r"bytes=(\d*)-(\d*)", re.IGNORECASE)
_CHUNK_SIZE = 64 * 1024


def _contains(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _search_conditions(query: str) -> list[ColumnElement[bool]]:
    tokens = query.split()
    if not tokens:
        return []

    conditions: list[ColumnElement[bool]] = []
    for token in tokens:
        pattern = _contains(token)
        tag_match = exists(
            select(1).where(
                ResourceTag.resource_id == ResourceModel.id,
                ResourceTag.tag.ilike(pattern, escape="\\"),
            )
        )
        conditions.append(
            or_(
                ResourceModel.title.ilike(pattern, escape="\\"),
                Subject.name.ilike(pattern, escape="\\"),
                cast(ResourceModel.academic_year, String).ilike(
                    pattern, escape="\\"
                ),
                tag_match,
            )
        )
    return conditions


def _resource_schema(db: Session, resource: ResourceModel) -> ResourceSchema:
    subject_name = db.scalar(select(Subject.name).where(Subject.id == resource.subject_id))
    if subject_name is None:
        raise AppError(500, "catalogue_missing", "The resource subject is missing.")
    tags = db.scalars(
        select(ResourceTag.tag)
        .where(ResourceTag.resource_id == resource.id)
        .order_by(ResourceTag.tag)
    ).all()
    return ResourceSchema(
        id=resource.id,
        subject_id=resource.subject_id,
        subject_name=subject_name,
        type=resource.type,
        title=resource.title,
        description=resource.description,
        exam_session=resource.exam_session,
        exam_type=resource.exam_type,
        academic_year=resource.academic_year,
        source_label=resource.source_label,
        provenance=resource.provenance,
        status=resource.status,
        size_bytes=resource.size_bytes,
        tags=list(tags),
        published_at=resource.published_at,
        duplicate_of=resource.duplicate_of,
    )


def _can_view_private_resource(
    db: Session,
    resource: ResourceModel,
    user: User | None,
) -> bool:
    if user is None:
        return False
    if resource.uploader_id == user.id:
        return True
    return db.scalar(
        select(UserRole.user_id).where(
            UserRole.user_id == user.id,
            UserRole.role == "admin",
        )
    ) is not None


@router.get("/resources", response_model=ResourceSearchResponse)
def search_resources(
    user: Annotated[User | None, Depends(optional_current_user)],
    db: Annotated[Session, Depends(get_db)],
    subject_id: UUID | None = None,
    resource_type: Literal["pyq", "notes"] | None = Query(default=None, alias="type"),
    year: int | None = None,
    exam_session: str | None = None,
    q: str | None = None,
    mine: bool = Query(default=False),
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
) -> ResourceSearchResponse:
    if mine and user is None:
        raise AppError(401, "unauthenticated", "Authentication is required for mine=true.")
    conditions: list[ColumnElement[bool]] = (
        [or_(ResourceModel.status == "published", ResourceModel.uploader_id == user.id)]
        if mine and user is not None
        else [ResourceModel.status == "published"]
    )
    if subject_id is not None:
        conditions.append(ResourceModel.subject_id == subject_id)
    if resource_type is not None:
        conditions.append(ResourceModel.type == resource_type)
    if year is not None:
        conditions.append(ResourceModel.academic_year == year)
    if exam_session is not None:
        conditions.append(ResourceModel.exam_session == exam_session)
    if q is not None:
        conditions.extend(_search_conditions(q))

    total = db.scalar(
        select(func.count(ResourceModel.id))
        .join(Subject, Subject.id == ResourceModel.subject_id)
        .where(*conditions)
    )
    rows = db.execute(
        select(ResourceModel, Subject.name)
        .join(Subject, Subject.id == ResourceModel.subject_id)
        .where(*conditions)
        .order_by(ResourceModel.academic_year.desc(), ResourceModel.title.asc())
        .limit(limit)
        .offset(offset)
    ).all()

    resource_ids = [resource.id for resource, _ in rows]
    tags_by_resource: dict[UUID, list[str]] = {
        resource_id: [] for resource_id in resource_ids
    }
    if resource_ids:
        tag_rows = db.execute(
            select(ResourceTag.resource_id, ResourceTag.tag)
            .where(ResourceTag.resource_id.in_(resource_ids))
            .order_by(ResourceTag.resource_id, ResourceTag.tag)
        )
        for resource_id, tag in tag_rows:
            tags_by_resource[resource_id].append(tag)

    items = [
        ResourceSchema(
            id=resource.id,
            subject_id=resource.subject_id,
            subject_name=subject_name,
            type=resource.type,
            title=resource.title,
            description=resource.description,
            exam_session=resource.exam_session,
            exam_type=resource.exam_type,
            academic_year=resource.academic_year,
            source_label=resource.source_label,
            provenance=resource.provenance,
            status=resource.status,
            size_bytes=resource.size_bytes,
            tags=tags_by_resource[resource.id],
            published_at=resource.published_at,
            duplicate_of=resource.duplicate_of,
        )
        for resource, subject_name in rows
    ]
    record_event(
        db,
        user.id if user else None,
        "search",
        {"has_query": bool(q), "result_count": total or 0},
    )
    db.commit()
    return ResourceSearchResponse(
        items=items,
        total=total or 0,
        limit=limit,
        offset=offset,
    )


def _stored_file_path(storage_key: str) -> Path:
    storage_root = Path(get_settings().STORAGE_DIR)
    if not storage_root.is_absolute():
        storage_root = PROJECT_ROOT / storage_root
    resolved_root = storage_root.resolve()

    try:
        resolved_file = (resolved_root / storage_key).resolve(strict=True)
    except (OSError, RuntimeError, ValueError) as error:
        raise AppError(
            404,
            "file_missing",
            "The resource file could not be found.",
        ) from error

    if not resolved_file.is_relative_to(resolved_root) or not resolved_file.is_file():
        raise AppError(404, "file_missing", "The resource file could not be found.")
    return resolved_file


def _open_pdf(storage_key: str) -> tuple[BinaryIO, int]:
    file_path = _stored_file_path(storage_key)
    try:
        file = file_path.open("rb")
    except OSError as error:
        raise AppError(
            404,
            "file_missing",
            "The resource file could not be found.",
        ) from error

    try:
        size = os.fstat(file.fileno()).st_size
        if b"%PDF-" not in file.read(1024):
            raise AppError(500, "file_missing", "The stored resource file is invalid.")
        file.seek(0)
    except AppError:
        file.close()
        raise
    except OSError as error:
        file.close()
        raise AppError(
            500,
            "file_missing",
            "The stored resource file could not be read.",
        ) from error
    return file, size


def _parse_range(value: str, size: int) -> tuple[int, int] | None:
    match = _RANGE_PATTERN.fullmatch(value.strip())
    if match is None or size == 0:
        return None

    first, last = match.groups()
    if not first and not last:
        return None
    try:
        if not first:
            suffix_length = int(last)
            if suffix_length == 0:
                return None
            start = max(size - suffix_length, 0)
            end = size - 1
        else:
            start = int(first)
            end = int(last) if last else size - 1
    except ValueError:
        return None

    if start >= size or end < start:
        return None
    return start, min(end, size - 1)


def _file_chunks(file: BinaryIO, start: int, length: int) -> Iterator[bytes]:
    try:
        file.seek(start)
        remaining = length
        while remaining:
            chunk = file.read(min(_CHUNK_SIZE, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk
    finally:
        file.close()


def _content_disposition(title: str, download: bool) -> str:
    safe_title = re.sub(r"[\x00-\x1f\x7f/\\]+", "_", title).strip(" .")
    if not safe_title:
        safe_title = "resource"
    filename = f"{safe_title}.pdf"
    ascii_filename = re.sub(r"[^A-Za-z0-9._-]", "_", filename)
    disposition = "attachment" if download else "inline"
    return (
        f"{disposition}; filename=\"{ascii_filename}\"; "
        f"filename*=UTF-8''{quote(filename, safe='')}"
    )


@router.get("/resources/{resource_id}/file")
def get_resource_file(
    resource_id: UUID,
    request: Request,
    user: Annotated[User | None, Depends(optional_current_user)],
    db: Annotated[Session, Depends(get_db)],
    download: bool = Query(default=False),
) -> Response:
    resource = db.get(ResourceModel, resource_id)
    if resource is None:
        raise AppError(404, "file_missing", "The resource file could not be found.")
    if resource.status == "unpublished" or (
        resource.status != "published"
        and not _can_view_private_resource(db, resource, user)
    ):
        raise AppError(404, "file_missing", "The resource file could not be found.")

    file, size = _open_pdf(resource.storage_key)
    range_header = request.headers.get("range")
    byte_range = _parse_range(range_header, size) if range_header else None
    if range_header and byte_range is None:
        file.close()
        return Response(
            status_code=416,
            headers={
                "Accept-Ranges": "bytes",
                "Content-Range": f"bytes */{size}",
                "X-Content-Type-Options": "nosniff",
            },
        )

    start, end = byte_range if byte_range is not None else (0, size - 1)
    length = max(end - start + 1, 0)
    status_code = 206 if byte_range is not None else 200
    headers = {
        "Accept-Ranges": "bytes",
        "Content-Length": str(length),
        "Content-Disposition": _content_disposition(resource.title, download),
        "X-Content-Type-Options": "nosniff",
    }
    if byte_range is not None:
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"

    record_event(
        db,
        user.id if user else None,
        "resource_download" if download else "resource_open",
        {"resource_id": str(resource.id)},
    )
    db.commit()
    return StreamingResponse(
        _file_chunks(file, start, length),
        status_code=status_code,
        media_type="application/pdf",
        headers=headers,
    )


@router.get("/resources/{resource_id}", response_model=ResourceSchema)
def get_resource(
    resource_id: UUID,
    user: Annotated[User | None, Depends(optional_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResourceSchema:
    resource = db.get(ResourceModel, resource_id)
    if resource is None:
        raise AppError(404, "not_found", "The resource was not found.")
    if resource.status != "published" and not _can_view_private_resource(
        db, resource, user
    ):
        raise AppError(404, "not_found", "The resource was not found.")
    return _resource_schema(db, resource)
