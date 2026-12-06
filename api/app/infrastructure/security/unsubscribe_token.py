# api/app/infrastructure/security/unsubscribe_token.py

"""Signed, non-expiring tokens for one-click email unsubscribe links."""

import base64
import hashlib
import hmac
import uuid
from typing import Optional

from app.config.settings import settings

_PURPOSE = b"email-unsubscribe:"


def _mac(user_id: uuid.UUID) -> str:
    digest = hmac.new(settings.JWT_SECRET_KEY.encode(), _PURPOSE + str(user_id).encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest[:18]).decode()


def sign_unsubscribe(user_id: uuid.UUID) -> str:
    return f"{user_id.hex}.{_mac(user_id)}"


def read_unsubscribe(token: str) -> Optional[uuid.UUID]:
    """The user a token names, or None when it is malformed or not ours."""
    try:
        raw_id, mac = token.split(".", 1)
        user_id = uuid.UUID(hex=raw_id)
    except (ValueError, AttributeError):
        return None
    return user_id if hmac.compare_digest(mac, _mac(user_id)) else None
