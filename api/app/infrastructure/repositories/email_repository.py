# api/app/infrastructure/repositories/email_repository.py

"""SQLAlchemy adapters for the SMTP settings and the outbox."""

import uuid
from datetime import datetime
from typing import List, Optional, Sequence

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.email.models import EmailSettings, EmailStatus, OutboundEmail, SmtpSecurity
from app.domain.email.preferences import (
    EmailKind,
    EmailMode,
    EmailPreferences,
    EmailPreferencesRepository,
    NotificationMailSource,
    PendingNotification,
)
from app.domain.email.repository import EmailSettingsRepository, OutboundEmailRepository
from app.domain.notification.models import ChannelType
from app.infrastructure.persistence.models import (
    EmailPreferencesModel,
    EmailSettingsModel,
    NotificationModel,
    OutboundEmailModel,
)


class SQLAlchemyEmailSettingsRepository(EmailSettingsRepository):
    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _to_domain(m: EmailSettingsModel) -> EmailSettings:
        return EmailSettings(
            id=m.id,
            enabled=m.enabled,
            smtp_host=m.smtp_host,
            smtp_port=m.smtp_port,
            smtp_security=SmtpSecurity(m.smtp_security),
            smtp_username=m.smtp_username,
            smtp_password_encrypted=m.smtp_password,
            from_name=m.from_name,
            from_address=m.from_address,
            reply_to=m.reply_to,
            digest_weekday=m.digest_weekday,
            digest_hour=m.digest_hour,
            turnstile_site_key=m.turnstile_site_key,
            contact_to_super_admins=m.contact_to_super_admins,
            turnstile_secret_encrypted=m.turnstile_secret,
            updated_by=m.updated_by,
            created_at=m.created_at,
            updated_at=m.updated_at,
        )

    async def _first(self) -> Optional[EmailSettingsModel]:
        result = await self.session.execute(
            select(EmailSettingsModel).order_by(EmailSettingsModel.created_at).limit(1)
        )
        return result.scalars().first()

    async def get(self) -> Optional[EmailSettings]:
        model = await self._first()
        return self._to_domain(model) if model else None

    async def save(self, settings: EmailSettings) -> EmailSettings:
        """Write onto the deployment's single row, creating it on first save."""
        model = await self._first()
        if model is None:
            model = EmailSettingsModel(id=settings.id)
            self.session.add(model)
        model.enabled = settings.enabled
        model.smtp_host = settings.smtp_host
        model.smtp_port = settings.smtp_port
        model.smtp_security = settings.smtp_security.value
        model.smtp_username = settings.smtp_username
        model.smtp_password = settings.smtp_password_encrypted
        model.from_name = settings.from_name
        model.from_address = settings.from_address
        model.reply_to = settings.reply_to
        model.digest_weekday = settings.digest_weekday
        model.digest_hour = settings.digest_hour
        model.turnstile_site_key = settings.turnstile_site_key
        model.contact_to_super_admins = settings.contact_to_super_admins
        model.turnstile_secret = settings.turnstile_secret_encrypted
        model.updated_by = settings.updated_by
        await self.session.commit()
        await self.session.refresh(model)
        return self._to_domain(model)


class SQLAlchemyOutboundEmailRepository(OutboundEmailRepository):
    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _to_domain(m: OutboundEmailModel) -> OutboundEmail:
        return OutboundEmail(
            id=m.id,
            to_address=m.to_address,
            subject=m.subject,
            text_body=m.text_body,
            html_body=m.html_body,
            kind=m.kind,
            user_id=m.user_id,
            status=EmailStatus(m.status),
            attempts=m.attempts,
            last_error=m.last_error,
            next_attempt_at=m.next_attempt_at,
            sent_at=m.sent_at,
            unsubscribe_url=m.unsubscribe_url,
            reply_to=m.reply_to,
            created_at=m.created_at,
            updated_at=m.updated_at,
        )

    async def create(self, email: OutboundEmail) -> OutboundEmail:
        model = OutboundEmailModel(
            id=email.id,
            to_address=email.to_address,
            subject=email.subject,
            text_body=email.text_body,
            html_body=email.html_body,
            kind=email.kind,
            user_id=email.user_id,
            status=email.status.value,
            attempts=email.attempts,
            last_error=email.last_error,
            next_attempt_at=email.next_attempt_at,
            sent_at=email.sent_at,
            unsubscribe_url=email.unsubscribe_url,
            reply_to=email.reply_to,
        )
        self.session.add(model)
        await self.session.commit()
        await self.session.refresh(model)
        return self._to_domain(model)

    async def update(self, email: OutboundEmail) -> OutboundEmail:
        model = await self.session.get(OutboundEmailModel, email.id)
        if model is None:
            raise ValueError(f"Outbound email {email.id} not found")
        model.status = email.status.value
        model.attempts = email.attempts
        model.last_error = email.last_error
        model.next_attempt_at = email.next_attempt_at
        model.sent_at = email.sent_at
        await self.session.commit()
        await self.session.refresh(model)
        return self._to_domain(model)

    async def list_due(self, now: datetime, limit: int = 50) -> List[OutboundEmail]:
        result = await self.session.execute(
            select(OutboundEmailModel)
            .where(OutboundEmailModel.status == EmailStatus.PENDING.value)
            .where(OutboundEmailModel.next_attempt_at <= now)
            .order_by(OutboundEmailModel.next_attempt_at)
            .limit(limit)
        )
        return [self._to_domain(m) for m in result.scalars().all()]

    async def any_sent(self, kind: str) -> bool:
        result = await self.session.execute(
            select(OutboundEmailModel.id)
            .where(OutboundEmailModel.kind == kind)
            .where(OutboundEmailModel.status == EmailStatus.SENT.value)
            .limit(1)
        )
        return result.first() is not None

    async def list_recent(self, limit: int = 50, failing: bool = False) -> List[OutboundEmail]:
        stmt = select(OutboundEmailModel)
        if failing:
            stmt = stmt.where(
                (OutboundEmailModel.status == EmailStatus.FAILED.value)
                | ((OutboundEmailModel.status == EmailStatus.PENDING.value) & (OutboundEmailModel.attempts > 0))
            )
        result = await self.session.execute(stmt.order_by(OutboundEmailModel.created_at.desc()).limit(limit))
        return [self._to_domain(m) for m in result.scalars().all()]


class SQLAlchemyEmailPreferencesRepository(EmailPreferencesRepository):
    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _to_domain(m: EmailPreferencesModel) -> EmailPreferences:
        modes = {}
        for kind, mode in (m.modes or {}).items():
            try:
                modes[EmailKind(kind)] = EmailMode(mode)
            except ValueError:
                continue
        return EmailPreferences(
            id=m.id,
            user_id=m.user_id,
            modes=modes,
            unsubscribed=m.unsubscribed,
            digest_sent_at=m.digest_sent_at,
            created_at=m.created_at,
            updated_at=m.updated_at,
        )

    async def get(self, user_id: uuid.UUID) -> Optional[EmailPreferences]:
        result = await self.session.execute(
            select(EmailPreferencesModel).where(EmailPreferencesModel.user_id == user_id)
        )
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model else None

    async def save(self, preferences: EmailPreferences) -> EmailPreferences:
        result = await self.session.execute(
            select(EmailPreferencesModel).where(EmailPreferencesModel.user_id == preferences.user_id)
        )
        model = result.scalar_one_or_none()
        if model is None:
            model = EmailPreferencesModel(id=preferences.id, user_id=preferences.user_id)
            self.session.add(model)
        model.modes = {kind.value: mode.value for kind, mode in preferences.modes.items()}
        model.unsubscribed = preferences.unsubscribed
        model.digest_sent_at = preferences.digest_sent_at
        await self.session.commit()
        await self.session.refresh(model)
        return self._to_domain(model)

    async def list_with_weekly(self) -> List[EmailPreferences]:
        result = await self.session.execute(
            select(EmailPreferencesModel).where(EmailPreferencesModel.unsubscribed.is_(False))
        )
        return [p for p in (self._to_domain(m) for m in result.scalars().all()) if p.weekly_kinds()]


class SQLAlchemyNotificationMailSource(NotificationMailSource):
    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _to_pending(m: NotificationModel) -> PendingNotification:
        try:
            kind = EmailKind(m.category or "other")
        except ValueError:
            kind = EmailKind.OTHER
        return PendingNotification(
            id=m.id,
            recipient_id=m.recipient_id,
            title=m.title,
            message=m.message,
            kind=kind,
            metadata=dict(m.client_metadata or {}),
            created_at=m.created_at,
        )

    async def list_pending(self, since: datetime, limit: int = 200) -> List[PendingNotification]:
        result = await self.session.execute(
            select(NotificationModel)
            .where(NotificationModel.email_handled_at.is_(None))
            .where(NotificationModel.channel_type == ChannelType.IN_APP.value)
            .where(NotificationModel.created_at >= since)
            .order_by(NotificationModel.created_at)
            .limit(limit)
        )
        return [self._to_pending(m) for m in result.scalars().all()]

    async def mark_handled(self, notification_ids: Sequence[uuid.UUID], now: datetime) -> None:
        if not notification_ids:
            return
        await self.session.execute(
            update(NotificationModel)
            .where(NotificationModel.id.in_(list(notification_ids)))
            .values(email_handled_at=now)
        )
        await self.session.commit()

    async def list_for_digest(
        self, recipient_id: uuid.UUID, since: datetime, kinds: Sequence[EmailKind], limit: int = 100
    ) -> List[PendingNotification]:
        result = await self.session.execute(
            select(NotificationModel)
            .where(NotificationModel.recipient_id == recipient_id)
            .where(NotificationModel.channel_type == ChannelType.IN_APP.value)
            .where(NotificationModel.created_at > since)
            .where(NotificationModel.category.in_([k.value for k in kinds]))
            .order_by(NotificationModel.created_at.desc())
            .limit(limit)
        )
        return [self._to_pending(m) for m in result.scalars().all()]
