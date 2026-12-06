"""Tests for validate_docx security and format validation."""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from report_engine import DocxError, validate_docx
from report_engine.tests._builders import build_compliant_docx, rewrite_zip_part


def test_valid_docx_passes(tmp_path: Path) -> None:
    p = build_compliant_docx(tmp_path / "ok.docx")
    validate_docx(p)


def test_missing_and_empty_files(tmp_path: Path) -> None:
    with pytest.raises(DocxError) as exc_missing:
        validate_docx(tmp_path / "does_not_exist.docx")
    assert exc_missing.value.code == "empty"

    empty = tmp_path / "empty.docx"
    empty.write_bytes(b"")
    with pytest.raises(DocxError) as exc_empty:
        validate_docx(empty)
    assert exc_empty.value.code == "empty"


def test_legacy_doc_signature_and_extension(tmp_path: Path) -> None:
    ole = tmp_path / "legacy.docx"
    ole.write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 100)
    with pytest.raises(DocxError) as exc1:
        validate_docx(ole)
    assert exc1.value.code == "legacy_doc"

    ext = tmp_path / "report.doc"
    ext.write_bytes(b"PK\x03\x04dummy")
    with pytest.raises(DocxError) as exc2:
        validate_docx(ext)
    assert exc2.value.code == "legacy_doc"


def test_password_protected_ole2_and_zip(tmp_path: Path) -> None:
    enc_ole = tmp_path / "encrypted.docx"
    enc_ole.write_bytes(
        b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 32 + b"EncryptedPackage" + b"\x00" * 32
    )
    with pytest.raises(DocxError) as exc1:
        validate_docx(enc_ole)
    assert exc1.value.code == "password_protected"

    enc_zip = tmp_path / "enc_zip.docx"
    with zipfile.ZipFile(enc_zip, "w") as zf:
        zf.writestr("EncryptionInfo", b"secret")
        zf.writestr("EncryptedPackage", b"secret")
    with pytest.raises(DocxError) as exc2:
        validate_docx(enc_zip)
    assert exc2.value.code == "password_protected"


def test_too_large(tmp_path: Path) -> None:
    big = tmp_path / "big.docx"
    with big.open("wb") as fh:
        fh.write(b"PK\x03\x04")
        fh.seek(10 * 1024 * 1024 + 10)
        fh.write(b"\x00")
    with pytest.raises(DocxError) as exc:
        validate_docx(big)
    assert exc.value.code == "too_large"


def test_not_docx_and_corrupted(tmp_path: Path) -> None:
    txt = tmp_path / "plain.docx"
    txt.write_text("Hello world", encoding="utf-8")
    with pytest.raises(DocxError) as exc1:
        validate_docx(txt)
    assert exc1.value.code == "not_docx"

    bad_zip = tmp_path / "corrupt.docx"
    bad_zip.write_bytes(b"PK\x03\x04" + b"\xff" * 64)
    with pytest.raises(DocxError) as exc2:
        validate_docx(bad_zip)
    assert exc2.value.code == "corrupted"

    plain_zip = tmp_path / "not_word.docx"
    with zipfile.ZipFile(plain_zip, "w") as zf:
        zf.writestr("hello.txt", "world")
    with pytest.raises(DocxError) as exc3:
        validate_docx(plain_zip)
    assert exc3.value.code == "not_docx"


def test_macro_enabled_rejected(tmp_path: Path) -> None:
    p = build_compliant_docx(tmp_path / "macro.docx")
    rewrite_zip_part(p, "word/vbaProject.bin", lambda _: b"macro-bytes")
    with pytest.raises(DocxError) as exc:
        validate_docx(p)
    assert exc.value.code == "macro_enabled"


def test_zip_bomb_entry_count_and_ratio(tmp_path: Path) -> None:
    many = tmp_path / "many_entries.docx"
    with zipfile.ZipFile(many, "w") as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("word/document.xml", "<doc/>")
        for i in range(2005):
            zf.writestr(f"junk/{i}.txt", "a")
    with pytest.raises(DocxError) as exc1:
        validate_docx(many)
    assert exc1.value.code == "zip_bomb"

    ratio_bomb = tmp_path / "ratio_bomb.docx"
    with zipfile.ZipFile(ratio_bomb, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("word/document.xml", "<doc/>")
        # 12 MB of zeros compresses to ~12 KB -> ratio ~1000 > 100
        zf.writestr("word/padding.bin", b"\x00" * (12 * 1024 * 1024))
    with pytest.raises(DocxError) as exc2:
        validate_docx(ratio_bomb)
    assert exc2.value.code == "zip_bomb"


def test_xml_entity_payload_rejected(tmp_path: Path) -> None:
    p = build_compliant_docx(tmp_path / "xxe.docx")
    xxe_payload = (
        b'<?xml version="1.0"?>'
        b'<!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'
        b'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        b"<w:body><w:p><w:r><w:t>&xxe;</w:t></w:r></w:p></w:body></w:document>"
    )
    rewrite_zip_part(p, "word/document.xml", lambda _: xxe_payload)
    with pytest.raises(DocxError) as exc:
        validate_docx(p)
    assert exc.value.code == "corrupted"
