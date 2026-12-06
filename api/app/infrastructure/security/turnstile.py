# api/app/infrastructure/security/turnstile.py

"""Server-side check of a Cloudflare Turnstile token."""

import logging
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

SITEVERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
TIMEOUT_SECONDS = 10


async def verify_turnstile(secret: str, token: Optional[str], remote_ip: Optional[str]) -> bool:
    """True only when Cloudflare confirms the token; a missing token or an unreachable Cloudflare fails closed."""
    if not token:
        return False
    data = {"secret": secret, "response": token}
    if remote_ip and remote_ip != "unknown":
        data["remoteip"] = remote_ip
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            response = await client.post(SITEVERIFY_URL, data=data)
        return bool(response.json().get("success"))
    except (httpx.HTTPError, ValueError) as e:
        logger.warning("Turnstile check could not reach Cloudflare: %s", type(e).__name__)
        return False
