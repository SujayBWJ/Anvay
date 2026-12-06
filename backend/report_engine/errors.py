"""Error types and constants for the ANVAY report engine."""

from __future__ import annotations

VALID_ERROR_CODES = frozenset(
    {
        "not_docx",
        "legacy_doc",
        "password_protected",
        "corrupted",
        "empty",
        "too_large",
        "macro_enabled",
        "zip_bomb",
    }
)


class DocxError(Exception):
    """Raised when an input DOCX file fails validation or cannot be opened."""

    def __init__(self, code: str, message: str) -> None:
        if code not in VALID_ERROR_CODES:
            raise ValueError(f"Unknown DocxError code: {code!r}")
        self.code = code
        self.message = message
        super().__init__(message)

    def __repr__(self) -> str:
        return f"DocxError(code={self.code!r}, message={self.message!r})"
