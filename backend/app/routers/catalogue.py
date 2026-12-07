from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Programme as ProgrammeModel
from app.models import Subject as SubjectModel
from app.models import SubjectOffering
from app.models import Unit as UnitModel
from app.schemas import Programme, Subject, Unit

router = APIRouter()


@router.get("/programmes", response_model=list[Programme])
def list_programmes(
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
) -> list[Programme]:
    programmes = db.scalars(
        select(ProgrammeModel)
        .order_by(ProgrammeModel.name, ProgrammeModel.code)
        .limit(limit)
        .offset(offset)
    )
    return [
        Programme(id=item.id, name=item.name, code=item.code)
        for item in programmes
    ]


@router.get(
    "/programmes/{programme_id}/semesters/{semester_no}/subjects",
    response_model=list[Subject],
)
def list_subjects(
    programme_id: UUID,
    semester_no: int,
    db: Annotated[Session, Depends(get_db)],
) -> list[Subject]:
    rows = db.execute(
        select(
            SubjectModel.id,
            SubjectModel.code,
            SubjectModel.name,
            SubjectOffering.kind,
            SubjectOffering.semester_no,
        )
        .join(SubjectOffering, SubjectOffering.subject_id == SubjectModel.id)
        .where(
            SubjectOffering.programme_id == programme_id,
            SubjectOffering.semester_no == semester_no,
        )
        .order_by(SubjectModel.code)
    )
    return [Subject(**row._mapping) for row in rows]


@router.get("/subjects/{subject_id}/units", response_model=list[Unit])
def list_units(
    subject_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
) -> list[Unit]:
    units = db.scalars(
        select(UnitModel)
        .where(UnitModel.subject_id == subject_id)
        .order_by(UnitModel.number)
        .limit(limit)
        .offset(offset)
    )
    return [
        Unit(
            id=item.id,
            subject_id=item.subject_id,
            number=item.number,
            title=item.title,
        )
        for item in units
    ]
