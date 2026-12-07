from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError
from app.models import (
    Project,
    ProjectShare,
    ReportProfile,
    User,
    UserRole,
)
from app.schemas import Project as ProjectSchema
from app.schemas import ProjectCreate, ProjectShareRequest
from app.security.dependencies import current_user
from app.services.project_lifecycle import delete_project_data
from app.services.reporting import get_project_access, project_to_schema
from app.storage import LocalDiskStorage

router = APIRouter()


@router.post(
    "/projects",
    response_model=ProjectSchema,
    status_code=status.HTTP_201_CREATED,
)
def create_project(
    body: ProjectCreate,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ProjectSchema:
    profile = db.scalar(
        select(ReportProfile).where(
            ReportProfile.id == body.profile_id,
            ReportProfile.is_active.is_(True),
        )
    )
    if profile is None:
        raise AppError(404, "not_found", "The report profile was not found.")
    project = Project(
        owner_id=user.id,
        title=body.title,
        profile_id=profile.id,
        profile_version=profile.version,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project_to_schema(db, project)


@router.get("/projects", response_model=list[ProjectSchema])
def list_projects(
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
) -> list[ProjectSchema]:
    is_guide = db.scalar(
        select(UserRole.user_id).where(
            UserRole.user_id == user.id,
            UserRole.role == "guide",
        )
    )
    conditions = [Project.owner_id == user.id]
    if is_guide is not None:
        conditions.append(
            Project.id.in_(
                select(ProjectShare.project_id).where(ProjectShare.guide_id == user.id)
            )
        )
    projects = db.scalars(
        select(Project)
        .where(or_(*conditions))
        .order_by(Project.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return [project_to_schema(db, project) for project in projects]


@router.get("/projects/{project_id}", response_model=ProjectSchema)
def get_project(
    project_id: UUID,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ProjectSchema:
    project = get_project_access(db, project_id, user)
    return project_to_schema(db, project)


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: UUID,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    project = get_project_access(db, project_id, user, write=True)
    storage = LocalDiskStorage()
    delete_project_data(db, project, storage)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/projects/{project_id}/share", response_model=ProjectSchema)
def share_project(
    project_id: UUID,
    body: ProjectShareRequest,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ProjectSchema:
    project = get_project_access(db, project_id, user, write=True)
    guide = db.scalar(
        select(User)
        .join(UserRole, UserRole.user_id == User.id)
        .where(
            func.lower(User.email) == body.guide_email,
            User.status == "active",
            UserRole.role == "guide",
        )
    )
    if guide is None:
        raise AppError(404, "not_found", "No guide found with that email.")
    share = db.get(ProjectShare, (project.id, guide.id))
    if share is None:
        db.add(ProjectShare(project_id=project.id, guide_id=guide.id))
    project.guide_id = guide.id
    db.commit()
    db.refresh(project)
    return project_to_schema(db, project)
