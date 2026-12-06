# api/app/presentation/api/abuse_guard.py

"""Bot check and rate limits for public forms: sign-up, password reset, resend and contact."""

import math
import time
from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.email_service import EmailService
from app.infrastructure.email.factory import email_service_for_session
from app.infrastructure.repositories.rate_limit_repository import PostgresRateLimiter
from app.infrastructure.security.turnstile import verify_turnstile
from app.presentation.api.dependencies import get_db_session_service
from app.presentation.websockets.rate_limit import extract_client_ip

WINDOW = 15 * 60

# (requests per window per IP, per window per address) for each form
LIMITS = {
    "register": (5, 3),
    "forgot_password": (10, 5),
    "resend_verification": (10, 5),
    "contact": (5, 3),
}

# Forms a person fills in on a page that shows the Turnstile widget
TURNSTILE_FORMS = frozenset({"register", "forgot_password", "contact"})

BOT_CHECK_FAILED = "The security check did not pass. Reload the page and try again."


def too_many(now: Optional[float] = None) -> HTTPException:
    """429 naming the minutes until the current window closes."""
    seconds = WINDOW - int(time.time() if now is None else now) % WINDOW
    minutes = max(1, math.ceil(seconds / 60))
    unit = "minute" if minutes == 1 else "minutes"
    return HTTPException(
        status.HTTP_429_TOO_MANY_REQUESTS,
        f"Too many attempts. Try again in {minutes} {unit}.",
        headers={"Retry-After": str(seconds)},
    )


class AbuseGuard:
    def __init__(self, session: AsyncSession, email_service: EmailService):
        self.limiter = PostgresRateLimiter(session)
        self.email_service = email_service

    async def check(
        self, request: Request, form: str, address: Optional[str] = None, turnstile_token: Optional[str] = None
    ) -> None:
        """Raise 429 past the form's limits, or 400 when Turnstile is on and its token does not pass."""
        ip = extract_client_ip(request)
        per_ip, per_address = LIMITS[form]
        if await self.limiter.hit(f"{form}:ip:{ip}", WINDOW) > per_ip:
            raise too_many()
        if address and await self.limiter.hit(f"{form}:address:{address.strip().lower()}", WINDOW) > per_address:
            raise too_many()
        if form in TURNSTILE_FORMS:
            await self._turnstile(turnstile_token, ip)

    async def _turnstile(self, token: Optional[str], ip: str) -> None:
        settings = await self.email_service.get_settings()
        if not settings.turnstile_enabled:
            return
        secret = self.email_service.turnstile_secret(settings) or ""
        if not await verify_turnstile(secret, token, ip):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, BOT_CHECK_FAILED)


async def get_abuse_guard(session: AsyncSession = Depends(get_db_session_service)) -> AbuseGuard:
    """Public forms have no user, so service posture."""
    return AbuseGuard(session, email_service_for_session(session))
