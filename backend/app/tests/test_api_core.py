from uuid import uuid4

from sqlalchemy import select

from app.config import get_settings
from app.models import Event, Resource, UserRole, UserSession
from app.security.sessions import hash_session_token
from app.storage import LocalDiskStorage
from app.tests.conftest import add_resource


def _error(response, status_code: int, code: str | None = None) -> None:
    assert response.status_code == status_code, response.text
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message", "details"}
    if code is not None:
        assert body["error"]["code"] == code


def test_health_and_features_are_public(api, monkeypatch) -> None:
    from app.services.engine_adapter import ENGINE_KIND

    response = api.client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "db": "ok",
        "engine": ENGINE_KIND,
        "llm": "not_configured",
    }

    flags = api.client.get("/api/features")
    assert flags.status_code == 200
    assert flags.json() == {
        "f4_insights": False,
        "f5_drafting": False,
        "f7_contribute": False,
    }

    monkeypatch.setattr(get_settings(), "ENABLE_F4", True)
    assert api.client.get("/api/features").json() == {
        "f4_insights": True,
        "f5_drafting": False,
        "f7_contribute": False,
    }

    from sqlalchemy.exc import SQLAlchemyError

    from app.routers import health

    def unavailable() -> None:
        raise SQLAlchemyError("offline")

    monkeypatch.setattr(health, "initialize_database", unavailable)
    _error(api.client.get("/api/health"), 503, "database_unavailable")


def test_catalogue_routes_return_configured_rows_and_validate_ids(api) -> None:
    client = api.client
    programmes = client.get("/api/programmes")
    assert programmes.status_code == 200
    assert programmes.json() == [
        {
            "id": str(api.ids["programme"]),
            "name": "Computer Engineering",
            "code": "CE",
        }
    ]

    subjects = client.get(
        f"/api/programmes/{api.ids['programme']}/semesters/5/subjects"
    )
    assert subjects.status_code == 200
    assert subjects.json() == [
        {
            "id": str(api.ids["subject"]),
            "code": "DBMS",
            "name": "Database Systems",
            "kind": "core",
            "semester_no": 5,
        }
    ]

    units = client.get(f"/api/subjects/{api.ids['subject']}/units")
    assert units.status_code == 200
    assert units.json()[0]["title"] == "Relational Databases"

    _error(client.get("/api/programmes/not-a-uuid/semesters/5/subjects"), 422)
    _error(client.get("/api/subjects/not-a-uuid/units"), 422)
    assert client.get(f"/api/programmes/{uuid4()}/semesters/5/subjects").json() == []
    _error(client.get("/api/programmes?limit=51"), 422)


def test_guest_upgrade_login_logout_and_server_side_identity(api) -> None:
    client = api.client
    guest = client.post("/api/auth/guest")
    assert guest.status_code == 200
    guest_id = guest.json()["id"]
    assert guest.json()["status"] == "guest"
    assert guest.json()["roles"] == []
    cookie = client.cookies.get("anvay_session")
    assert cookie
    with api.sessions() as db:
        stored = db.scalar(
            select(UserSession).where(
                UserSession.token_hash == hash_session_token(cookie)
            )
        )
        assert stored is not None
        assert stored.token_hash != cookie

    project = client.post(
        "/api/projects",
        json={"title": "Keep this project", "profile_id": str(api.ids["profile"])},
    )
    assert project.status_code == 201
    registered = client.post(
        "/api/auth/register",
        json={
            "display_name": "Pranav",
            "email": "pranav@example.test",
            "password": "valid-password",
            "role": "admin",
        },
    )
    _error(registered, 422)

    registered = client.post(
        "/api/auth/register",
        json={
            "display_name": "Pranav",
            "email": "pranav@example.test",
            "password": "valid-password",
        },
    )
    assert registered.status_code == 200
    assert registered.json()["id"] == guest_id
    assert registered.json()["roles"] == ["student"]
    assert client.get("/api/me", headers={"x-role": "admin"}).json()["roles"] == [
        "student"
    ]
    assert client.get("/api/projects").json()[0]["id"] == project.json()["id"]

    assert (
        client.post(
            "/api/auth/login",
            json={"email": "pranav@example.test", "password": "valid-password"},
        ).status_code
        == 200
    )
    _error(
        client.post(
            "/api/auth/login",
            json={"email": "pranav@example.test", "password": "wrong-password"},
        ),
        401,
        "invalid_credentials",
    )
    assert client.post("/api/auth/logout").status_code == 204
    _error(client.get("/api/me"), 401, "unauthenticated")
    _error(client.post("/api/auth/logout"), 401, "unauthenticated")


def test_registration_conflicts_and_domain_restriction(api, monkeypatch) -> None:
    client = api.client
    api.authenticate(status="guest")
    assert client.post(
        "/api/auth/register",
        json={
            "display_name": "First",
            "email": "same@example.test",
            "password": "valid-password",
        },
    ).status_code == 200

    client.post("/api/auth/guest")
    _error(
        client.post(
            "/api/auth/register",
            json={
                "display_name": "Second",
                "email": "same@example.test",
                "password": "valid-password",
            },
        ),
        409,
        "email_exists",
    )

    monkeypatch.setattr(get_settings(), "COLLEGE_EMAIL_DOMAIN", "college.test")
    client.post("/api/auth/guest")
    _error(
        client.post(
            "/api/auth/register",
            json={
                "display_name": "Outside",
                "email": "outside@example.test",
                "password": "valid-password",
            },
        ),
        400,
        "invalid_email_domain",
    )


def test_resource_search_details_mine_and_file_ranges(api) -> None:
    client = api.client
    published_id, _ = add_resource(
        api.sessions,
        api.ids["subject"],
        title="Winter paper",
        year=2023,
        tags=("DBMS",),
    )
    _error(client.get("/api/resources?mine=true"), 401, "unauthenticated")
    user_id, _ = api.authenticate(role="student", email="student@example.test")
    own_id, _ = add_resource(
        api.sessions,
        api.ids["subject"],
        status="pending_review",
        title="Private upload",
        uploader_id=user_id,
    )
    other_private_id, _ = add_resource(
        api.sessions,
        api.ids["subject"],
        status="pending_review",
        title="Other private upload",
    )

    search = client.get("/api/resources?q=DBMS%202023&type=pyq&year=2023")
    assert search.status_code == 200
    assert search.json()["total"] == 1
    assert search.json()["items"][0]["id"] == str(published_id)
    assert search.json()["items"][0]["subject_name"] == "Database Systems"
    assert search.json()["items"][0]["tags"] == ["DBMS"]
    assert client.get(f"/api/resources/{published_id}").status_code == 200
    _error(client.get(f"/api/resources/{other_private_id}"), 404, "not_found")
    mine = client.get("/api/resources?mine=true")
    assert mine.status_code == 200
    assert any(item["id"] == str(own_id) for item in mine.json()["items"])
    assert all(item["id"] != str(other_private_id) for item in mine.json()["items"])

    ranged = client.get(
        f"/api/resources/{published_id}/file",
        headers={"Range": "bytes=0-4"},
    )
    assert ranged.status_code == 206
    assert ranged.content == b"%PDF-"
    assert ranged.headers["content-range"].startswith("bytes 0-4/")
    assert ranged.headers["x-content-type-options"] == "nosniff"
    assert ranged.headers["content-type"] == "application/pdf"
    assert "inline" in ranged.headers["content-disposition"]

    download = client.get(
        f"/api/resources/{published_id}/file?download=1",
        headers={"Range": "bytes=0-4"},
    )
    assert download.status_code == 206
    assert "attachment" in download.headers["content-disposition"]
    assert (
        client.get(
            f"/api/resources/{published_id}/file",
            headers={"Range": "bytes=999-"},
        ).status_code
        == 416
    )
    assert client.get(f"/api/resources/{uuid4()}/file").status_code == 404

    with api.sessions() as db:
        assert db.get(Resource, own_id).uploader_id == user_id
        assert db.get(Resource, other_private_id).uploader_id is None
        assert db.get(UserRole, (user_id, "student")) is not None
        assert db.scalar(select(Event).where(Event.name == "search")) is not None


def test_unpublished_resource_is_not_public_or_streamable(api) -> None:
    resource_id, _ = add_resource(
        api.sessions,
        api.ids["subject"],
        status="unpublished",
    )
    assert api.client.get("/api/resources").json()["total"] == 0
    _error(api.client.get(f"/api/resources/{resource_id}"), 404, "not_found")
    _error(api.client.get(f"/api/resources/{resource_id}/file"), 404, "file_missing")


def test_resource_file_handles_missing_storage_and_escapes_filename(api) -> None:
    resource_id, storage_key = add_resource(
        api.sessions,
        api.ids["subject"],
        title='Unsafe\r\nX-Injected: yes "paper"',
    )
    response = api.client.get(f"/api/resources/{resource_id}/file")
    assert response.status_code == 200
    disposition = response.headers["content-disposition"]
    assert "\r" not in disposition
    assert "\n" not in disposition
    assert 'filename="Unsafe_X-Injected__yes__paper_.pdf"' in disposition
    assert "%22" in disposition
    assert "X-Injected" not in response.headers

    LocalDiskStorage().delete(storage_key)
    _error(
        api.client.get(f"/api/resources/{resource_id}/file"),
        404,
        "file_missing",
    )


def test_event_route_rejects_unknown_content_and_long_properties(api) -> None:
    client = api.client
    success = client.post(
        "/api/events",
        json={"name": "search", "props": {"has_query": True, "result_count": 2}},
    )
    assert success.status_code == 201
    with api.sessions() as db:
        assert db.scalar(select(Event).where(Event.name == "search")) is not None

    _error(
        client.post("/api/events", json={"name": "unknown", "props": {}}),
        400,
        "invalid_event",
    )
    _error(
        client.post(
            "/api/events",
            json={"name": "search", "props": {"raw_text_excerpt": "private"}},
        ),
        400,
        "invalid_event",
    )
    _error(
        client.post(
            "/api/events",
            json={"name": "search", "props": {"query": "x" * 101}},
        ),
        400,
        "invalid_event",
    )
