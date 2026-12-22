from __future__ import annotations

import mimetypes
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from app.core.config import settings
from app.core.exceptions import ValidationError

ALLOWED_UPLOAD_TYPES: dict[str, set[str]] = {
    "image/jpeg": {".jpg", ".jpeg"},
    "image/png": {".png"},
    "image/webp": {".webp"},
    "application/pdf": {".pdf"},
    "text/csv": {".csv"},
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {".xlsx"},
}

SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass
class StoredFile:
    path: str  # relative to upload dir
    original_name: str
    mime_type: str
    size: int


def _upload_root() -> Path:
    root = Path(settings.upload_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def save_upload(stream: BinaryIO, filename: str, content_type: str | None, *, company_id, category: str) -> StoredFile:
    safe_category = SAFE_NAME.sub("_", category)
    original = Path(filename or "file").name
    suffix = Path(original).suffix.lower()
    guessed = content_type or mimetypes.guess_type(original)[0] or "application/octet-stream"
    allowed = ALLOWED_UPLOAD_TYPES.get(guessed)
    if allowed is None or suffix not in allowed:
        raise ValidationError(
            "Unsupported file type. Allowed: JPEG, PNG, WebP, PDF, CSV, XLSX.",
            details={"content_type": guessed, "filename": original},
        )

    relative = Path(str(company_id)) / safe_category / f"{uuid.uuid4().hex}{suffix}"
    destination = _upload_root() / relative
    destination.parent.mkdir(parents=True, exist_ok=True)

    max_bytes = settings.max_upload_mb * 1024 * 1024
    size = 0
    with destination.open("wb") as out:
        while chunk := stream.read(1024 * 256):
            size += len(chunk)
            if size > max_bytes:
                out.close()
                destination.unlink(missing_ok=True)
                raise ValidationError(f"File exceeds the {settings.max_upload_mb}MB limit.")
            out.write(chunk)
    if size == 0:
        destination.unlink(missing_ok=True)
        raise ValidationError("Uploaded file is empty.")
    return StoredFile(path=str(relative), original_name=original, mime_type=guessed, size=size)


def save_bytes(data: bytes, *, filename: str, company_id, category: str, forced_mime: str | None = None) -> StoredFile:
    import io

    return save_upload(io.BytesIO(data), filename, forced_mime, company_id=company_id, category=category)


def resolve_upload_path(relative_path: str) -> Path:
    root = _upload_root()
    candidate = (root / relative_path).resolve()
    if not candidate.is_relative_to(root):
        raise ValidationError("Invalid file path.")
    if not candidate.is_file():
        raise FileNotFoundError(relative_path)
    return candidate
