import asyncio
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

import httpx
import pytest
from pydantic import BaseModel
from starlette.datastructures import UploadFile

from app.config import get_settings
from app.errors import AppError
from app.llm.adapter import LLMClient, LLMUnavailable
from app.security.rate_limit import TokenBucketLimiter, login_limiter
from app.security.upload_guard import (
    DOCX_MAX_BYTES,
    PDF_MAX_BYTES,
    read_docx_upload,
    read_pdf_upload,
)
from app.tests.conftest import PDF_BYTES


def _docx(*, macro: bool = False, traversal: bool = False, bomb: bool = False) -> bytes:
    buffer = BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", "<document/>")
        if macro:
            archive.writestr("word/vbaProject.bin", b"macro")
        if traversal:
            archive.writestr("../outside.txt", "not extracted")
        if bomb:
            archive.writestr("word/large.xml", b"0" * (3 * 1024 * 1024))
    return buffer.getvalue()


def _upload(filename: str, content: bytes, content_type: str = "application/octet-stream"):
    return UploadFile(
        filename=filename,
        file=BytesIO(content),
        headers={"content-type": content_type},
    )


def _app_error(coro, code: str) -> None:
    with pytest.raises(AppError) as caught:
        asyncio.run(coro)
    assert caught.value.code == code


def test_docx_upload_guard_validates_structure_extensions_size_and_paths() -> None:
    valid = asyncio.run(read_docx_upload(_upload("report.docx", _docx())))
    assert valid.startswith(b"PK\x03\x04")
    assert asyncio.run(
        read_docx_upload(_upload(r"..\report.docx", _docx()))
    ).startswith(b"PK")

    _app_error(read_docx_upload(_upload("report.txt", _docx())), "not_docx")
    _app_error(read_docx_upload(_upload("report.doc", b"legacy")), "legacy_doc")
    _app_error(read_docx_upload(_upload("report.docm", _docx())), "macro_enabled")
    _app_error(read_docx_upload(_upload("bad.docx", b"not a zip")), "not_docx")
    _app_error(
        read_docx_upload(_upload("corrupt.docx", b"PK\x03\x04corrupt")),
        "corrupted",
    )
    _app_error(
        read_docx_upload(_upload("macro.docx", _docx(macro=True))),
        "macro_enabled",
    )
    _app_error(
        read_docx_upload(_upload("traversal.docx", _docx(traversal=True))),
        "corrupted",
    )
    _app_error(
        read_docx_upload(_upload("bomb.docx", _docx(bomb=True))),
        "zip_bomb",
    )
    _app_error(
        read_docx_upload(_upload("large.docx", b"x" * (DOCX_MAX_BYTES + 1))),
        "too_large",
    )


def test_pdf_upload_uses_signature_and_size_not_client_mime() -> None:
    assert asyncio.run(
        read_pdf_upload(_upload("paper.pdf", PDF_BYTES, "text/plain"))
    ) == PDF_BYTES
    _app_error(read_pdf_upload(_upload("paper.txt", PDF_BYTES)), "wrong_type")
    _app_error(read_pdf_upload(_upload("paper.pdf", b"not a PDF")), "invalid_pdf")
    _app_error(
        read_pdf_upload(_upload("large.pdf", b"%PDF-" + b"x" * PDF_MAX_BYTES)),
        "too_large",
    )


class _Answer(BaseModel):
    answer: str


class _Response:
    def __init__(self, text: str) -> None:
        self.text = text

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict[str, object]:
        return {"content": [{"type": "text", "text": self.text}]}


def test_llm_adapter_missing_key_validates_json_and_uses_configured_timeout(
    monkeypatch,
) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "LLM_API_KEY", "")
    with pytest.raises(LLMUnavailable):
        LLMClient().complete_json("system", "user", _Answer)

    monkeypatch.setattr(settings, "LLM_API_KEY", "test-key")
    monkeypatch.setattr(settings, "LLM_MODEL", "test-model")
    calls = []

    def post(*args, **kwargs):
        calls.append((args, kwargs))
        return _Response('{"answer":"ok"}')

    monkeypatch.setattr("app.llm.adapter.httpx.post", post)
    assert LLMClient().complete_json("system", "user", _Answer, timeout=7) == {
        "answer": "ok"
    }
    assert calls[0][1]["timeout"] == 7
    assert calls[0][1]["json"]["model"] == "test-model"

    monkeypatch.setattr(
        "app.llm.adapter.httpx.post",
        lambda *_args, **_kwargs: _Response("not-json"),
    )
    with pytest.raises(LLMUnavailable):
        LLMClient().complete_json("system", "user", _Answer)

    def timeout(*_args, **_kwargs):
        raise httpx.TimeoutException("timeout")

    monkeypatch.setattr("app.llm.adapter.httpx.post", timeout)
    with pytest.raises(LLMUnavailable):
        LLMClient().complete_json("system", "user", _Answer)


def test_token_bucket_refills_and_login_limit_returns_retry_after(api, monkeypatch) -> None:
    limiter = TokenBucketLimiter()
    key = ("test", "ip", "identity")
    assert limiter.consume(key, 1, 60, now=0) is None
    retry = limiter.consume(key, 1, 60, now=1)
    assert retry == 59
    assert limiter.consume(key, 1, 60, now=60) is None

    from app.security import rate_limit

    monkeypatch.setattr(login_limiter, "consume", lambda *_args, **_kwargs: 9)
    response = api.client.post(
        "/api/auth/login",
        json={"email": "missing@example.test", "password": "no"},
    )
    assert response.status_code == 429
    assert response.headers["retry-after"] == "9"
    assert response.json()["error"]["code"] == "rate_limited"

    assert rate_limit.login_limiter is login_limiter
