import uuid
from pathlib import Path

from fastapi import UploadFile

from app.core.config import settings
from app.core.exceptions import FileTooLargeError, UnsupportedFileTypeError

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".xlsx", ".csv", ".txt", ".md", ".html", ".htm", ".pptx"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}


def safe_stem(filename: str) -> str:
    stem = Path(filename).stem
    cleaned = "".join(c for c in stem if c.isalnum() or c in ("-", "_"))
    return cleaned[:80] or "file"


def validate_extension(filename: str, allowed: set[str] | None = None) -> str:
    allowed = allowed or SUPPORTED_EXTENSIONS
    ext = Path(filename).suffix.lower()
    if ext not in allowed:
        raise UnsupportedFileTypeError(
            f"File type '{ext}' is not supported. Supported types: {', '.join(sorted(allowed))}"
        )
    return ext


def save_upload(upload: UploadFile, content: bytes, allowed_extensions: set[str] | None = None) -> tuple[str, str]:
    """Persist an uploaded file to disk. Returns (stored_filename, absolute_path)."""
    ext = validate_extension(upload.filename or "", allowed=allowed_extensions)

    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise FileTooLargeError(f"File exceeds the maximum allowed size of {settings.max_upload_size_mb} MB")

    stored_filename = f"{safe_stem(upload.filename or 'file')}_{uuid.uuid4().hex[:8]}{ext}"
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    destination = upload_dir / stored_filename
    destination.write_bytes(content)

    return stored_filename, str(destination)


def delete_file(path: str) -> None:
    file_path = Path(path)
    if file_path.exists():
        file_path.unlink()
