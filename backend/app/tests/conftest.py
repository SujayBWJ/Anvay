import sys
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import get_settings
from app.db import Base, get_db
from app.main import app
from app.models import (
    Institution,
    Programme,
    ReportProfile,
    Resource,
    ResourceTag,
    Scheme,
    Subject,
    SubjectOffering,
    Topic,
    Unit,
    User,
    UserRole,
    utc_now,
)
from app.security.passwords import hash_password
from app.security.sessions import SESSION_COOKIE_NAME, create_session
from app.storage import LocalDiskStorage

PDF_BYTES = b"%PDF-1.4\n% test document\n"
TEST_PASSWORD = "valid-test-password"
TEST_PROFILE_RULES = {
    "page": {
        "size": "A4",
        "margins_cm": {"top": 2.5, "bottom": 2.5, "left": 3.5, "right": 2.5},
    },
    "body": {
        "font": "Times New Roman",
        "size_pt": 12,
        "line_spacing": 1.5,
        "space_after_pt": 6,
    },
    "headings": {
        "numbering": "decimal",
        "levels": {
            "1": {"size_pt": 16, "bold": True, "case": "upper"},
            "2": {"size_pt": 14, "bold": True, "case": "title"},
            "3": {"size_pt": 12, "bold": True, "case": "title"},
        },
    },
    "page_numbers": {"required": True, "position": "footer_center"},
    "toc": {"required": True, "as_field": True},
    "captions": {
        "figure": "Figure {chapter}.{n}: {text}",
        "table": "Table {chapter}.{n}: {text}",
    },
}


def add_user(
    sessions: sessionmaker[Session],
    *,
    role: str | None = None,
    email: str | None = None,
    status: str = "active",
) -> tuple[UUID, str]:
    with sessions() as db:
        user = User(
            display_name="Test User",
            email=email,
            password_hash=hash_password(TEST_PASSWORD) if email else None,
            status=status,
        )
        db.add(user)
        db.flush()
        if role:
            db.add(UserRole(user_id=user.id, role=role))
        token = create_session(db, user.id)
        user_id = user.id
        db.commit()
    return user_id, token


def add_resource(
    sessions: sessionmaker[Session],
    subject_id: UUID,
    *,
    status: str = "published",
    title: str = "Database questions",
    year: int = 2023,
    exam_session: str = "Winter",
    uploader_id: UUID | None = None,
    tags: tuple[str, ...] = ("database",),
    content: bytes = PDF_BYTES,
) -> tuple[UUID, str]:
    storage_key = LocalDiskStorage().put(content)
    with sessions() as db:
        resource = Resource(
            subject_id=subject_id,
            type="pyq",
            title=title,
            description="Test resource",
            exam_session=exam_session,
            exam_type="semester_end",
            academic_year=year,
            source_label="Test source",
            provenance="admin_seeded",
            status=status,
            storage_key=storage_key,
            mime_type="application/pdf",
            size_bytes=len(content),
            sha256=__import__("hashlib").sha256(content).hexdigest(),
            uploader_id=uploader_id,
            published_at=utc_now() if status == "published" else None,
        )
        db.add(resource)
        db.flush()
        db.add_all(
            ResourceTag(resource_id=resource.id, tag=tag) for tag in tags
        )
        resource_id = resource.id
        db.commit()
    return resource_id, storage_key


@pytest.fixture
def api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret")
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("COLLEGE_EMAIL_DOMAIN", "")
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setenv("LLM_MODEL", "")
    monkeypatch.setenv("LLM_DAILY_LIMIT", "20")
    monkeypatch.setenv("DEMO_PASSWORD", "test-demo-password")
    monkeypatch.setenv("ENABLE_F4", "false")
    monkeypatch.setenv("ENABLE_F5", "false")
    monkeypatch.setenv("ENABLE_F7", "false")
    monkeypatch.setenv("RETENTION_DAYS", "30")
    get_settings.cache_clear()

    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection: object, _: object) -> None:
        cursor = connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
        finally:
            cursor.close()

    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        with sessions() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    with sessions() as db:
        institution = Institution(name="Test Institute", code="TI")
        db.add(institution)
        db.flush()
        programme = Programme(
            institution_id=institution.id,
            name="Computer Engineering",
            code="CE",
        )
        scheme = Scheme(
            institution_id=institution.id,
            name="Test Scheme",
            year=2023,
        )
        db.add_all([programme, scheme])
        db.flush()
        subject = Subject(scheme_id=scheme.id, code="DBMS", name="Database Systems")
        db.add(subject)
        db.flush()
        unit = Unit(subject_id=subject.id, number=1, title="Relational Databases")
        db.add(unit)
        db.flush()
        topic = Topic(
            subject_id=subject.id,
            unit_id=unit.id,
            title="Normalization",
            source_version="test",
        )
        profile = ReportProfile(
            name="Test Profile",
            institution_id=institution.id,
            version=1,
            rules_json=TEST_PROFILE_RULES,
            sections_json=["Abstract", "Introduction"],
            is_active=True,
        )
        db.add_all([topic, profile])
        db.flush()
        offering = SubjectOffering(
            programme_id=programme.id,
            semester_no=5,
            subject_id=subject.id,
            kind="core",
        )
        db.add(offering)
        db.commit()
        ids = {
            "institution": institution.id,
            "programme": programme.id,
            "scheme": scheme.id,
            "subject": subject.id,
            "unit": unit.id,
            "topic": topic.id,
            "profile": profile.id,
        }

    def authenticate(
        *,
        role: str | None = None,
        email: str | None = None,
        status: str = "active",
        set_cookie: bool = True,
    ) -> tuple[UUID, str]:
        user_id, token = add_user(
            sessions,
            role=role,
            email=email,
            status=status,
        )
        if set_cookie:
            client.cookies.set(SESSION_COOKIE_NAME, token)
        return user_id, token

    try:
        yield SimpleNamespace(
            client=client,
            sessions=sessions,
            ids=ids,
            authenticate=authenticate,
        )
    finally:
        client.close()
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()
        get_settings.cache_clear()
