"""Hostile-input DOCX validation before any parsing or fixing."""

from __future__ import annotations

import zipfile
import zlib
from pathlib import Path

from defusedxml import DefusedXmlException
from defusedxml import ElementTree as DefusedET

from .errors import DocxError

MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_ZIP_ENTRIES = 2000
MAX_UNCOMPRESSED_BYTES = 200 * 1024 * 1024  # 200 MB
ZIP_BOMB_ENTRY_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB
ZIP_BOMB_RATIO = 100.0

OLE2_SIGNATURE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
ZIP_SIGNATURE = b"PK\x03\x04"

_ENCRYPTED_MARKERS = (
    b"EncryptedPackage",
    b"E\x00n\x00c\x00r\x00y\x00p\x00t\x00e\x00d\x00P\x00a\x00c\x00k\x00a\x00g\x00e",
    b"EncryptionInfo",
    b"E\x00n\x00c\x00r\x00y\x00p\x00t\x00i\x00o\x00n\x00I\x00n\x00f\x00o",
)


def _looks_encrypted_ole2(data: bytes) -> bool:
    return any(marker in data for marker in _ENCRYPTED_MARKERS)


def validate_docx(path: str | Path) -> None:
    """Validate that `path` is a safe, readable, non-macro DOCX file.

    Raises DocxError with one of the fixed validation codes on failure.
    """
    file_path = Path(path)

    # 1. File missing or zero bytes
    if not file_path.exists() or not file_path.is_file():
        raise DocxError("empty", "File is missing or empty. Upload a valid .docx report.")

    size = file_path.stat().st_size
    if size == 0:
        raise DocxError("empty", "File is empty (0 bytes). Upload a non-empty .docx report.")

    # Read header bytes for signature checks
    try:
        with file_path.open("rb") as fh:
            header = fh.read(8)
            sample = header + fh.read(65536)
    except OSError as exc:
        raise DocxError("corrupted", f"Could not read file: {exc}") from exc

    # 2. Legacy .doc extension or OLE2 signature (distinguishing encrypted OOXML)
    if header.startswith(OLE2_SIGNATURE):
        if _looks_encrypted_ole2(sample):
            raise DocxError(
                "password_protected",
                "This file is password-protected. Remove the password in Word and upload again.",
            )
        raise DocxError(
            "legacy_doc",
            "Legacy .doc format is not supported. Save the file as .docx and upload again.",
        )

    if file_path.suffix.lower() == ".doc":
        raise DocxError(
            "legacy_doc",
            "Legacy .doc format is not supported. Save the file as .docx and upload again.",
        )

    # 3. Size > 10 MB
    if size > MAX_FILE_SIZE_BYTES:
        raise DocxError(
            "too_large",
            f"File size ({size / (1024 * 1024):.1f} MB) exceeds the 10 MB limit.",
        )

    # 4. ZIP signature and archive readability
    if not header.startswith(ZIP_SIGNATURE):
        raise DocxError(
            "not_docx",
            "This file is not a valid .docx archive. Upload a Microsoft Word .docx file.",
        )

    try:
        zf = zipfile.ZipFile(file_path, "r")
    except zipfile.BadZipFile as exc:
        raise DocxError(
            "corrupted",
            "The .docx archive is corrupted and could not be opened.",
        ) from exc

    with zf:
        infos = zf.infolist()
        names = [info.filename for info in infos]
        lower_names = {name.lower() for name in names}

        # 5. Encrypted package inside ZIP
        if (
            "encryptioninfo" in lower_names
            or "encryptedpackage" in lower_names
            or any(info.flag_bits & 0x1 for info in infos)
        ):
            raise DocxError(
                "password_protected",
                "This file is password-protected. Remove the password in Word and upload again.",
            )

        # 8 (pre-check before reading any XML to avoid zip-bomb expansion)
        if len(infos) > MAX_ZIP_ENTRIES:
            raise DocxError(
                "zip_bomb",
                f"Archive contains too many entries ({len(infos)} > {MAX_ZIP_ENTRIES}).",
            )

        total_uncompressed = 0
        for info in infos:
            total_uncompressed += info.file_size
            if total_uncompressed > MAX_UNCOMPRESSED_BYTES:
                raise DocxError(
                    "zip_bomb",
                    "Archive uncompressed size exceeds the 200 MB safety limit.",
                )
            if info.file_size > ZIP_BOMB_ENTRY_SIZE_BYTES:
                ratio = (
                    float("inf")
                    if info.compress_size == 0
                    else info.file_size / info.compress_size
                )
                if ratio > ZIP_BOMB_RATIO:
                    raise DocxError(
                        "zip_bomb",
                        "Archive entry has an unsafe compression ratio.",
                    )

        # 6. Required OOXML parts
        if "[Content_Types].xml" not in names or "word/document.xml" not in names:
            raise DocxError(
                "not_docx",
                "Archive is missing required Word document parts ([Content_Types].xml or word/document.xml).",
            )

        # 7. Macro-enabled check
        if any(name.lower().endswith("vbaproject.bin") for name in names):
            raise DocxError(
                "macro_enabled",
                "Macro-enabled documents (.docm / VBA macros) are not allowed. Save as a standard .docx.",
            )

        try:
            content_types_bytes = zf.read("[Content_Types].xml")
        except (zipfile.BadZipFile, zlib.error, KeyError, RuntimeError) as exc:
            raise DocxError(
                "corrupted",
                "Could not read [Content_Types].xml from the .docx archive.",
            ) from exc

        if b"macroEnabled" in content_types_bytes or b"macroenabled" in content_types_bytes.lower():
            raise DocxError(
                "macro_enabled",
                "Macro-enabled documents (.docm) are not allowed. Save as a standard .docx.",
            )

        # 9. XML parsing with defusedxml (blocks DTD, entities, external refs)
        xml_parts_to_check = ["[Content_Types].xml", "word/document.xml"]
        for optional_part in ("word/styles.xml", "word/numbering.xml", "word/settings.xml"):
            if optional_part in names:
                xml_parts_to_check.append(optional_part)

        for part_name in xml_parts_to_check:
            try:
                raw_xml = zf.read(part_name)
                DefusedET.fromstring(raw_xml)
            except (
                DefusedXmlException,
                DefusedET.ParseError,
                zipfile.BadZipFile,
                zlib.error,
                RuntimeError,
            ) as exc:
                raise DocxError(
                    "corrupted",
                    f"Document XML ({part_name}) is corrupted or contains disallowed XML constructs.",
                ) from exc
