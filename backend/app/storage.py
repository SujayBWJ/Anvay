import os
from pathlib import Path
from uuid import uuid4

from app.config import PROJECT_ROOT, get_settings
from app.errors import AppError


class LocalDiskStorage:
    def __init__(self) -> None:
        root = Path(get_settings().STORAGE_DIR)
        if not root.is_absolute():
            root = PROJECT_ROOT / root
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def put(self, content: bytes) -> str:
        key = str(uuid4())
        destination = self._path(key, strict=False)
        temporary = destination.with_name(f".{key}.tmp")
        try:
            with temporary.open("xb") as file:
                file.write(content)
            os.replace(temporary, destination)
        except OSError:
            temporary.unlink(missing_ok=True)
            raise
        return key

    def get(self, key: str) -> Path:
        return self._path(key, strict=True)

    def delete(self, key: str) -> None:
        self._path(key, strict=False).unlink(missing_ok=True)

    def _path(self, key: str, *, strict: bool) -> Path:
        try:
            path = (self.root / key).resolve(strict=strict)
        except (OSError, RuntimeError, ValueError) as error:
            raise AppError(
                404, "file_missing", "The stored file could not be found."
            ) from error
        if not path.is_relative_to(self.root):
            raise AppError(404, "file_missing", "The stored file could not be found.")
        if strict and not path.is_file():
            raise AppError(404, "file_missing", "The stored file could not be found.")
        return path
