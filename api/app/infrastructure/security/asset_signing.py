# api/app/infrastructure/security/asset_signing.py

"""HMAC-signed, time-limited, run-bound URLs for unauthenticated provider file fetches."""

import hashlib
import hmac
import time

from app.config.settings import settings

ASSET_KIND = "asset"
FILE_KIND = "file"


def _message(kind: str, org_id: str, subject: str, exp: int, run_id: str) -> bytes:
    return f"{kind}:{org_id}:{subject}:{exp}:{run_id}".encode()


def _sign(kind: str, org_id: str, subject: str, exp: int, run_id: str) -> str:
    return hmac.new(
        settings.JWT_SECRET_KEY.encode(),
        _message(kind, org_id, subject, exp, run_id),
        hashlib.sha256,
    ).hexdigest()


def _verify(
    kind: str, org_id: str, subject: str, exp: int, run_id: str, sig: str
) -> bool:
    if exp < int(time.time()):
        return False
    return hmac.compare_digest(_sign(kind, org_id, subject, exp, run_id), sig)


def _query(kind: str, org_id: str, subject: str, run_id: str) -> str:
    exp = int(time.time()) + settings.SIGNED_URL_TTL_SECONDS
    return f"exp={exp}&run={run_id}&sig={_sign(kind, org_id, subject, exp, run_id)}"


def sign_asset(org_id: str, rel_path: str, exp: int, run_id: str) -> str:
    """HMAC-SHA256 over (org_id, rel_path, exp, run_id) keyed by the JWT secret."""
    return _sign(ASSET_KIND, org_id, rel_path, exp, run_id)


def build_signed_asset_path(org_id: str, rel_path: str, run_id: str) -> str:
    """Return the signed, server-relative asset URL: /api/v1/public/assets/{org}/{rel}?exp&run&sig."""
    query = _query(ASSET_KIND, org_id, rel_path, run_id)
    return f"/api/v1/public/assets/{org_id}/{rel_path}?{query}"


def verify_asset(org_id: str, rel_path: str, exp: int, run_id: str, sig: str) -> bool:
    """True if the signature is valid and not expired."""
    return _verify(ASSET_KIND, org_id, rel_path, exp, run_id, sig)


def sign_file(org_id: str, file_id: str, exp: int, run_id: str) -> str:
    """HMAC-SHA256 over (org_id, file_id, exp, run_id) keyed by the JWT secret."""
    return _sign(FILE_KIND, org_id, file_id, exp, run_id)


def build_signed_file_path(org_id: str, file_id: str, run_id: str) -> str:
    """Return the signed, server-relative file URL: /api/v1/public/files/{org}/{file_id}?exp&run&sig."""
    query = _query(FILE_KIND, org_id, file_id, run_id)
    return f"/api/v1/public/files/{org_id}/{file_id}?{query}"


def verify_file(org_id: str, file_id: str, exp: int, run_id: str, sig: str) -> bool:
    """True if the signature is valid and not expired."""
    return _verify(FILE_KIND, org_id, file_id, exp, run_id, sig)
