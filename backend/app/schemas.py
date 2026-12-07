import re
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

_EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def _normalize_email(value: object) -> object:
    if not isinstance(value, str):
        return value
    normalized = value.strip().casefold()
    if not _EMAIL_PATTERN.fullmatch(normalized):
        raise ValueError("A valid email address is required.")
    return normalized


class ApiSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class Health(ApiSchema):
    status: Literal["ok"]
    db: Literal["ok"]
    engine: Literal["real", "fake"]
    llm: Literal["configured", "not_configured"]


class FeatureFlags(ApiSchema):
    f4_insights: bool
    f5_drafting: bool
    f7_contribute: bool


class Me(ApiSchema):
    id: UUID
    display_name: str
    email: str | None
    status: Literal["guest", "active"]
    roles: list[Literal["student", "guide", "admin"]]


class RegisterRequest(ApiSchema):
    display_name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=1024)

    @field_validator("display_name", mode="before")
    @classmethod
    def trim_display_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return _normalize_email(value)


class LoginRequest(ApiSchema):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=1024)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return _normalize_email(value)


class Programme(ApiSchema):
    id: UUID
    name: str
    code: str


class Unit(ApiSchema):
    id: UUID
    subject_id: UUID
    number: int
    title: str


class Subject(ApiSchema):
    id: UUID
    code: str
    name: str
    kind: Literal["core", "elective"]
    semester_no: int


class Resource(ApiSchema):
    id: UUID
    subject_id: UUID
    subject_name: str
    type: Literal["pyq", "notes"]
    title: str
    description: str
    exam_session: str
    exam_type: Literal["semester_end", "internal", "supplementary", "N/A"]
    academic_year: int
    source_label: str
    provenance: Literal["admin_seeded", "contributed"]
    status: Literal["draft", "pending_review", "published", "rejected", "unpublished"]
    size_bytes: int
    tags: list[str]
    published_at: datetime | None
    duplicate_of: UUID | None = None


class ResourceSearchResponse(ApiSchema):
    items: list[Resource]
    total: int
    limit: int
    offset: int


class Profile(ApiSchema):
    id: UUID
    name: str
    version: int
    is_active: bool
    rules: dict[str, Any]
    required_sections: list[str]


class ProfileWrite(ApiSchema):
    name: str = Field(min_length=1, max_length=160)
    institution_id: UUID
    rules: dict[str, Any]
    required_sections: list[str] = Field(min_length=1)


class ProjectCreate(ApiSchema):
    title: str = Field(min_length=1, max_length=200)
    profile_id: UUID

    @field_validator("title", mode="before")
    @classmethod
    def trim_title(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class ProjectShareRequest(ApiSchema):
    guide_email: str = Field(min_length=3, max_length=320)

    @field_validator("guide_email", mode="before")
    @classmethod
    def normalize_guide_email(cls, value: object) -> object:
        return _normalize_email(value)


class CommentCreate(ApiSchema):
    raw_text: str = Field(min_length=1)


class GuideCommentCreate(CommentCreate):
    category: Literal["format", "content", "other"] | None = None


class ChecklistItemPatch(ApiSchema):
    text: str | None = Field(default=None, min_length=1, max_length=500)
    category: Literal["format", "content", "other"] | None = None
    status: Literal["open", "resolved"] | None = None


class DraftCreate(ApiSchema):
    section_key: str = Field(min_length=1, max_length=100)
    input_text: str = Field(min_length=1, max_length=8000)


class EventCreate(ApiSchema):
    name: str = Field(min_length=1, max_length=40)
    props: dict[str, str | int | float | bool | None] = Field(default_factory=dict)


class Guide(ApiSchema):
    id: UUID
    display_name: str


class Project(ApiSchema):
    id: UUID
    title: str
    profile_id: UUID
    profile_version: int
    profile_name: str
    guide: Guide | None
    latest_revision_number: int
    created_at: datetime


class Revision(ApiSchema):
    id: UUID
    project_id: UUID
    number: int
    source: Literal["upload", "fix"]
    created_at: datetime
    sha256: str
    latest_check_run_id: UUID


class CheckResult(ApiSchema):
    rule_id: str
    name: str
    status: Literal["pass", "fail", "cannot_check"]
    location_ref: str | None
    detail: str
    fixable: bool


class CheckSummary(ApiSchema):
    pass_count: int = Field(alias="pass")
    fail: int
    cannot_check: int
    total: int


class CheckRun(ApiSchema):
    id: UUID
    revision_id: UUID
    profile_version: int
    created_at: datetime
    summary: CheckSummary
    warnings: list[str]
    results: list[CheckResult]


class RevisionCheckResponse(ApiSchema):
    revision: Revision
    check_run: CheckRun


class RevisionHistoryItem(ApiSchema):
    revision: Revision
    check_run: CheckRun


class AppliedFix(ApiSchema):
    rule_id: str
    change: str
    before: str
    after: str


class SkippedFix(ApiSchema):
    rule_id: str
    reason: str


class FixResult(ApiSchema):
    revision: Revision
    check_run: CheckRun
    applied: list[AppliedFix]
    skipped: list[SkippedFix]
    text_unchanged: bool


class ChecklistItem(ApiSchema):
    id: UUID
    project_id: UUID
    text: str
    category: Literal["format", "content", "other"]
    source: Literal["student", "guide"]
    status: Literal["open", "resolved"]
    resolved_by: Literal["rule", "manual"] | None
    linked_rule_id: str | None
    created_at: datetime


class Readiness(ApiSchema):
    rule_pass_count: int
    rule_total: int
    open_items: int
    revision_number: int
    project_id: UUID


class InsightSource(ApiSchema):
    resource_id: UUID
    resource_title: str
    page_ref: str
    question_id: UUID


class InsightCell(ApiSchema):
    topic_id: UUID
    topic: str
    year: int
    count: int
    marks: int | None
    sources: list[InsightSource]


class Insights(ApiSchema):
    subject_id: UUID
    subject_name: str
    papers_analysed: int
    years: list[int]
    matrix: list[InsightCell]
    note: str


class Draft(ApiSchema):
    id: UUID
    section_key: str
    input_text: str
    output_text: str
    model: str
    label: Literal["AI draft"]
    created_at: datetime


class ModerationItem(ApiSchema):
    resource: Resource
    uploader_display_name: str
    duplicate_of: UUID | None
    created_at: datetime


class ResourceFlagView(ApiSchema):
    id: UUID
    resource_id: UUID
    reporter_id: UUID | None
    reason: str
    status: str
    resolved_by: UUID | None
    resolved_at: datetime | None


class ResourceFlagCreate(ApiSchema):
    reason: str = Field(min_length=1, max_length=1000)


class ModerationReason(ApiSchema):
    reason: str = Field(min_length=1, max_length=1000)


class ModerationApproval(ApiSchema):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    description: str | None = Field(default=None, max_length=4000)
    academic_year: int | None = Field(default=None, ge=1900, le=2200)
    exam_session: str | None = Field(default=None, max_length=80)
    exam_type: Literal["semester_end", "internal", "supplementary"] | None = None
    source_label: str | None = Field(default=None, max_length=160)


class ErrorDetail(ApiSchema):
    code: str
    message: str
    details: dict[str, Any]


class ErrorEnvelope(ApiSchema):
    error: ErrorDetail
