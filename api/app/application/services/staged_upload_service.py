# api/app/application/services/staged_upload_service.py

"""Rules for an upload sent in parts: who may write to it and when it is whole."""

from contextlib import contextmanager
from typing import AsyncIterator, BinaryIO, Iterator, Optional
from uuid import UUID

from app.config.settings import settings
from app.domain.common.exceptions import (
    BusinessRuleViolation,
    EntityNotFoundError,
    ValidationError,
)
from app.infrastructure.storage.staged_upload_store import (
    StagedUpload,
    StagedUploadGone,
    StagedUploadStore,
)

BYTES_PER_MB = 1024 * 1024


class StagedUploadService:
    """Opens, fills and completes uploads sent in parts."""

    def __init__(self, store: StagedUploadStore) -> None:
        self._store = store

    def bytes_in_progress(self, organization_id: UUID) -> int:
        """Declared bytes of the organization's uploads in progress."""
        return self._store.bytes_in_progress(organization_id)

    def start(
        self,
        organization_id: UUID,
        owner: str,
        filename: str,
        size: int,
        mime_type: Optional[str] = None,
    ) -> StagedUpload:
        """Open an upload split by the configured part size."""
        return self._store.create(
            organization_id=organization_id,
            owner=owner,
            filename=filename,
            size=size,
            part_size=settings.UPLOAD_PART_SIZE_MB * BYTES_PER_MB,
            mime_type=mime_type,
        )

    def get(self, upload_id: str, organization_id: UUID, owner: str) -> StagedUpload:
        """The owner's upload in progress; anyone else's is not found."""
        try:
            upload = self._store.get(UUID(upload_id))
        except ValueError:
            upload = None
        if (
            upload is None
            or upload.organization_id != organization_id
            or upload.owner != owner
        ):
            raise EntityNotFoundError("Upload", upload_id)
        return upload

    async def write_part(
        self, upload: StagedUpload, index: int, chunks: AsyncIterator[bytes]
    ) -> None:
        """Store one part, which must be exactly its expected length."""
        if not 0 <= index < upload.part_count:
            raise ValidationError(
                f"Part {index} is out of range: this upload has {upload.part_count} parts"
            )
        expected = upload.part_length(index)
        received = 0
        with self._store.part_writer(upload, index) as sink:
            async for chunk in chunks:
                received += len(chunk)
                if received > expected:
                    break
                sink.write(chunk)
            if received != expected:
                raise ValidationError(
                    f"Part {index} must be {expected} bytes, received {received}"
                )

    @contextmanager
    def completed(self, upload: StagedUpload) -> Iterator[BinaryIO]:
        """The whole file as one stream; the upload is removed once the block ends cleanly."""
        try:
            missing = self._store.missing_parts(upload)
            if missing:
                raise BusinessRuleViolation(
                    "Upload is missing parts " + ", ".join(str(index) for index in missing)
                )
            with self._store.claim(upload) as stream:
                yield stream
        except StagedUploadGone:
            raise EntityNotFoundError("Upload", upload.id)

    def abort(self, upload: StagedUpload) -> None:
        """Discard an upload in progress."""
        self._store.delete(upload.id)

    def sweep(self) -> int:
        """Remove uploads idle past the configured hours; returns how many."""
        return self._store.sweep(settings.UPLOAD_SESSION_TTL_HOURS * 3600)
