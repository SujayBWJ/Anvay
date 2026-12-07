from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models import PyqQuestion, Resource, Subject, Topic
from app.schemas import Insights, InsightSource


def build_subject_insights(db: Session, subject_id: UUID) -> Insights:
    subject = db.get(Subject, subject_id)
    if subject is None:
        raise AppError(404, "not_found", "The subject was not found.")

    rows = db.execute(
        select(PyqQuestion, Resource, Topic)
        .join(Resource, Resource.id == PyqQuestion.resource_id)
        .outerjoin(Topic, Topic.id == PyqQuestion.topic_id)
        .where(
            Resource.subject_id == subject_id,
            Resource.status == "published",
            PyqQuestion.review_status == "reviewed",
        )
        .order_by(Resource.academic_year, PyqQuestion.id)
    ).all()
    matrix: dict[tuple[UUID, str, int], dict[str, object]] = {}
    papers: set[UUID] = set()
    years: set[int] = set()
    for question, resource, topic in rows:
        papers.add(resource.id)
        years.add(resource.academic_year)
        if topic is None:
            continue
        key = (topic.id, topic.title, resource.academic_year)
        cell = matrix.setdefault(
            key,
            {
                "count": 0,
                "marks": 0,
                "has_marks": False,
                "sources": [],
            },
        )
        cell["count"] = int(cell["count"]) + 1
        if question.marks is not None:
            cell["marks"] = int(cell["marks"]) + question.marks
            cell["has_marks"] = True
        sources = cell["sources"]
        if isinstance(sources, list):
            sources.append(
                InsightSource(
                    resource_id=resource.id,
                    resource_title=resource.title,
                    page_ref=question.page_ref,
                    question_id=question.id,
                )
            )

    return Insights(
        subject_id=subject.id,
        subject_name=subject.name,
        papers_analysed=len(papers),
        years=sorted(years),
        matrix=[
            {
                "topic_id": topic_id,
                "topic": topic,
                "year": year,
                "count": int(cell["count"]),
                "marks": int(cell["marks"]) if cell["has_marks"] else None,
                "sources": cell["sources"],
            }
            for (topic_id, topic, year), cell in sorted(
                matrix.items(), key=lambda item: (item[0][1].casefold(), item[0][2])
            )
        ],
        note=f"Based on {len(papers)} papers; not a prediction of future exams.",
    )
