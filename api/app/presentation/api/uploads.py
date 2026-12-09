# api/app/presentation/api/uploads.py

"""Helpers the upload routes share: the spooled file, limits and an upload sent in parts."""

import mimetypes
import os
from typing import BinaryIO, Optional, Tuple
from uuid import UUID

from fastapi import HTTPException, UploadFile, status
from pydantic import BaseModel, Field

from app.application.services.staged_upload_service import (
    BYTES_PER_MB,
    StagedUploadService,
)
from app.infrastructure.storage.staged_upload_store import (
    StagedUpload,
    StagedUploadStore,
)
from app.presentation.body_size_limit import max_body_bytes


def spooled_upload(file: UploadFile) -> Tuple[BinaryIO, int]:
    """The upload's spooled file rewound to the start, and its size in bytes."""
    stream = file.file
    stream.seek(0, os.SEEK_END)
    size = stream.tell()
    stream.seek(0)
    return stream, size


class StartUploadRequest(BaseModel):
    """What a client declares before it sends a file in parts."""

    filename: str = Field(min_length=1, max_length=255)
    size: int = Field(gt=0)
    mime_type: Optional[str] = Field(default=None, max_length=255)


class StagedUploadResponse(BaseModel):
    """How the client splits the file it is about to send."""

    upload_id: UUID
    part_size: int
    part_count: int

    @classmethod
    def from_upload(cls, upload: StagedUpload) -> "StagedUploadResponse":
        return cls(
            upload_id=upload.id,
            part_size=upload.part_size,
            part_count=upload.part_count,
        )


def get_staged_upload_service() -> StagedUploadService:
    """Uploads in parts, staged on the workspace volume."""
    return StagedUploadService(StagedUploadStore())


def user_upload_owner(user_id: str) -> str:
    """Owner label of an upload in parts a user started."""
    return f"user:{user_id}"


def refuse_oversize_upload(size: int) -> None:
    """Answer 413 for a file larger than the upload limit."""
    limit = max_body_bytes()
    if size > limit:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Upload exceeds the {limit // BYTES_PER_MB} MB limit.",
        )


def file_extension(filename: str) -> str:
    """The name's extension with its dot, or an empty string."""
    index = filename.rfind(".")
    return filename[index:] if index != -1 else ""


def resolved_mime_type(declared: Optional[str], filename: str) -> str:
    """The declared type, or one guessed from the name when none or a generic one was declared."""
    if declared and declared != "application/octet-stream":
        return declared
    return mimetypes.guess_type(filename)[0] or "application/octet-stream"
