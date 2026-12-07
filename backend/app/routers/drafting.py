from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.errors import AppError
from app.llm.adapter import LLMClient, LLMUnavailable
from app.llm.fallbacks import draft_fallback
from app.llm.prompts import DRAFT_SYSTEM_PROMPT
from app.models import Draft as DraftModel
from app.models import User
from app.schemas import Draft, DraftCreate
from app.security.dependencies import current_user
from app.services.llm_quota import calls_today
from app.services.reporting import get_project_access, pinned_profile
from app.services.telemetry import record_event

router = APIRouter()


class DraftOutput(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    text: str


def _section_key(section: str) -> str:
    return "_".join(section.casefold().replace("-", " ").split())


def _draft_schema(item: DraftModel) -> Draft:
    return Draft(
        id=item.id,
        section_key=item.section_key,
        input_text=item.input_text,
        output_text=item.output_text,
        model=item.model,
        label="AI draft",
        created_at=item.created_at,
    )


@router.post(
    "/projects/{project_id}/drafts",
    response_model=Draft,
    status_code=201,
)
def create_draft(
    project_id: UUID,
    body: DraftCreate,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Draft:
    settings = get_settings()
    if not settings.ENABLE_F5:
        raise AppError(404, "feature_disabled", "AI drafting is currently a Roadmap feature.")
    project = get_project_access(db, project_id, user, write=True)
    profile = pinned_profile(db, project)
    sections = {
        _section_key(section): section
        for section in profile.sections_json
    }
    if body.section_key not in sections:
        raise AppError(400, "invalid_section", "The section is not in the project's profile.")

    section_title = sections[body.section_key]
    output = draft_fallback(section_title, body.input_text)
    model = "fallback"
    if (
        settings.LLM_API_KEY
        and settings.LLM_MODEL
        and calls_today(db, user.id) < settings.LLM_DAILY_LIMIT
    ):
        try:
            result = LLMClient().complete_json(
                DRAFT_SYSTEM_PROMPT,
                f"Section: {section_title}\n<user_data>\n{body.input_text}\n</user_data>",
                DraftOutput,
                timeout=20,
            )
            output = str(result["text"])
            model = settings.LLM_MODEL
        except (LLMUnavailable, KeyError):
            output = draft_fallback(section_title, body.input_text)
        finally:
            record_event(db, user.id, "llm_call")

    draft = DraftModel(
        project_id=project.id,
        section_key=body.section_key,
        input_text=body.input_text,
        output_text=output,
        model=model,
    )
    db.add(draft)
    record_event(db, user.id, "draft_created", {"project_id": str(project.id)})
    db.commit()
    db.refresh(draft)
    return _draft_schema(draft)


@router.get("/projects/{project_id}/drafts", response_model=list[Draft])
def list_drafts(
    project_id: UUID,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[Draft]:
    if not get_settings().ENABLE_F5:
        raise AppError(404, "feature_disabled", "AI drafting is currently a Roadmap feature.")
    project = get_project_access(db, project_id, user, write=True)
    rows = db.scalars(
        select(DraftModel)
        .where(DraftModel.project_id == project.id)
        .order_by(DraftModel.created_at.desc())
    )
    return [_draft_schema(item) for item in rows]
