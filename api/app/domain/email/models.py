# api/app/domain/email/models.py

"""Outbound email: the deployment's SMTP settings and the outbox of messages to send."""

from datetime import UTC, datetime, timedelta
from enum import Enum
from typing import Optional
import uuid

from pydantic import Field

from app.domain.common.base_entity import AggregateRoot

# Seconds to wait before each retry of a failed send: three tries in about 35 minutes, then abandoned
RETRY_DELAYS = (300, 1800)
MAX_ATTEMPTS = len(RETRY_DELAYS) + 1


class SmtpSecurity(str, Enum):
    STARTTLS = "starttls"
    TLS = "tls"
    NONE = "none"


class EmailStatus(str, Enum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"


class EmailSettings(AggregateRoot):
    """The deployment's one SMTP configuration; email is off until enabled with a host and a From address."""

    enabled: bool = False
    smtp_host: Optional[str] = None
    smtp_port: int = 587
    smtp_security: SmtpSecurity = SmtpSecurity.STARTTLS
    smtp_username: Optional[str] = None
    smtp_password_encrypted: Optional[str] = None
    from_name: Optional[str] = None
    from_address: Optional[str] = None
    reply_to: Optional[str] = None
    turnstile_site_key: Optional[str] = None
    contact_to_super_admins: bool = False
    turnstile_secret_encrypted: Optional[str] = None
    digest_weekday: int = Field(default=0, ge=0, le=6)
    digest_hour: int = Field(default=9, ge=0, le=23)
    updated_by: Optional[uuid.UUID] = None

    @property
    def configured(self) -> bool:
        """True when mail can be sent: switched on with a host and a From address."""
        return bool(self.enabled and self.smtp_host and self.from_address)

    @property
    def password_set(self) -> bool:
        return bool(self.smtp_password_encrypted)

    @property
    def turnstile_enabled(self) -> bool:
        """True when both Turnstile keys are saved; sign-up, reset and contact then need a passed check."""
        return bool(self.turnstile_site_key and self.turnstile_secret_encrypted)


class OutboundEmail(AggregateRoot):
    """One message in the outbox, sent by the delivery task and retried on failure."""

    to_address: str
    subject: str
    text_body: str
    html_body: Optional[str] = None
    kind: str = "general"
    user_id: Optional[uuid.UUID] = None
    status: EmailStatus = EmailStatus.PENDING
    attempts: int = 0
    last_error: Optional[str] = None
    next_attempt_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    sent_at: Optional[datetime] = None
    unsubscribe_url: Optional[str] = None
    reply_to: Optional[str] = None

    def mark_sent(self, now: datetime) -> None:
        self.status = EmailStatus.SENT
        self.attempts += 1
        self.sent_at = now
        self.last_error = None

    def mark_failed(self, now: datetime, error: str) -> None:
        """Schedule the next retry, or give up after the last one."""
        self.attempts += 1
        self.last_error = error[:500]
        if self.attempts > len(RETRY_DELAYS):
            self.status = EmailStatus.FAILED
        else:
            self.next_attempt_at = now + timedelta(seconds=RETRY_DELAYS[self.attempts - 1])
