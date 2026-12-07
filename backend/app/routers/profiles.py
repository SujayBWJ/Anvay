from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError
from app.models import ReportProfile, User
from app.schemas import Profile, ProfileWrite
from app.security.dependencies import current_user, require_role
from app.services.engine_adapter import validate_profile
from app.services.reporting import profile_to_schema

router = APIRouter()
_admin_user = require_role("admin")


def _validate_profile_body(body: ProfileWrite, profile_id: str, version: int) -> None:
    document = {
        **body.rules,
        "id": profile_id,
        "name": body.name,
        "version": version,
        "required_sections": body.required_sections,
    }
    problems = validate_profile(document)
    if problems:
        raise AppError(
            400,
            "invalid_profile",
            "The report profile is invalid.",
            {"problems": problems},
        )


@router.get("/report-profiles", response_model=list[Profile])
def list_profiles(
    _: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
) -> list[Profile]:
    profiles = db.scalars(
        select(ReportProfile)
        .where(ReportProfile.is_active.is_(True))
        .order_by(ReportProfile.name, ReportProfile.version.desc())
        .limit(limit)
        .offset(offset)
    )
    return [profile_to_schema(profile) for profile in profiles]


@router.get("/report-profiles/{profile_id}", response_model=Profile)
def get_profile(
    profile_id: UUID,
    _: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Profile:
    profile = db.scalar(
        select(ReportProfile).where(
            ReportProfile.id == profile_id,
            ReportProfile.is_active.is_(True),
        )
    )
    if profile is None:
        raise AppError(404, "not_found", "The report profile was not found.")
    return profile_to_schema(profile)


@router.post(
    "/report-profiles",
    response_model=Profile,
    status_code=status.HTTP_201_CREATED,
)
def create_profile(
    body: ProfileWrite,
    user: Annotated[User, Depends(_admin_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Profile:
    profile_id = uuid4()
    _validate_profile_body(body, str(profile_id), 1)
    profile = ReportProfile(
        id=profile_id,
        name=body.name,
        institution_id=body.institution_id,
        version=1,
        rules_json=body.rules,
        sections_json=body.required_sections,
        is_active=True,
        created_by=user.id,
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile_to_schema(profile)


@router.put("/report-profiles/{profile_id}", response_model=Profile)
def update_profile(
    profile_id: UUID,
    body: ProfileWrite,
    user: Annotated[User, Depends(_admin_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Profile:
    old_profile = db.scalar(
        select(ReportProfile).where(
            ReportProfile.id == profile_id,
            ReportProfile.is_active.is_(True),
        )
    )
    if old_profile is None:
        raise AppError(404, "not_found", "The report profile was not found.")
    version = old_profile.version + 1
    new_profile_id = uuid4()
    _validate_profile_body(body, str(new_profile_id), version)
    old_profile.is_active = False
    new_profile = ReportProfile(
        id=new_profile_id,
        name=body.name,
        institution_id=body.institution_id,
        version=version,
        rules_json=body.rules,
        sections_json=body.required_sections,
        is_active=True,
        created_by=user.id,
    )
    db.add(new_profile)
    db.commit()
    db.refresh(new_profile)
    return profile_to_schema(new_profile)
