# workers/studio_workers/utils/media_download.py

"""Download a web link to a local file: every hop checked, size-capped, no credentials sent."""

import contextlib
import logging
import os
import re
import tempfile
from typing import Optional
from urllib.parse import urlsplit

import httpx

from studio_workers.settings import settings
from studio_workers.utils.security import validate_url_scheme

logger = logging.getLogger(__name__)

_STUDIO_FILE_PATH = re.compile(
    r"/api/v1/files/([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})/download$",
    re.IGNORECASE,
)
_STUDIO_FILE_LINK = re.compile(r"^(.*)/api/v1/files/([a-f0-9-]+)/download(.*)$", re.IGNORECASE)
_LOOPBACK_URL = re.compile(r"^(https?://)(?:localhost|127\.0\.0\.1)(:\d+)?(/.*)?$")


def studio_file_id(url: str) -> Optional[str]:
    """The file id in a Studio file download link; None for any other link."""
    match = _STUDIO_FILE_PATH.search(urlsplit(url).path)
    return match.group(1) if match else None


def translate_url_for_docker(url: str) -> str:
    """Rewrite a loopback URL to host.docker.internal, where a worker container finds the host."""
    match = _LOOPBACK_URL.match(url)
    if not match:
        return url
    return f"{match.group(1)}host.docker.internal{match.group(2) or ''}{match.group(3) or ''}"


def translate_to_internal_endpoint(url: str) -> tuple:
    """Rewrite a Studio file download link to the worker route on this worker's API; returns (url, needs_worker_auth)."""
    match = _STUDIO_FILE_LINK.match(url)
    if not match:
        return url, False
    api_base = settings.API_BASE_URL.rstrip("/")
    return f"{api_base}/api/v1/internal/files/{match.group(2)}/download{match.group(3)}", True


def _origin(url: httpx.URL) -> tuple:
    return (url.scheme, url.host, url.port)


def download_web_file(url: str, path: str) -> None:
    """Stream a web link to path; a redirect to another host is checked like the link itself."""
    validate_url_scheme(url)
    request_url = httpx.URL(translate_url_for_docker(url))
    first_origin = _origin(request_url)

    def check_hop(request: httpx.Request) -> None:
        if _origin(request.url) != first_origin:
            validate_url_scheme(str(request.url))

    max_bytes = settings.MAX_DOWNLOAD_SIZE_MB * 1024 * 1024
    downloaded = 0
    with httpx.Client(
        follow_redirects=True,
        timeout=settings.HTTP_DOWNLOAD_TIMEOUT_S,
        event_hooks={"request": [check_hop]},
    ) as client:
        with client.stream("GET", request_url) as response:
            response.raise_for_status()
            with open(path, "wb") as f:
                for chunk in response.iter_bytes(chunk_size=settings.HTTP_CHUNK_SIZE):
                    downloaded += len(chunk)
                    if downloaded > max_bytes:
                        raise ValueError(
                            f"Download exceeds size limit ({settings.MAX_DOWNLOAD_SIZE_MB}MB)"
                        )
                    f.write(chunk)

    logger.debug(f"Downloaded {downloaded} bytes to {path}")


def download_to_temp(url: str, default_ext: str) -> str:
    """Download a web link to a temp file named for the link's extension; the caller removes it."""
    suffix = os.path.splitext(urlsplit(url).path)[1] or default_ext
    fd, path = tempfile.mkstemp(suffix=suffix)
    os.close(fd)
    try:
        download_web_file(url, path)
    except Exception:
        with contextlib.suppress(FileNotFoundError):
            os.remove(path)
        raise
    return path
