# api/app/application/services/email_service.py

"""Outbound email: SMTP settings, the outbox, and its delivery. Every send is a no-op until mail is configured."""

import logging
from abc import abstractmethod
import uuid
from datetime import UTC, datetime
from typing import Any, List, Optional, Protocol, Tuple

from app.application.services.email_templates import render_email
from app.domain.common.exceptions import BusinessRuleViolation
from app.domain.email.models import EmailSettings, EmailStatus, OutboundEmail, SmtpSecurity
from app.domain.email.repository import EmailSettingsRepository, OutboundEmailRepository
from app.domain.email.transport import EmailDeliveryError, EmailTransport
from app.infrastructure.errors import safe_error_message

logger = logging.getLogger(__name__)

# Settings fields a super admin edits; the password is handled on its own
EDITABLE_FIELDS = (
    "enabled",
    "smtp_host",
    "smtp_port",
    "smtp_security",
    "smtp_username",
    "from_name",
    "from_address",
    "reply_to",
    "digest_weekday",
    "digest_hour",
    "turnstile_site_key",
    "contact_to_super_admins",
)


def _reason(error: Exception) -> str:
    """The transport's readable reason, or a scrubbed message for anything unexpected."""
    return str(error) if isinstance(error, EmailDeliveryError) else safe_error_message(error)


class Cipher(Protocol):
    @abstractmethod
    def encrypt(self, plaintext: str) -> str: ...

    @abstractmethod
    def decrypt(self, encrypted: str) -> str: ...


class EmailService:
    def __init__(
        self,
        settings_repository: EmailSettingsRepository,
        outbox_repository: OutboundEmailRepository,
        transport: EmailTransport,
        cipher: Cipher,
    ):
        self.settings_repository = settings_repository
        self.outbox_repository = outbox_repository
        self.transport = transport
        self.cipher = cipher

    async def get_settings(self) -> EmailSettings:
        return await self.settings_repository.get() or EmailSettings()

    async def is_configured(self) -> bool:
        return (await self.get_settings()).configured

    async def update_settings(
        self,
        actor_id: Optional[uuid.UUID],
        smtp_password: Optional[str] = None,
        turnstile_secret: Optional[str] = None,
        **changes: Any,
    ) -> EmailSettings:
        """Apply the given fields; a None secret keeps the saved one and an empty one clears it."""
        settings = await self.get_settings()
        for field in EDITABLE_FIELDS:
            if field in changes and changes[field] is not None:
                value = changes[field]
                if isinstance(value, str) and field != "smtp_security":
                    value = value.strip() or None
                setattr(settings, field, SmtpSecurity(value) if field == "smtp_security" else value)
        if smtp_password is not None:
            settings.smtp_password_encrypted = self.cipher.encrypt(smtp_password) if smtp_password else None
        if turnstile_secret is not None:
            secret = turnstile_secret.strip()
            settings.turnstile_secret_encrypted = self.cipher.encrypt(secret) if secret else None
        if settings.enabled and not (settings.smtp_host and settings.from_address):
            raise BusinessRuleViolation(
                "Email needs an SMTP host and a From address before it can be turned on",
                code="EMAIL_NOT_CONFIGURED",
            )
        settings.updated_by = actor_id
        return await self.settings_repository.save(settings)

    def turnstile_secret(self, settings: EmailSettings) -> Optional[str]:
        encrypted = settings.turnstile_secret_encrypted
        return self.cipher.decrypt(encrypted) if encrypted else None

    def _password(self, settings: EmailSettings) -> Optional[str]:
        encrypted = settings.smtp_password_encrypted
        return self.cipher.decrypt(encrypted) if encrypted else None

    async def queue(
        self,
        to_address: str,
        subject: str,
        text_body: str,
        html_body: Optional[str] = None,
        kind: str = "general",
        user_id: Optional[uuid.UUID] = None,
        unsubscribe_url: Optional[str] = None,
        reply_to: Optional[str] = None,
    ) -> Optional[OutboundEmail]:
        """Put a message in the outbox; returns None and stores nothing when mail is not configured."""
        if not await self.is_configured():
            return None
        return await self.outbox_repository.create(
            OutboundEmail(
                to_address=to_address,
                subject=subject,
                text_body=text_body,
                html_body=html_body,
                kind=kind,
                user_id=user_id,
                unsubscribe_url=unsubscribe_url,
                reply_to=reply_to,
            )
        )

    async def send_test(self, to_address: str, actor_id: Optional[uuid.UUID]) -> OutboundEmail:
        """Send at once with the saved settings, switched on or not, and record the result."""
        settings = await self.get_settings()
        if not (settings.smtp_host and settings.from_address):
            raise BusinessRuleViolation(
                "Save an SMTP host and a From address first", code="EMAIL_NOT_CONFIGURED"
            )
        rendered = render_email(
            "Test email from Studio",
            [
                "This message confirms that Studio can send email with the SMTP settings saved on the Email page.",
                f"Sent through {settings.smtp_host}:{settings.smtp_port}.",
            ],
        )
        email = OutboundEmail(
            to_address=to_address,
            subject=rendered.subject,
            text_body=rendered.text,
            html_body=rendered.html,
            kind="test",
            user_id=actor_id,
        )
        now = datetime.now(UTC)
        try:
            await self.transport.send(settings, self._password(settings), email)
        except Exception as e:
            error = _reason(e)
            email.attempts = 1
            email.status = EmailStatus.FAILED
            email.last_error = error[:500]
            await self.outbox_repository.create(email)
            raise BusinessRuleViolation(f"The test email was not sent: {error}", code="EMAIL_SEND_FAILED")
        email.mark_sent(now)
        return await self.outbox_repository.create(email)

    async def deliver_due(self, limit: int = 50) -> Tuple[int, int, List[OutboundEmail]]:
        """Send every due message once; (sent, failed attempts, messages given up on)."""
        settings = await self.get_settings()
        if not settings.configured:
            return 0, 0, []
        password = self._password(settings)
        sent = failed = 0
        abandoned: List[OutboundEmail] = []
        for email in await self.outbox_repository.list_due(datetime.now(UTC), limit):
            try:
                await self.transport.send(settings, password, email)
                email.mark_sent(datetime.now(UTC))
                sent += 1
            except Exception as e:
                email.mark_failed(datetime.now(UTC), _reason(e))
                failed += 1
                logger.warning("Email %s to its recipient failed (attempt %d)", email.id, email.attempts)
                if email.status is EmailStatus.FAILED:
                    abandoned.append(email)
            await self.outbox_repository.update(email)
        return sent, failed, abandoned

    async def list_recent(self, limit: int = 50, failing: bool = False) -> List[OutboundEmail]:
        return await self.outbox_repository.list_recent(limit, failing)
