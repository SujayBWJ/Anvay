import hashlib
import json
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import PROJECT_ROOT, get_settings
from app.db import SessionLocal
from app.models import (
    Institution,
    Programme,
    PyqQuestion,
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
from app.storage import LocalDiskStorage

SEED_ROOT = PROJECT_ROOT / "seed"


def _stable_id(kind: str, raw_id: object) -> UUID:
    try:
        return UUID(str(raw_id))
    except (ValueError, TypeError, AttributeError):
        return uuid5(NAMESPACE_URL, f"anvay:{kind}:{raw_id}")


def _read_json(path: Path) -> object | None:
    if not path.is_file():
        print(f"Seed file missing; skipping: {path}")
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        print(f"Invalid seed JSON; skipping {path}: {error}")
        return None


def _upsert(
    db: Session,
    model: type,
    row_id: UUID,
    fields: dict[str, object],
) -> object:
    row = db.get(model, row_id)
    if row is None:
        row = model(id=row_id, **fields)
        db.add(row)
    else:
        for field, value in fields.items():
            setattr(row, field, value)
    return row


def _catalogue(db: Session) -> dict[str, dict[str, UUID]]:
    data = _read_json(SEED_ROOT / "catalogue.json")
    if not isinstance(data, dict):
        return {}
    id_maps: dict[str, dict[str, UUID]] = {
        "institutions": {},
        "programmes": {},
        "schemes": {},
        "subjects": {},
        "units": {},
        "topics": {},
    }

    raw_institution = data.get("institution")
    if isinstance(raw_institution, dict):
        raw_id = raw_institution.get("id", raw_institution.get("code", "institution"))
        row_id = _stable_id("institutions", raw_id)
        id_maps["institutions"][str(raw_id)] = row_id
        _upsert(
            db,
            Institution,
            row_id,
            {"name": str(raw_institution["name"]), "code": str(raw_institution["code"])},
        )
        db.flush()

    model_config = (
        ("programmes", Programme, ("institution_id",)),
        ("schemes", Scheme, ("institution_id",)),
        ("subjects", Subject, ("scheme_id",)),
        ("units", Unit, ("subject_id",)),
        ("topics", Topic, ("subject_id", "unit_id")),
    )
    for collection, model, references in model_config:
        records = data.get(collection, [])
        if not isinstance(records, list):
            continue
        for record in records:
            if not isinstance(record, dict):
                continue
            raw_id = record.get("id", record.get("code", record.get("name", uuid4())))
            row_id = _stable_id(collection, raw_id)
            id_maps[collection][str(raw_id)] = row_id
            fields = {
                key: value
                for key, value in record.items()
                if key != "id" and key not in references
            }
            for reference in references:
                raw_reference = record.get(reference)
                if raw_reference is None and reference == "unit_id":
                    fields[reference] = None
                elif raw_reference is not None:
                    parent_collection = {
                        "institution_id": "institutions",
                        "scheme_id": "schemes",
                        "subject_id": "subjects",
                        "unit_id": "units",
                    }[reference]
                    fields[reference] = id_maps[parent_collection].get(
                        str(raw_reference), _stable_id(parent_collection, raw_reference)
                    )
            _upsert(db, model, row_id, fields)
        db.flush()

    offerings = data.get("subject_offerings", [])
    if isinstance(offerings, list):
        for offering in offerings:
            if not isinstance(offering, dict):
                continue
            row_id = _stable_id(
                "subject_offerings",
                offering.get(
                    "id",
                    f"{offering.get('programme_id')}:{offering.get('semester_no')}:{offering.get('subject_id')}",
                ),
            )
            fields = {
                "programme_id": id_maps["programmes"].get(
                    str(offering.get("programme_id")),
                    _stable_id("programmes", offering.get("programme_id")),
                ),
                "semester_no": int(offering["semester_no"]),
                "subject_id": id_maps["subjects"].get(
                    str(offering.get("subject_id")),
                    _stable_id("subjects", offering.get("subject_id")),
                ),
                "kind": str(offering["kind"]),
            }
            _upsert(db, SubjectOffering, row_id, fields)
        db.flush()
    return id_maps


def _resources(db: Session, id_maps: dict[str, dict[str, UUID]]) -> None:
    data = _read_json(SEED_ROOT / "resources.json")
    if not isinstance(data, list):
        return
    storage = LocalDiskStorage()
    root = SEED_ROOT.resolve()
    for record in data:
        if not isinstance(record, dict):
            continue
        resource_id = _stable_id("resources", record.get("id", uuid4()))
        id_maps.setdefault("resources", {})[str(record.get("id"))] = resource_id
        if db.get(Resource, resource_id) is not None:
            continue
        relative_file = Path(str(record.get("file", "")))
        try:
            source = (root / relative_file).resolve(strict=True)
        except (OSError, RuntimeError, ValueError):
            print(f"Seed resource file missing; skipping resource {record.get('id')}.")
            continue
        if not source.is_relative_to(root) or not source.is_file():
            print(f"Seed resource path is outside seed directory; skipping {record.get('id')}.")
            continue
        content = source.read_bytes()
        if not content.startswith(b"%PDF-"):
            print(f"Seed resource is not a PDF; skipping resource {record.get('id')}.")
            continue
        key = storage.put(content)
        subject_raw_id = record.get("subject_id")
        resource = Resource(
            id=resource_id,
            subject_id=id_maps["subjects"].get(
                str(subject_raw_id), _stable_id("subjects", subject_raw_id)
            ),
            type=record["type"],
            title=record["title"],
            description=record.get("description", ""),
            exam_session=record["exam_session"],
            exam_type=record["exam_type"],
            academic_year=int(record["academic_year"]),
            source_label=record["source_label"],
            provenance="admin_seeded",
            status="published",
            storage_key=key,
            mime_type="application/pdf",
            size_bytes=len(content),
            sha256=hashlib.sha256(content).hexdigest(),
            published_at=utc_now(),
        )
        db.add(resource)
        tags = list(record.get("tags", []))
        if record.get("demo") is True:
            tags.append("demo-data")
        db.add_all(
            ResourceTag(resource_id=resource_id, tag=str(tag))
            for tag in dict.fromkeys(tags)
        )


def _profile(db: Session, id_maps: dict[str, dict[str, UUID]]) -> None:
    path = SEED_ROOT / "profiles" / "final-year-project.v1.json"
    data = _read_json(path)
    if not isinstance(data, dict):
        return
    institution_id = next(iter(id_maps.get("institutions", {}).values()), None)
    if institution_id is None:
        print("No seeded institution; skipping the report profile.")
        return
    raw_id = data.get("id", "final-year-project")
    profile_id = _stable_id("report_profiles", raw_id)
    if db.get(ReportProfile, profile_id) is not None:
        return
    fields = {
        key: value
        for key, value in data.items()
        if key not in {"id", "name", "version", "required_sections"}
    }
    db.add(
        ReportProfile(
            id=profile_id,
            name=str(data.get("name", "Final-year project report")),
            institution_id=institution_id,
            version=int(data.get("version", 1)),
            rules_json=fields,
            sections_json=list(data.get("required_sections", [])),
            is_active=True,
        )
    )


def _pyq_questions(db: Session, id_maps: dict[str, dict[str, UUID]]) -> None:
    data = _read_json(SEED_ROOT / "pyq_questions.json")
    if not isinstance(data, list):
        return
    for question in data:
        if not isinstance(question, dict):
            continue
        resource_id = id_maps.get("resources", {}).get(
            str(question.get("resource_id")),
            _stable_id("resources", question.get("resource_id")),
        )
        question_id = _stable_id(
            "pyq_questions",
            f"{resource_id}:{question.get('page_ref')}:{question.get('question_text')}",
        )
        if db.get(PyqQuestion, question_id) is not None:
            continue
        raw_topic = question.get("topic_id")
        db.add(
            PyqQuestion(
                id=question_id,
                resource_id=resource_id,
                page_ref=str(question["page_ref"]),
                question_text=str(question["question_text"]),
                marks=question.get("marks"),
                topic_id=(
                    id_maps.get("topics", {}).get(str(raw_topic), _stable_id("topics", raw_topic))
                    if raw_topic is not None
                    else None
                ),
                review_status=str(question["review_status"]),
            )
        )


def _demo_accounts(db: Session) -> None:
    password = get_settings().DEMO_PASSWORD
    if not password:
        print("DEMO_PASSWORD is unset; demo accounts were not created.")
        return
    for role in ("student", "guide", "admin"):
        email = f"{role}@demo.local"
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(
                display_name=f"{role.title()} (demo)",
                email=email,
                password_hash=hash_password(password),
                status="active",
            )
            db.add(user)
            db.flush()
        if db.get(UserRole, (user.id, role)) is None:
            db.add(UserRole(user_id=user.id, role=role))


def seed_database() -> None:
    if not SEED_ROOT.is_dir():
        print(f"Seed directory missing; nothing to load: {SEED_ROOT}")
        return
    with SessionLocal() as db:
        id_maps = _catalogue(db)
        db.flush()
        _resources(db, id_maps)
        _profile(db, id_maps)
        db.flush()
        _pyq_questions(db, id_maps)
        _demo_accounts(db)
        db.commit()
    print("Seed loading complete.")


def main() -> None:
    seed_database()


if __name__ == "__main__":
    main()
