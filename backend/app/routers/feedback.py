from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.errors import AppError
from app.llm.adapter import LLMClient, LLMUnavailable
from app.llm.prompts import COMMENTS_SYSTEM_PROMPT
from app.models import (
    ChecklistItem,
    Event,
    GuideComment,
    ReportRevision,
    User,
)
from app.schemas import (
    ChecklistItem as ChecklistItemSchema,
)
from app.schemas import (
    ChecklistItemPatch,
    CommentCreate,
    GuideCommentCreate,
    Readiness,
)
from app.security.dependencies import current_user, require_role
from app.services.engine_adapter import fallback_parse_comments, map_comment_to_rule
from app.services.readiness import project_readiness
from app.services.reporting import get_project_access
from app.services.telemetry import record_event

router = APIRouter()
_guide_user = require_role("guide")


class ParsedItem(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    text: str
    category: Literal["format", "content", "other"]
    linked_rule_id: Literal[
        "R01", "R02", "R03", "R04", "R05", "R06", "R07", "R08", "R09", "R10"
    ] | None = None


class ParsedComments(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    items: list[ParsedItem]


def _daily_llm_count(db: Session, user_id: UUID) -> int:
    now = datetime.now(UTC)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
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


def _parse_items(
    db: Session,
    user: User,
    raw_text: str,
) -> list[dict[str, str | None]]:
    fallback = fallback_parse_comments(raw_text)
    settings = get_settings()
    parsed: list[dict[str, str | None]] = []
    if (
        settings.LLM_API_KEY
        and settings.LLM_MODEL
        and _daily_llm_count(db, user.id) < settings.LLM_DAILY_LIMIT
    ):
        try:
            model_result = LLMClient().complete_json(
                COMMENTS_SYSTEM_PROMPT,
                f"<user_data>\n{raw_text}\n</user_data>",
                ParsedComments,
                timeout=20,
            )
            items = model_result.get("items", [])
            if isinstance(items, list):
                parsed = [
                    {
                        "text": item["text"].strip()[:500],
                        "category": item["category"],
                        "linked_rule_id": item.get("linked_rule_id"),
                    }
                    for item in items
                    if isinstance(item, dict)
                    and isinstance(item.get("text"), str)
                    and item["text"].strip()
                ]
            record_event(db, user.id, "llm_call")
        except LLMUnavailable:
            record_event(db, user.id, "llm_call")
        # A configured model that failed or returned no usable items falls back below.

    nonempty_lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    if len(parsed) < len(nonempty_lines):
        parsed.extend(
            {
                "text": str(item["text"])[:500],
                "category": str(item["category"]),
                "linked_rule_id": item.get("linked_rule_id"),
            }
            for item in fallback[len(parsed):]
        )
    if not parsed:
        parsed = [
            {
                "text": str(item["text"])[:500],
                "category": str(item["category"]),
                "linked_rule_id": item.get("linked_rule_id"),
            }
            for item in fallback
        ]
    for item in parsed:
        if not item["linked_rule_id"]:
            item["linked_rule_id"] = map_comment_to_rule(str(item["text"]))
    return parsed


def _round_number(db: Session, project_id: UUID) -> int:
    return int(
        db.scalar(
            select(func.max(ReportRevision.number)).where(
                ReportRevision.project_id == project_id
            )
        )
        or 0
    )


def _save_comment_items(
    db: Session,
    project_id: UUID,
    author_id: UUID,
    raw_text: str,
    source: Literal["student", "guide"],
    category_override: str | None = None,
) -> list[ChecklistItemSchema]:
    db.add(
        GuideComment(
            project_id=project_id,
            author_id=author_id,
            raw_text=raw_text,
            round_number=_round_number(db, project_id),
        )
    )
    author = db.get(User, author_id)
    if author is None:
        raise AppError(401, "unauthenticated", "Authentication is required.")
    items = _parse_items(db, author, raw_text)
    result: list[ChecklistItem] = []
    for parsed in items:
        category = category_override or parsed["category"] or "other"
        item = ChecklistItem(
            project_id=project_id,
            text=str(parsed["text"])[:500],
            category=category,
            source=source,
            status="open",
            resolved_by=None,
            linked_rule_id=parsed["linked_rule_id"],
        )
        db.add(item)
        result.append(item)
    record_event(
        db,
        author_id,
        "comment_parsed",
        {"item_count": len(result), "project_id": str(project_id)},
    )
    db.flush()
    return [_checklist_schema(item) for item in result]


def _checklist_schema(item: ChecklistItem) -> ChecklistItemSchema:
    return ChecklistItemSchema(
        id=item.id,
        project_id=item.project_id,
        text=item.text,
        category=item.category,
        source=item.source,
        status=item.status,
        resolved_by=item.resolved_by,
        linked_rule_id=item.linked_rule_id,
        created_at=item.created_at,
    )


@router.post(
    "/projects/{project_id}/comments",
    response_model=list[ChecklistItemSchema],
    status_code=201,
)
def add_student_comments(
    project_id: UUID,
    body: CommentCreate,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[ChecklistItemSchema]:
    project = get_project_access(db, project_id, user, write=True)
    items = _save_comment_items(
        db,
        project.id,
        user.id,
        body.raw_text,
        "student",
    )
    db.commit()
    return items


@router.post(
    "/projects/{project_id}/guide-comments",
    response_model=list[ChecklistItemSchema],
    status_code=201,
)
def add_guide_comments(
    project_id: UUID,
    body: GuideCommentCreate,
    user: Annotated[User, Depends(_guide_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[ChecklistItemSchema]:
    project = get_project_access(db, project_id, user)
    if project.owner_id == user.id:
        raise AppError(404, "not_found", "The requested project was not found.")
    items = _save_comment_items(
        db,
        project.id,
        user.id,
        body.raw_text,
        "guide",
        body.category,
    )
    db.commit()
    return items


@router.get(
    "/projects/{project_id}/checklist",
    response_model=list[ChecklistItemSchema],
)
def get_checklist(
    project_id: UUID,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[ChecklistItemSchema]:
    project = get_project_access(db, project_id, user)
    items = db.scalars(
        select(ChecklistItem)
        .where(ChecklistItem.project_id == project.id)
        .order_by(ChecklistItem.created_at, ChecklistItem.id)
    )
    return [_checklist_schema(item) for item in items]


@router.patch("/checklist-items/{item_id}", response_model=ChecklistItemSchema)
def update_checklist_item(
    item_id: UUID,
    body: ChecklistItemPatch,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ChecklistItemSchema:
    item = db.get(ChecklistItem, item_id)
    if item is None:
        raise AppError(404, "not_found", "The checklist item was not found.")
    get_project_access(db, item.project_id, user, write=True)
    changes = body.model_dump(exclude_unset=True)
    if "text" in changes and changes["text"] is not None:
        text = changes["text"].strip()
        if not text:
            raise AppError(422, "validation_error", "Checklist text cannot be empty.")
        item.text = text
    if "category" in changes and changes["category"] is not None:
        item.category = changes["category"]
    if "status" in changes and changes["status"] is not None:
        item.status = changes["status"]
        item.resolved_by = "manual" if item.status == "resolved" else None
        if item.status == "resolved":
            record_event(
                db,
                user.id,
                "item_resolved",
                {"item_id": str(item.id), "project_id": str(item.project_id)},
            )
    db.commit()
    db.refresh(item)
    return _checklist_schema(item)


@router.get("/projects/{project_id}/readiness", response_model=Readiness)
def get_readiness(
    project_id: UUID,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Readiness:
    project = get_project_access(db, project_id, user)
    return project_readiness(db, project.id)
