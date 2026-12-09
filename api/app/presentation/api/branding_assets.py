# api/app/presentation/api/branding_assets.py

"""SVG safety check and the stored location of earlier branding uploads."""

import re
import xml.etree.ElementTree as ET
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, status

from app.config.settings import settings

# Served names are exactly {kind}-{16 hex}.{png|svg}; the public route accepts nothing else.
ASSET_FILENAME = re.compile(r"^(logo|favicon)-[0-9a-f]{16}\.(png|svg)$")

_SVG_BLOCKED_TAGS = {"script", "foreignobject", "iframe", "embed", "object", "audio", "video"}


def branding_dir(org_id: UUID) -> Path:
    if not settings.WORKSPACE_ROOT:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Storage not configured",
        )
    return Path(settings.WORKSPACE_ROOT) / "orgs" / str(org_id) / "uploads" / "branding"


def _bad(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)


def _local(name: str) -> str:
    return name.rsplit("}", 1)[-1].lower()


def check_svg(content: bytes) -> bytes:
    """400 unless the bytes are a plain SVG with no script, event handler or external link."""
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        raise _bad("SVG must be UTF-8 text")
    upper = text.upper()
    if "<!DOCTYPE" in upper or "<!ENTITY" in upper:
        raise _bad("SVG must not declare a DOCTYPE or entities")
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        raise _bad("SVG is not valid XML")
    if _local(root.tag) != "svg":
        raise _bad("File is not an SVG")
    for element in root.iter():
        if _local(element.tag) in _SVG_BLOCKED_TAGS:
            raise _bad("SVG must not contain scripts or embedded content")
        for name, value in element.attrib.items():
            attr = _local(name)
            lowered = value.strip().lower()
            if attr.startswith("on") or "javascript:" in lowered:
                raise _bad("SVG must not contain scripts")
            if attr == "href" and not (lowered.startswith("#") or lowered.startswith("data:image/")):
                raise _bad("SVG must not link to other files")
    return content
