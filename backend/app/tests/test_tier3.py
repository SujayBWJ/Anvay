from uuid import UUID, uuid4

from sqlalchemy import func, select

from app.config import get_settings
from app.models import (
    Draft,
    ModerationEvent,
    PyqQuestion,
    ReportRevision,
    Resource,
    ResourceFlag,
)
from app.security.rate_limit import flag_limiter
from app.security.sessions import SESSION_COOKIE_NAME
from app.tests.conftest import PDF_BYTES, add_resource


def _docx() -> bytes:
    from io import BytesIO
    from zipfile import ZIP_DEFLATED, ZipFile

    buffer = BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", "<document/>")
    return buffer.getvalue()


def _error(response, status_code: int, code: str | None = None) -> None:
    assert response.status_code == status_code, response.text
    body = response.json()
    assert "error" in body
    if code:
        assert body["error"]["code"] == code


def _project(api) -> UUID:
    response = api.client.post(
        "/api/projects",
        json={"title": "Grounded draft project", "profile_id": str(api.ids["profile"])},
    )
    assert response.status_code == 201, response.text
    return UUID(response.json()["id"])


def _contribute(client, subject_id, *, filename="paper.pdf", content=PDF_BYTES, rights=True):
    return client.post(
        "/api/resources",
        data={
            "subject_id": str(subject_id),
            "type": "pyq",
            "title": "Contributed paper",
            "academic_year": "2023",
            "exam_session": "Winter",
            "exam_type": "semester_end",
            "source_label": "Student contribution",
            "rights_confirmed": str(rights).lower(),
        },
        files={"file": (filename, content, "application/pdf")},
    )


def test_insights_gate_and_reviewed_source_aggregation(api, monkeypatch) -> None:
    _error(
        api.client.get(f"/api/subjects/{api.ids['subject']}/insights"),
        404,
        "feature_disabled",
    )
    monkeypatch.setattr(get_settings(), "ENABLE_F4", True)

    resource_id, _ = add_resource(
        api.sessions,
        api.ids["subject"],
        title="Reviewed PYQ",
        year=2022,
    )
    with api.sessions() as db:
        db.add_all(
            [
                PyqQuestion(
                    resource_id=resource_id,
                    page_ref="Page 2",
                    question_text="Explain normalization",
                    marks=5,
                    topic_id=api.ids["topic"],
                    review_status="reviewed",
                ),
                PyqQuestion(
                    resource_id=resource_id,
                    page_ref="Page 3",
                    question_text="Unreviewed extracted question",
                    marks=10,
                    topic_id=api.ids["topic"],
                    review_status="extracted",
                ),
            ]
        )
        db.commit()

    response = api.client.get(f"/api/subjects/{api.ids['subject']}/insights")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["papers_analysed"] == 1
    assert len(data["matrix"]) == 1
    cell = data["matrix"][0]
    assert cell["count"] == 1
    assert cell["marks"] == 5
    assert len(cell["sources"]) == 1
    assert cell["sources"][0]["resource_id"] == str(resource_id)
    assert data["note"] == "Based on 1 papers; not a prediction of future exams."
    _error(api.client.get(f"/api/subjects/{uuid4()}/insights"), 404, "not_found")


def test_drafting_fallback_is_labelled_and_never_creates_revision(api, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "ENABLE_F5", True)
    api.authenticate(status="guest")
    project_id = _project(api)

    response = api.client.post(
        f"/api/projects/{project_id}/drafts",
        json={"section_key": "abstract", "input_text": "The project studies databases."},
    )
    assert response.status_code == 201, response.text
    draft = response.json()
    assert draft["label"] == "AI draft"
    assert draft["model"] == "fallback"
    assert "[student to supply:" in draft["output_text"]
    assert api.client.get(f"/api/projects/{project_id}/drafts").json() == [draft]
    _error(
        api.client.post(
            f"/api/projects/{project_id}/drafts",
            json={"section_key": "missing", "input_text": "some notes"},
        ),
        400,
        "invalid_section",
    )
    _error(
        api.client.post(
            f"/api/projects/{project_id}/drafts",
            json={"section_key": "abstract", "input_text": "x" * 8001},
        ),
        422,
    )

    with api.sessions() as db:
        assert db.scalar(select(func.count(Draft.id))) == 1
        assert db.scalar(select(func.count(ReportRevision.id))) == 0

    _, other_token = api.authenticate(
        role="student", email="other@example.test", set_cookie=False
    )
    api.client.cookies.set(SESSION_COOKIE_NAME, other_token)
    _error(api.client.get(f"/api/projects/{project_id}/drafts"), 404, "not_found")


def test_contribution_moderation_flags_and_audit_events(api, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "ENABLE_F7", True)
    duplicate_id, _ = add_resource(
        api.sessions,
        api.ids["subject"],
        title="Existing paper",
        content=PDF_BYTES,
    )
    student_id, student_token = api.authenticate(
        role="student",
        email="contributor@example.test",
        set_cookie=False,
    )
    api.client.cookies.set(SESSION_COOKIE_NAME, student_token)

    denied = _contribute(api.client, api.ids["subject"], rights=False)
    _error(denied, 400, "rights_required")
    _error(
        _contribute(api.client, api.ids["subject"], filename="paper.txt"),
        415,
        "wrong_type",
    )
    _error(
        _contribute(api.client, api.ids["subject"], content=b"not a pdf"),
        400,
        "invalid_pdf",
    )

    submitted = _contribute(api.client, api.ids["subject"])
    assert submitted.status_code == 201, submitted.text
    contributed_id = UUID(submitted.json()["id"])
    assert submitted.json()["status"] == "pending_review"
    assert submitted.json()["provenance"] == "contributed"
    assert submitted.json()["duplicate_of"] == str(duplicate_id)
    mine = api.client.get("/api/resources?mine=true")
    assert any(item["id"] == str(contributed_id) for item in mine.json()["items"])

    _error(api.client.get("/api/moderation/queue"), 403, "forbidden")
    admin_id, admin_token = api.authenticate(
        role="admin",
        email="admin@example.test",
        set_cookie=False,
    )
    api.client.cookies.set(SESSION_COOKIE_NAME, admin_token)
    queue = api.client.get("/api/moderation/queue")
    assert queue.status_code == 200
    assert any(
        item["resource"]["id"] == str(contributed_id) for item in queue.json()
    )
    approved = api.client.post(
        f"/api/resources/{contributed_id}/approve",
        json={"title": "Reviewed title"},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["title"] == "Reviewed title"
    assert approved.json()["status"] == "published"
    assert api.client.get(f"/api/resources/{contributed_id}/file").status_code == 200

    _error(
        api.client.post(
            f"/api/resources/{contributed_id}/reject",
            json={"reason": "Not pending"},
        ),
        409,
        "invalid_status",
    )
    _error(
        api.client.post(
            f"/api/resources/{contributed_id}/unpublish",
            json={"reason": "   "},
        ),
        422,
        "validation_error",
    )

    api.client.cookies.set(SESSION_COOKIE_NAME, student_token)
    flag = api.client.post(
        f"/api/resources/{contributed_id}/flags",
        json={"reason": "The source needs review."},
    )
    assert flag.status_code == 201, flag.text
    assert flag.json()["reporter_id"] == str(student_id)
    api.client.cookies.set(SESSION_COOKIE_NAME, admin_token)
    flags = api.client.get("/api/moderation/flags")
    assert flags.status_code == 200
    assert any(item["id"] == flag.json()["id"] for item in flags.json())

    unpublish = api.client.post(
        f"/api/resources/{contributed_id}/unpublish",
        json={"reason": "Rights confirmation withdrawn."},
    )
    assert unpublish.status_code == 200
    assert unpublish.json()["status"] == "unpublished"
    assert api.client.get(f"/api/resources/{contributed_id}/file").status_code == 404

    api.client.cookies.set(SESSION_COOKIE_NAME, student_token)
    rejected_submission = _contribute(api.client, api.ids["subject"])
    assert rejected_submission.status_code == 201
    rejected_id = rejected_submission.json()["id"]
    api.client.cookies.set(SESSION_COOKIE_NAME, admin_token)
    rejected = api.client.post(
        f"/api/resources/{rejected_id}/reject",
        json={"reason": "Duplicate or incomplete source."},
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"

    with api.sessions() as db:
        actions = set(
            db.scalars(
                select(ModerationEvent.action).where(
                    ModerationEvent.resource_id.in_(
                        [contributed_id, UUID(rejected_id)]
                    )
                )
            )
        )
        assert {"submit", "approve", "unpublish", "reject"} <= actions
        assert db.scalar(select(ResourceFlag).where(ResourceFlag.id == UUID(flag.json()["id"])))
        assert db.get(Resource, duplicate_id) is not None
        assert admin_id != student_id


def test_tier_three_flags_default_off_and_flag_rate_limit(api, monkeypatch) -> None:
    assert api.client.get("/api/features").json() == {
        "f4_insights": False,
        "f5_drafting": False,
        "f7_contribute": False,
    }
    api.authenticate(role="student", email="student@example.test")
    _error(
        _contribute(api.client, api.ids["subject"]),
        404,
        "feature_disabled",
    )

    monkeypatch.setattr(get_settings(), "ENABLE_F7", True)
    resource_id, _ = add_resource(api.sessions, api.ids["subject"])
    monkeypatch.setattr(flag_limiter, "consume", lambda *_args, **_kwargs: 4)
    limited = api.client.post(
        f"/api/resources/{resource_id}/flags",
        json={"reason": "Please review this source."},
    )
    _error(limited, 429, "rate_limited")
    assert limited.headers["retry-after"] == "4"


def test_moderation_route_failure_conditions(api, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "ENABLE_F7", True)
    _, student_token = api.authenticate(
        role="student",
        email="moderation-failure@example.test",
        set_cookie=False,
    )
    api.client.cookies.set(SESSION_COOKIE_NAME, student_token)

    _error(
        api.client.get("/api/moderation/flags"),
        403,
        "forbidden",
    )
    _error(
        api.client.post(f"/api/resources/{uuid4()}/approve"),
        403,
        "forbidden",
    )

    _, admin_token = api.authenticate(
        role="admin",
        email="moderation-admin-failure@example.test",
        set_cookie=False,
    )
    api.client.cookies.set(SESSION_COOKIE_NAME, admin_token)
    _error(
        api.client.post(f"/api/resources/{uuid4()}/approve"),
        404,
        "not_found",
    )
    _error(
        api.client.get("/api/moderation/flags?limit=51"),
        422,
    )
