from io import BytesIO
from pathlib import PurePath
from zipfile import BadZipFile, LargeZipFile, ZipFile

from fastapi import UploadFile

from app.errors import AppError

DOCX_MAX_BYTES = 10 * 1024 * 1024
PDF_MAX_BYTES = 15 * 1024 * 1024
_MAX_DOCX_UNCOMPRESSED = 100 * 1024 * 1024
_MAX_ZIP_ENTRIES = 10_000


async def read_docx_upload(upload: UploadFile) -> bytes:
    filename = upload.filename or ""
    suffix = PurePath(filename.replace("\\", "/")).suffix.casefold()
    if suffix == ".docm":
        raise AppError(
            400, "macro_enabled", "Macro-enabled documents are not supported."
        )
    if suffix == ".doc":
        raise AppError(415, "legacy_doc", "Legacy .doc files are not supported.")
    if suffix != ".docx":
        raise AppError(415, "not_docx", "Upload a .docx file.")
    content = await upload.read(DOCX_MAX_BYTES + 1)
    if len(content) > DOCX_MAX_BYTES:
        raise AppError(413, "too_large", "The DOCX exceeds the 10 MB limit.")
    _validate_docx_zip(content)
    return content


def _validate_docx_zip(content: bytes) -> None:
    if not content.startswith(b"PK\x03\x04"):
        raise AppError(400, "not_docx", "The upload is not a DOCX ZIP file.")
    try:
        with ZipFile(BytesIO(content)) as archive:
            entries = archive.infolist()
            names = {entry.filename.casefold() for entry in entries}
            if len(entries) > _MAX_ZIP_ENTRIES:
                raise AppError(
                    400, "zip_bomb", "The DOCX contains too many ZIP entries."
                )
            if "[content_types].xml" not in names or "word/document.xml" not in names:
                raise AppError(400, "corrupted", "The DOCX package is incomplete.")
            total_size = 0
            for entry in entries:
                if entry.flag_bits & 0x1:
                    raise AppError(
                        400,
                        "password_protected",
                        "Password-protected DOCX files are not supported.",
                    )
                if (
                    entry.filename.startswith(("/", "\\"))
                    or ".." in PurePath(entry.filename.replace("\\", "/")).parts
                ):
                    raise AppError(
                        400, "corrupted", "The DOCX contains an unsafe ZIP path."
                    )
                if entry.filename.casefold().endswith("vbaproject.bin"):
                    raise AppError(
                        400,
                        "macro_enabled",
                        "Macro-enabled documents are not supported.",
                    )
                total_size += entry.file_size
                if entry.file_size > _MAX_DOCX_UNCOMPRESSED or (
                    entry.compress_size == 0 and entry.file_size > 0
                ):
                    raise AppError(
                        400, "zip_bomb", "The DOCX has an unsafe compression ratio."
                    )
                if entry.compress_size and entry.file_size / entry.compress_size > 1000:
                    raise AppError(
                        400, "zip_bomb", "The DOCX has an unsafe compression ratio."
                    )
            if total_size > _MAX_DOCX_UNCOMPRESSED:
                raise AppError(
                    400, "zip_bomb", "The DOCX expands beyond the safety limit."
                )
            if archive.testzip() is not None:
                raise AppError(
                    400, "corrupted", "A DOCX ZIP entry failed its CRC check."
                )
    except (BadZipFile, LargeZipFile, EOFError, OSError, RuntimeError) as error:
        raise AppError(
            400, "corrupted", "The DOCX ZIP package is corrupted."
        ) from error


async def read_pdf_upload(upload: UploadFile) -> bytes:
    filename = (upload.filename or "").replace("\\", "/")
    suffix = PurePath(filename).suffix.casefold()
    if suffix != ".pdf":
        raise AppError(415, "wrong_type", "Upload a PDF file.")
    content = await upload.read(PDF_MAX_BYTES + 1)
    if len(content) > PDF_MAX_BYTES:
        raise AppError(413, "too_large", "The PDF exceeds the 15 MB limit.")
    if not content.startswith(b"%PDF-"):
        raise AppError(400, "invalid_pdf", "The uploaded file is not a valid PDF.")
    return content


def safe_original_filename(filename: str | None, fallback: str) -> str:
    value = PurePath((filename or "").replace("\\", "/")).name
    value = "".join(char for char in value if char >= " " and char not in "\r\n")
    return value[:180] or fallback
