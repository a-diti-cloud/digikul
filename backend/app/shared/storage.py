"""Local-disk storage abstraction. Swap this class for S3 etc. later."""
import uuid
from pathlib import Path

from fastapi import UploadFile

from app.core.config import settings
from app.core.errors import AppError

_MAGIC = {
    "pdf": [b"%PDF"],
    "png": [b"\x89PNG"],
    "jpg": [b"\xff\xd8\xff"],
    "jpeg": [b"\xff\xd8\xff"],
    "docx": [b"PK"],
    "pptx": [b"PK"],
    "zip": [b"PK"],
    "doc": [b"\xd0\xcf\x11\xe0"],
    "ppt": [b"\xd0\xcf\x11\xe0"],
}
_TEXT_EXT = {"txt", "md", "py", "java", "c", "cpp", "csv"}


def _root() -> Path:
    root = Path(settings.UPLOAD_DIR)
    root.mkdir(parents=True, exist_ok=True)
    return root


def save_upload(file: UploadFile, subdir: str) -> tuple[str, str]:
    """Validate and store an upload. Returns (relative_path, original_filename)."""
    original = Path(file.filename or "").name
    ext = original.rsplit(".", 1)[-1].lower() if "." in original else ""
    if ext not in settings.allowed_extensions:
        raise AppError(f"File type '.{ext}' is not allowed.", "file_type_not_allowed")
    limit = settings.MAX_UPLOAD_MB * 1024 * 1024
    data = bytearray()
    while chunk := file.file.read(1024 * 1024):
        data.extend(chunk)
        if len(data) > limit:
            raise AppError(f"File exceeds the {settings.MAX_UPLOAD_MB} MB limit.", "file_too_large")
    if not data:
        raise AppError("The uploaded file is empty.", "file_empty")
    if ext in _MAGIC and not any(data.startswith(m) for m in _MAGIC[ext]):
        raise AppError("File content does not match its extension.", "file_content_mismatch")
    if ext in _TEXT_EXT and b"\x00" in data[:4096]:
        raise AppError("File content does not look like text.", "file_content_mismatch")
    rel = f"{subdir}/{uuid.uuid4().hex}.{ext}"
    target = _root() / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(bytes(data))
    return rel, original


def absolute_path(rel: str) -> Path:
    root = _root().resolve()
    path = (root / rel).resolve()
    if root not in path.parents:  # path traversal guard
        raise AppError("Invalid file path.", "invalid_path")
    return path


def read_text(rel: str, limit: int = 20000) -> str:
    try:
        return absolute_path(rel).read_text(encoding="utf-8", errors="ignore")[:limit]
    except OSError:
        return ""
