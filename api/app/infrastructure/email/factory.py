# api/app/infrastructure/email/factory.py

"""Builds the email service on a session."""

from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.application.interfaces import EventBus
from app.application.services.abandoned_mail_service import AbandonedMailService
from app.application.services.account_email_service import AccountEmailService
from app.application.services.bell_notifier import BellNotifier
from app.application.services.email_service import EmailService
from app.config.settings import settings
from app.infrastructure.auth.password_service import PasswordService
from app.infrastructure.repositories.account_token_repository import SQLAlchemyAccountTokenRepository
from app.infrastructure.repositories.notification_repository import SQLAlchemyNotificationRepository
from app.infrastructure.repositories.organization_repository import (
    SQLAlchemyOrganizationRepository,
    SQLAlchemyUserRepository,
)
from app.infrastructure.email.smtp_transport import SmtpTransport
from app.infrastructure.repositories.email_repository import (
    SQLAlchemyEmailSettingsRepository,
    SQLAlchemyOutboundEmailRepository,
)
from app.infrastructure.security.credential_encryption import get_credential_encryption


def email_service_for_session(session: AsyncSession) -> EmailService:
    return EmailService(
        settings_repository=SQLAlchemyEmailSettingsRepository(session),
        outbox_repository=SQLAlchemyOutboundEmailRepository(session),
        transport=SmtpTransport(),
        cipher=get_credential_encryption(),
    )


def account_email_service_for_session(session: AsyncSession) -> AccountEmailService:
    return AccountEmailService(
        email_service=email_service_for_session(session),
        token_repository=SQLAlchemyAccountTokenRepository(session),
        user_repository=SQLAlchemyUserRepository(session),
        password_service=PasswordService(),
        frontend_url=settings.FRONTEND_URL,
        organization_repository=SQLAlchemyOrganizationRepository(session),
    )


def abandoned_mail_service_for_session(
    session: AsyncSession, event_bus: Optional[EventBus] = None
) -> AbandonedMailService:
    return AbandonedMailService(
        tokens=SQLAlchemyAccountTokenRepository(session),
        users=SQLAlchemyUserRepository(session),
        organizations=SQLAlchemyOrganizationRepository(session),
        bell=BellNotifier(SQLAlchemyNotificationRepository(session), event_bus),
    )
