import os
import uuid
from typing import Tuple
from fastapi import UploadFile, HTTPException, status
from app.core.config import settings

# Allowed file extensions and corresponding MIME prefixes
ALLOWED_EXTENSIONS = {
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".txt", ".csv", ".json", ".xml",
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp",
    ".zip", ".tar", ".gz"
}

ALLOWED_MIME_PREFIXES = [
    "application/", "text/", "image/"
]


def validate_file_upload(file: UploadFile) -> None:
    """Validate file extension and MIME type."""
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File has no name"
        )

    _, ext = os.path.splitext(file.filename)
    if ext.lower() not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File extension '{ext}' is not permitted. Allowed: {sorted(list(ALLOWED_EXTENSIONS))}"
        )

    content_type = file.content_type or ""
    is_allowed_mime = any(content_type.startswith(p) for p in ALLOWED_MIME_PREFIXES)
    if not is_allowed_mime:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"MIME type '{content_type}' is not allowed"
        )


def save_upload_file(file: UploadFile) -> Tuple[str, str, int]:
    """
    Save uploaded file safely into the upload directory.
    Returns: (stored_file_path, safe_file_name, file_size)
    """
    validate_file_upload(file)

    _, ext = os.path.splitext(file.filename)
    # Sanitize and create unique file identifier to prevent collisions and path traversal
    safe_stored_name = f"{uuid.uuid4().hex}{ext.lower()}"
    target_path = os.path.abspath(os.path.join(settings.UPLOAD_DIRECTORY, safe_stored_name))

    # Path traversal check: target must be inside UPLOAD_DIRECTORY
    upload_dir_abs = os.path.abspath(settings.UPLOAD_DIRECTORY)
    if not target_path.startswith(upload_dir_abs):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Illegal file path"
        )

    total_bytes = 0
    try:
        with open(target_path, "wb") as buffer:
            while chunk := file.file.read(1024 * 64):  # 64 KB chunks
                total_bytes += len(chunk)
                if total_bytes > settings.MAX_FILE_SIZE:
                    buffer.close()
                    if os.path.exists(target_path):
                        os.remove(target_path)
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"File size exceeds maximum allowed limit of {settings.MAX_FILE_SIZE // (1024*1024)} MB"
                    )
                buffer.write(chunk)
    finally:
        file.file.close()

    return target_path, file.filename, total_bytes


def delete_physical_file(file_path: str) -> None:
    """Remove physical file from storage if it exists."""
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
    except Exception:
        pass
