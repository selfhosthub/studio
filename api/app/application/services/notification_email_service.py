# api/app/application/services/notification_email_service.py

"""Bell notifications by email: at once or in a weekly digest, by each user's choice. Silent while mail is off."""

import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Callable, Dict, List, Mapping, Optional, Tuple

from app.application.services.email_service import EmailService
from app.application.services.email_templates import render_email
from app.domain.email.preferences import (
    EmailKind,
    EmailMode,
    EmailPreferences,
    EmailPreferencesRepository,
    NotificationMailSource,
    PendingNotification,
)
from app.domain.organization.models import User
from app.domain.organization.repository import UserRepository

logger = logging.getLogger(__name__)

# Notifications older than this when first seen are never mailed at once
LOOKBACK = timedelta(hours=24)
DIGEST_EVERY = timedelta(days=7)
# A digest is not sent again within this, so one hour's ticks send it once
DIGEST_GAP = timedelta(days=6)
DIGEST_MAX_ITEMS = 50


class NotificationEmailService:
    def __init__(
        self,
        email_service: EmailService,
        preferences: EmailPreferencesRepository,
        source: NotificationMailSource,
        users: UserRepository,
        frontend_url: str,
        api_url: str,
        sign_unsubscribe: Callable[[uuid.UUID], str],
        read_unsubscribe: Callable[[str], Optional[uuid.UUID]],
    ):
        self.email_service = email_service
        self.preferences = preferences
        self.source = source
        self.users = users
        self.frontend_url = frontend_url.rstrip("/")
        self.api_url = api_url.rstrip("/")
        self.sign_unsubscribe = sign_unsubscribe
        self.read_unsubscribe = read_unsubscribe

    # -- preferences --

    async def get_preferences(self, user_id: uuid.UUID) -> EmailPreferences:
        return await self.preferences.get(user_id) or EmailPreferences(user_id=user_id)

    async def update_preferences(
        self, user_id: uuid.UUID, modes: Mapping[EmailKind, EmailMode], unsubscribed: Optional[bool]
    ) -> EmailPreferences:
        prefs = await self.get_preferences(user_id)
        prefs.modes = {**prefs.modes, **modes}
        if unsubscribed is not None:
            prefs.unsubscribed = unsubscribed
        return await self.preferences.save(prefs)

    async def unsubscribe(self, token: str) -> bool:
        """Stop all notification email for the user a link names; False for a bad link."""
        user_id = self.read_unsubscribe(token)
        if user_id is None or await self.users.get_by_id(user_id) is None:
            return False
        prefs = await self.get_preferences(user_id)
        prefs.unsubscribed = True
        await self.preferences.save(prefs)
        return True

    # -- delivery --

    def _footer(self, user_id: uuid.UUID) -> Tuple[str, List[Tuple[str, str]], str]:
        token = self.sign_unsubscribe(user_id)
        links = [
            ("Choose which emails you get", f"{self.frontend_url}/settings/notifications"),
            ("Unsubscribe from all notification email", f"{self.frontend_url}/unsubscribe?token={token}"),
        ]
        one_click = f"{self.api_url}/api/v1/email/unsubscribe?token={token}"
        return "You get this email because of your notification settings.", links, one_click

    def _open_url(self, metadata: Mapping[str, object]) -> str:
        instance_id = metadata.get("instance_id")
        if instance_id:
            return f"{self.frontend_url}/instances/{instance_id}"
        return f"{self.frontend_url}/notifications"

    async def _queue(self, user: User, kind: str, subject: str, paragraphs: List[str], action: Tuple[str, str]) -> None:
        footer, links, one_click = self._footer(user.id)
        rendered = render_email(subject, paragraphs, action=action, footer=footer, footer_links=links)
        await self.email_service.queue(
            str(user.email.email), rendered.subject, rendered.text, rendered.html,
            kind=kind, user_id=user.id, unsubscribe_url=one_click,
        )

    async def deliver_immediate(self, now: Optional[datetime] = None) -> int:
        """Mail each new notification whose recipient chose Immediately; every one seen is marked handled."""
        now = now or datetime.now(UTC)
        pending = await self.source.list_pending(now - LOOKBACK)
        if not pending:
            return 0
        sent = 0
        if await self.email_service.is_configured():
            prefs_cache: Dict[uuid.UUID, EmailPreferences] = {}
            users_cache: Dict[uuid.UUID, Optional[User]] = {}
            for item in pending:
                if item.recipient_id not in prefs_cache:
                    prefs_cache[item.recipient_id] = await self.get_preferences(item.recipient_id)
                    users_cache[item.recipient_id] = await self.users.get_by_id(item.recipient_id)
                user = users_cache[item.recipient_id]
                if user is None or not user.is_active:
                    continue
                if prefs_cache[item.recipient_id].mode(item.kind) is not EmailMode.IMMEDIATE:
                    continue
                await self._queue(
                    user, f"notify_{item.kind.value}", item.title or "Notification",
                    [item.message], ("Open in Studio", self._open_url(item.metadata)),
                )
                sent += 1
        await self.source.mark_handled([item.id for item in pending], now)
        return sent

    async def send_digests(self, now: Optional[datetime] = None) -> int:
        """At the operator's weekly hour, mail each user who chose Weekly a summary of the week."""
        now = now or datetime.now(UTC)
        settings = await self.email_service.get_settings()
        if not settings.configured:
            return 0
        if now.weekday() != settings.digest_weekday or now.hour != settings.digest_hour:
            return 0
        sent = 0
        for prefs in await self.preferences.list_with_weekly():
            if prefs.digest_sent_at and now - prefs.digest_sent_at < DIGEST_GAP:
                continue
            since = max(prefs.digest_sent_at or now - DIGEST_EVERY, now - DIGEST_EVERY)
            items = await self.source.list_for_digest(prefs.user_id, since, prefs.weekly_kinds(), DIGEST_MAX_ITEMS)
            prefs.digest_sent_at = now
            await self.preferences.save(prefs)
            user = await self.users.get_by_id(prefs.user_id)
            if not items or user is None or not user.is_active:
                continue
            await self._queue(user, "digest", "Your weekly summary", self._digest_lines(items), ("Open Studio", f"{self.frontend_url}/notifications"))
            sent += 1
        return sent

    @staticmethod
    def _digest_lines(items: List[PendingNotification]) -> List[str]:
        count = len(items)
        lines = [f"{count} notification{'s' if count != 1 else ''} from the past week:"]
        for item in items:
            when = item.created_at.strftime("%b %d") if item.created_at else ""
            title = item.title or "Notification"
            lines.append(f"{when}. {title}: {item.message}" if when else f"{title}: {item.message}")
        return lines
