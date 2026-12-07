import json
from datetime import timedelta
from io import BytesIO
from uuid import UUID
from zipfile import ZIP_DEFLATED, ZipFile

from sqlalchemy import func, select

from app.models import (
    ChecklistItem,
    CheckResult,
    CheckRun,
    Draft,
    Event,
    GuideComment,
    Institution,
    Project,
    PyqQuestion,
    ReportProfile,
    ReportRevision,
    Resource,
    ResourceTag,
    User,
    UserRole,
    UserSession,
    utc_now,
)
from app.security.sessions import SESSION_COOKIE_NAME, hash_session_token
from app.storage import LocalDiskStorage
from app.tests.conftest import TEST_PROFILE_RULES, add_user


def _docx() -> bytes:
    buffer = BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", "<document/>")
    return buffer.getvalue()


def _project(api) -> str:
    response = api.client.post(
        "/api/projects",
        json={"title": "Pinned profile project", "profile_id": str(api.ids["profile"])},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_rule_linked_comments_resolve_reopen_and_preserve_manual_items(
    api, monkeypatch
) -> None:
    from app.routers import revisions

    api.authenticate(status="guest")
    project_id = _project(api)
    parsed = api.client.post(
        f"/api/projects/{project_id}/comments",
        json={"raw_text": "Margins are too narrow\nThe conclusion needs more evidence"},
    )
    assert parsed.status_code == 201
    rule_item, content_item = parsed.json()

    manual = ChecklistItem(
        project_id=UUID(project_id),
        text="Manually resolved margin note",
        category="format",
        source="student",
        status="resolved",
        resolved_by="manual",
        linked_rule_id="R01",
    )
    with api.sessions() as db:
        db.add(manual)
        db.commit()
        manual_id = str(manual.id)

    default_upload = api.client.post(
        f"/api/projects/{project_id}/revisions",
        files={"file": ("report.docx", _docx(), "application/octet-stream")},
    )
    assert default_upload.status_code == 201
    checklist = api.client.get(f"/api/projects/{project_id}/checklist").json()
    assert next(item for item in checklist if item["id"] == rule_item["id"])["status"] == "open"

    original_check = revisions.check_report
    status = {"r01": "pass"}

    def check_with_r01(path, profile):
        result = original_check(path, profile)
        for item in result["results"]:
            if item["rule_id"] == "R01":
                item["status"] = status["r01"]
        result["summary"] = {
            key: sum(item["status"] == key for item in result["results"])
            for key in ("pass", "fail", "cannot_check")
        }
        result["summary"]["total"] = len(result["results"])
        return result

    monkeypatch.setattr(revisions, "check_report", check_with_r01)
    passed = api.client.post(
        f"/api/projects/{project_id}/revisions",
        files={"file": ("report.docx", _docx(), "application/octet-stream")},
    )
    assert passed.status_code == 201
    checklist = api.client.get(f"/api/projects/{project_id}/checklist").json()
    assert next(item for item in checklist if item["id"] == rule_item["id"])[
        "resolved_by"
    ] == "rule"
    assert next(item for item in checklist if item["id"] == content_item["id"])[
        "status"
    ] == "open"
    assert next(item for item in checklist if item["id"] == manual_id)[
        "resolved_by"
    ] == "manual"

    status["r01"] = "fail"
    failed_again = api.client.post(
        f"/api/projects/{project_id}/revisions",
        files={"file": ("report.docx", _docx(), "application/octet-stream")},
    )
    assert failed_again.status_code == 201
    checklist = api.client.get(f"/api/projects/{project_id}/checklist").json()
    rule_after = next(item for item in checklist if item["id"] == rule_item["id"])
    assert rule_after["status"] == "open"
    assert rule_after["resolved_by"] is None


def test_profile_update_does_not_change_pinned_project_or_old_check(api) -> None:
    client = api.client
    owner_id, owner_token = api.authenticate(status="guest", set_cookie=False)
    client.cookies.set(SESSION_COOKIE_NAME, owner_token)
    project_id = _project(api)
    uploaded = client.post(
        f"/api/projects/{project_id}/revisions",
        files={"file": ("report.docx", _docx(), "application/octet-stream")},
    )
    assert uploaded.status_code == 201
    first_run = uploaded.json()["check_run"]

    admin_id, admin_token = api.authenticate(
        role="admin", email="admin@example.test", set_cookie=False
    )
    client.cookies.set(SESSION_COOKIE_NAME, admin_token)
    body = {
        "name": "Version two",
        "institution_id": str(api.ids["institution"]),
        "rules": TEST_PROFILE_RULES,
        "required_sections": ["Abstract"],
    }
    update = client.put(f"/api/report-profiles/{api.ids['profile']}", json=body)
    assert update.status_code == 200
    assert update.json()["version"] == 2
    client.cookies.set(SESSION_COOKIE_NAME, owner_token)

    old_run = client.get(
        f"/api/revisions/{uploaded.json()['revision']['id']}/checks"
    )
    assert old_run.status_code == 200
    assert old_run.json()["profile_version"] == 1
    next_revision = client.post(
        f"/api/projects/{project_id}/revisions",
        files={"file": ("report.docx", _docx(), "application/octet-stream")},
    )
    assert next_revision.status_code == 201
    assert next_revision.json()["check_run"]["profile_version"] == 1

    with api.sessions() as db:
        project = db.get(Project, UUID(project_id))
        assert project.profile_id == api.ids["profile"]
        assert project.profile_version == 1
        assert db.get(ReportProfile, api.ids["profile"]).is_active is False
        assert first_run["profile_version"] == 1
        assert db.get(User, owner_id) is not None
        assert db.get(User, admin_id) is not None


def test_retention_deletes_only_stale_project_data_and_expired_sessions(
    api, monkeypatch
) -> None:
    from app.services import retention

    old_user_id, _ = add_user(api.sessions, email="old-owner@example.test")
    recent_user_id, _ = add_user(api.sessions, email="recent-owner@example.test")
    old_time = utc_now() - timedelta(days=40)
    storage = LocalDiskStorage()
    old_file = storage.put(_docx())
    published_id, published_key = _add_published_resource(api)

    with api.sessions() as db:
        old_project = Project(
            owner_id=old_user_id,
            title="Old project",
            profile_id=api.ids["profile"],
            profile_version=1,
            created_at=old_time,
        )
        recent_project = Project(
            owner_id=recent_user_id,
            title="Recent project",
            profile_id=api.ids["profile"],
            profile_version=1,
        )
        db.add_all([old_project, recent_project])
        db.flush()
        revision = ReportRevision(
            project_id=old_project.id,
            number=1,
            storage_key=old_file,
            sha256="a" * 64,
            source="upload",
            created_at=old_time,
        )
        db.add(revision)
        db.flush()
        run = CheckRun(
            revision_id=revision.id,
            profile_version=1,
            summary_json={"pass": 0, "fail": 0, "cannot_check": 0, "total": 0},
            created_at=old_time,
        )
        db.add(run)
        db.flush()
        db.add(
            CheckResult(
                check_run_id=run.id,
                rule_id="R01",
                status="fail",
                location_ref=None,
                detail="test",
                fixable=True,
            )
        )
        db.add_all(
            [
                ChecklistItem(
                    project_id=old_project.id,
                    text="Old checklist item",
                    category="content",
                    source="student",
                    status="open",
                ),
                GuideComment(
                    project_id=old_project.id,
                    author_id=old_user_id,
                    raw_text="Old comment",
                    round_number=1,
                    created_at=old_time,
                ),
                Draft(
                    project_id=old_project.id,
                    section_key="abstract",
                    input_text="Old input",
                    output_text="Old output",
                    model="fallback",
                    created_at=old_time,
                ),
                Event(
                    user_id=old_user_id,
                    name="comment_parsed",
                    props_json={"project_id": str(old_project.id)},
                    created_at=old_time,
                ),
                UserSession(
                    user_id=old_user_id,
                    token_hash=hash_session_token("expired"),
                    expires_at=utc_now() - timedelta(days=1),
                ),
            ]
        )
        old_project_id = old_project.id
        recent_project_id = recent_project.id
        db.commit()

    monkeypatch.setattr(retention, "SessionLocal", api.sessions)
    counts = retention.purge_expired_data()
    assert counts == {"projects": 1, "sessions": 1}
    with api.sessions() as db:
        assert db.get(Project, old_project_id) is None
        assert db.get(Project, recent_project_id) is not None
        assert db.get(Resource, published_id) is not None
        assert db.scalar(select(func.count(CheckResult.id))) == 0
        assert db.scalar(select(func.count(ChecklistItem.id))) == 0
        assert db.scalar(select(func.count(GuideComment.id))) == 0
        assert db.scalar(select(func.count(Draft.id))) == 0
        assert db.scalar(select(func.count(Event.id))) == 0
        assert db.scalar(select(func.count(UserSession.id))) == 2
    assert not (storage.root / old_file).exists()
    assert storage.get(published_key).exists()


def _add_published_resource(api) -> tuple[object, str]:
    storage = LocalDiskStorage()
    content = b"%PDF-1.4\npublished fixture\n"
    key = storage.put(content)
    import hashlib

    with api.sessions() as db:
        resource = Resource(
            subject_id=api.ids["subject"],
            type="pyq",
            title="Keep published",
            description="",
            exam_session="Winter",
            exam_type="semester_end",
            academic_year=2023,
            source_label="seed",
            provenance="admin_seeded",
            status="published",
            storage_key=key,
            mime_type="application/pdf",
            size_bytes=len(content),
            sha256=hashlib.sha256(content).hexdigest(),
            published_at=utc_now(),
        )
        db.add(resource)
        db.flush()
        db.add(ResourceTag(resource_id=resource.id, tag="demo-data"))
        resource_id = resource.id
        db.commit()
    return resource_id, key


def test_seed_loader_is_idempotent_with_temporary_fixtures(api, monkeypatch, tmp_path) -> None:
    from app import seed

    root = tmp_path / "temporary-seed"
    (root / "pdfs").mkdir(parents=True)
    (root / "profiles").mkdir()
    (root / "pdfs" / "sample.pdf").write_bytes(b"%PDF-1.4\nseed file\n")
    (root / "catalogue.json").write_text(
        json.dumps(
            {
                "institution": {"id": "institution-1", "name": "Seed Institute", "code": "SI"},
                "programmes": [
                    {"id": "programme-1", "institution_id": "institution-1", "name": "CE", "code": "CE"}
                ],
                "schemes": [
                    {"id": "scheme-1", "institution_id": "institution-1", "name": "2023", "year": 2023}
                ],
                "subjects": [
                    {"id": "subject-1", "scheme_id": "scheme-1", "name": "Database Systems", "code": "DBMS"}
                ],
                "subject_offerings": [
                    {"id": "offering-1", "programme_id": "programme-1", "semester_no": 5, "subject_id": "subject-1", "kind": "core"}
                ],
                "units": [
                    {"id": "unit-1", "subject_id": "subject-1", "number": 1, "title": "Relational"}
                ],
                "topics": [
                    {"id": "topic-1", "subject_id": "subject-1", "unit_id": "unit-1", "title": "Normalization", "source_version": "1"}
                ],
            }
        ),
        encoding="utf-8",
    )
    (root / "resources.json").write_text(
        json.dumps(
            [
                {
                    "id": "resource-1",
                    "subject_id": "subject-1",
                    "type": "pyq",
                    "title": "Seed paper",
                    "description": "A generated sample.",
                    "exam_session": "Winter",
                    "exam_type": "semester_end",
                    "academic_year": 2023,
                    "source_label": "Demo",
                    "tags": ["database"],
                    "file": "pdfs/sample.pdf",
                    "provenance": "admin_seeded",
                    "demo": True,
                }
            ]
        ),
        encoding="utf-8",
    )
    (root / "profiles" / "final-year-project.v1.json").write_text(
        json.dumps(
            {
                "id": "profile-1",
                "name": "Seed profile",
                "version": 1,
                "required_sections": ["Abstract"],
                "page": {"size": "A4"},
            }
        ),
        encoding="utf-8",
    )
    (root / "pyq_questions.json").write_text(
        json.dumps(
            [
                {
                    "resource_id": "resource-1",
                    "page_ref": "Page 1",
                    "question_text": "Explain normalization.",
                    "marks": 5,
                    "topic_id": "topic-1",
                    "review_status": "reviewed",
                }
            ]
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(seed, "SEED_ROOT", root)
    monkeypatch.setattr(seed, "SessionLocal", api.sessions)
    seed.seed_database()
    seed.seed_database()
    with api.sessions() as db:
        assert db.scalar(select(func.count(Institution.id))) == 2
        assert db.scalar(select(func.count(Resource.id))) == 1
        assert db.scalar(select(func.count(ResourceTag.resource_id))) == 2
        assert db.scalar(select(func.count(ReportProfile.id))) == 2
        assert db.scalar(select(func.count(PyqQuestion.id))) == 1
        assert db.scalar(select(func.count(User.id))) == 3
        assert db.scalar(select(func.count(UserRole.user_id))) == 3
        resource = db.scalar(select(Resource).where(Resource.title == "Seed paper"))
        assert resource.status == "published"
        assert resource.provenance == "admin_seeded"
        tags = set(
            db.scalars(
                select(ResourceTag.tag).where(ResourceTag.resource_id == resource.id)
            )
        )
        assert tags == {"database", "demo-data"}


def test_repository_seed_is_served_by_the_resources_api(api, monkeypatch) -> None:
    """The committed seed data must satisfy the API response schemas, notes included."""
    from app import seed

    monkeypatch.setattr(seed, "SessionLocal", api.sessions)
    seed.seed_database()

    everything = api.client.get("/api/resources", params={"limit": 50})
    assert everything.status_code == 200
    assert everything.json()["total"] == 30
    notes = api.client.get("/api/resources", params={"type": "notes"})
    assert notes.status_code == 200
    assert notes.json()["total"] == 6
    note_id = notes.json()["items"][0]["id"]
    assert api.client.get(f"/api/resources/{note_id}").status_code == 200
