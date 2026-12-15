from __future__ import annotations

import re
import uuid
from pathlib import Path

from app.core.config import Settings


_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


class StorageError(ValueError):
    """Raised when a storage operation is unsafe or invalid."""


def ensure_storage_dirs(settings: Settings) -> None:
    for path in (settings.uploads_dir, settings.gradcam_dir, settings.reports_dir):
        Path(path).mkdir(parents=True, exist_ok=True)
    Path(settings.history_db_path).parent.mkdir(parents=True, exist_ok=True)


def safe_filename(original: str | None, *, default_ext: str = ".bin") -> str:
    """Return a filesystem-safe filename preserving a sanitized extension."""
    name = (original or "").strip()
    ext = Path(name).suffix.lower()
    if not ext or len(ext) > 10 or not re.fullmatch(r"\.[a-z0-9]+", ext):
        ext = default_ext
    stem = Path(name).stem if name else "upload"
    stem = _SAFE_NAME_RE.sub("-", stem).strip("-._")[:60] or "upload"
    return f"{uuid.uuid4().hex}_{stem}{ext}"


def save_bytes(*, directory: Path, filename: str, data: bytes) -> Path:
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / filename
    # Never overwrite an existing file (uuid makes collisions extremely unlikely).
    if path.exists():
        path = directory / f"{uuid.uuid4().hex}_{filename}"
    path.write_bytes(data)
    return path


def relative_to_storage(path: Path, settings: Settings) -> str:
    path = Path(path).resolve()
    root = Path(settings.storage_dir).resolve()
    try:
        return path.relative_to(root).as_posix()
    except ValueError as exc:
        raise StorageError("Path is outside the configured storage directory.") from exc


def resolve_storage_path(relative_path: str, settings: Settings) -> Path:
    """Resolve a stored relative path safely within the storage directory."""
    if not relative_path or not isinstance(relative_path, str):
        raise StorageError("Missing stored file path.")
    # Disallow absolute paths and obvious traversal.
    if Path(relative_path).is_absolute() or ".." in Path(relative_path).parts:
        raise StorageError("Invalid stored file path.")
    root = Path(settings.storage_dir).resolve()
    candidate = (root / relative_path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise StorageError("Stored file path escapes storage directory.") from exc
    return candidate
