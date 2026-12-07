import argparse
import re
from collections.abc import Iterator
from io import BytesIO
from uuid import UUID

import fitz
import pytesseract
from PIL import Image
from sqlalchemy import delete, select

from app.db import SessionLocal
from app.errors import AppError
from app.models import PyqQuestion, Resource, Topic
from app.storage import LocalDiskStorage

_QUESTION_START = re.compile(
    r"^\s*(?:Q(?:uestion)?\s*\d+|\d+\s*[.)]|\([a-z]\))\s*",
    re.IGNORECASE,
)


def _topic_for_question(text: str, topics: list[Topic]) -> UUID | None:
    words = {word.casefold() for word in re.findall(r"[A-Za-z0-9]+", text) if len(word) > 2}
    if not words:
        return None
    best_topic: Topic | None = None
    best_overlap = 0
    for topic in topics:
        topic_words = {
            word.casefold()
            for word in re.findall(r"[A-Za-z0-9]+", topic.title)
            if len(word) > 2
        }
        overlap = len(words & topic_words)
        if overlap > best_overlap:
            best_topic = topic
            best_overlap = overlap
    return best_topic.id if best_topic is not None else None


def _questions(text: str, page_number: int) -> Iterator[tuple[str, str]]:
    current: list[str] = []
    reference = f"Page {page_number}"
    for line in text.splitlines():
        if _QUESTION_START.match(line):
            if current:
                yield reference, "\n".join(current).strip()
            current = [line.strip()]
        elif current and line.strip():
            current.append(line.strip())
    if current:
        yield reference, "\n".join(current).strip()


def extract_resource(resource_id: UUID) -> int:
    with SessionLocal() as db:
        resource = db.get(Resource, resource_id)
        if resource is None or resource.type != "pyq":
            raise AppError(404, "not_found", "The PYQ resource was not found.")
        path = LocalDiskStorage().get(resource.storage_key)
        topics = db.scalars(
            select(Topic).where(Topic.subject_id == resource.subject_id)
        ).all()
        try:
            document = fitz.open(path)
        except (fitz.FileDataError, OSError) as error:
            raise AppError(400, "invalid_pdf", "The PYQ PDF could not be opened.") from error

        extracted: list[PyqQuestion] = []
        with document:
            for page_index, page in enumerate(document, start=1):
                page_text = page.get_text()
                if not page_text.strip():
                    try:
                        image = Image.open(BytesIO(page.get_pixmap().tobytes("png")))
                        page_text = pytesseract.image_to_string(image)
                    except pytesseract.TesseractNotFoundError as error:
                        raise RuntimeError(
                            "Tesseract is required to extract image-only PDF pages."
                        ) from error
                for page_ref, question_text in _questions(page_text, page_index):
                    extracted.append(
                        PyqQuestion(
                            resource_id=resource.id,
                            page_ref=page_ref,
                            question_text=question_text,
                            marks=None,
                            topic_id=_topic_for_question(question_text, topics),
                            review_status="extracted",
                        )
                    )

        db.execute(
            delete(PyqQuestion).where(
                PyqQuestion.resource_id == resource.id,
                PyqQuestion.review_status == "extracted",
            )
        )
        db.add_all(extracted)
        db.commit()
        return len(extracted)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--resource", required=True, type=UUID)
    args = parser.parse_args()
    count = extract_resource(args.resource)
    print(f"Extracted {count} questions; review status is 'extracted'.")


if __name__ == "__main__":
    main()
