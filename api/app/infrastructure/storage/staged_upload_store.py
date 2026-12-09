# api/app/infrastructure/storage/staged_upload_store.py

"""Parts of an upload in progress, held on the workspace volume until the upload completes."""

import io
import json
import os
import shutil
import time
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import BinaryIO, Iterator, List, Optional
from uuid import UUID, uuid4

from app.infrastructure.storage.workspace import get_workspace_path

STAGING_DIR = "staged-uploads"
_META = "meta.json"
_CLAIMED_SUFFIX = ".claimed"


class StagedUploadGone(Exception):
    """The upload was completed or removed by another request."""


@dataclass(frozen=True)
class StagedUpload:
    """An upload in progress: who started it and how its bytes split into parts."""

    id: UUID
    organization_id: UUID
    owner: str
    filename: str
    size: int
    part_size: int
    mime_type: Optional[str] = None

    @property
    def part_count(self) -> int:
        """Number of parts the declared size splits into."""
        return -(-self.size // self.part_size)

    def part_length(self, index: int) -> int:
        """Exact byte length of the part at this index."""
        if index < self.part_count - 1:
            return self.part_size
        return self.size - self.part_size * (self.part_count - 1)


class _PartsStream(io.RawIOBase):
    """Reads part files one after another as a single stream."""

    def __init__(self, paths: List[Path]) -> None:
        self._paths = iter(paths)
        self._current: Optional[BinaryIO] = None

    def readable(self) -> bool:
        return True

    def readinto(self, buffer) -> int:
        while True:
            if self._current is None:
                path = next(self._paths, None)
                if path is None:
                    return 0
                self._current = open(path, "rb")
            count = self._current.readinto(buffer)  # type: ignore[attr-defined]
            if count:
                return count
            self._current.close()
            self._current = None

    def close(self) -> None:
        if self._current is not None:
            self._current.close()
            self._current = None
        super().close()


class StagedUploadStore:
    """Filesystem home of uploads in progress, one directory per upload."""

    def __init__(self, root: Optional[Path] = None) -> None:
        self._root = root

    @property
    def root(self) -> Path:
        """Directory that holds every upload in progress."""
        return self._root or get_workspace_path() / STAGING_DIR

    def _dir(self, upload_id: UUID) -> Path:
        return self.root / str(upload_id)

    def _part(self, upload: StagedUpload, index: int) -> Path:
        return self._dir(upload.id) / f"part-{index:06d}"

    def create(
        self,
        organization_id: UUID,
        owner: str,
        filename: str,
        size: int,
        part_size: int,
        mime_type: Optional[str] = None,
    ) -> StagedUpload:
        """Open an upload and record who owns it."""
        upload = StagedUpload(
            id=uuid4(),
            organization_id=organization_id,
            owner=owner,
            filename=filename,
            size=size,
            part_size=part_size,
            mime_type=mime_type,
        )
        directory = self._dir(upload.id)
        directory.mkdir(parents=True)
        record = {**asdict(upload), "id": str(upload.id), "organization_id": str(organization_id)}
        (directory / _META).write_text(json.dumps(record))
        return upload

    def get(self, upload_id: UUID) -> Optional[StagedUpload]:
        """The upload in progress with this id, or None."""
        return self._read(self._dir(upload_id) / _META)

    @staticmethod
    def _read(meta_path: Path) -> Optional[StagedUpload]:
        try:
            record = json.loads(meta_path.read_text())
        except FileNotFoundError:
            return None
        return StagedUpload(
            **{
                **record,
                "id": UUID(record["id"]),
                "organization_id": UUID(record["organization_id"]),
            }
        )

    def bytes_in_progress(self, organization_id: UUID) -> int:
        """Declared bytes of the organization's uploads in progress."""
        if not self.root.exists():
            return 0
        uploads = (self._read(directory / _META) for directory in self.root.iterdir())
        return sum(
            upload.size
            for upload in uploads
            if upload is not None and upload.organization_id == organization_id
        )

    @contextmanager
    def part_writer(self, upload: StagedUpload, index: int) -> Iterator[BinaryIO]:
        """A file to write one part into; the part exists only when the block ends cleanly."""
        final = self._part(upload, index)
        pending = final.with_name(f"{final.name}.{uuid4().hex}.tmp")
        try:
            with open(pending, "wb") as sink:
                yield sink
            os.replace(pending, final)
        except BaseException:
            pending.unlink(missing_ok=True)
            raise

    def missing_parts(self, upload: StagedUpload) -> List[int]:
        """Indexes of the parts not received."""
        if not self._dir(upload.id).exists():
            raise StagedUploadGone(str(upload.id))
        return [
            index
            for index in range(upload.part_count)
            if not self._part(upload, index).exists()
        ]

    @contextmanager
    def claim(self, upload: StagedUpload) -> Iterator[BinaryIO]:
        """The upload's bytes as one stream; a clean exit removes the upload, an error puts it back."""
        directory = self._dir(upload.id)
        claimed = directory.with_name(directory.name + _CLAIMED_SUFFIX)
        try:
            os.rename(directory, claimed)
        except FileNotFoundError:
            raise StagedUploadGone(str(upload.id))
        parts = [claimed / f"part-{index:06d}" for index in range(upload.part_count)]
        stream = io.BufferedReader(_PartsStream(parts))
        try:
            yield stream
        except BaseException:
            stream.close()
            os.rename(claimed, directory)
            raise
        stream.close()
        shutil.rmtree(claimed, ignore_errors=True)

    def delete(self, upload_id: UUID) -> None:
        """Remove an upload in progress and its parts."""
        shutil.rmtree(self._dir(upload_id), ignore_errors=True)

    def sweep(self, max_idle_seconds: float) -> int:
        """Remove uploads that received nothing for longer than the limit; returns how many."""
        if not self.root.exists():
            return 0
        cutoff = time.time() - max_idle_seconds
        removed = 0
        for directory in self.root.iterdir():
            last_write = max(
                [directory.stat().st_mtime, *(p.stat().st_mtime for p in directory.iterdir())]
            )
            if last_write < cutoff:
                shutil.rmtree(directory, ignore_errors=True)
                removed += 1
        return removed
