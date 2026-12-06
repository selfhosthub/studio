# api/app/infrastructure/email/notification_factory.py

"""Builds the notification email service on a session."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.notification_email_service import NotificationEmailService
from app.config.settings import settings
from app.infrastructure.email.factory import email_service_for_session
from app.infrastructure.repositories.email_repository import (
    SQLAlchemyEmailPreferencesRepository,
    SQLAlchemyNotificationMailSource,
)
from app.infrastructure.repositories.organization_repository import SQLAlchemyUserRepository
from app.infrastructure.security.unsubscribe_token import read_unsubscribe, sign_unsubscribe


def notification_email_service_for_session(session: AsyncSession) -> NotificationEmailService:
    return NotificationEmailService(
        email_service=email_service_for_session(session),
        preferences=SQLAlchemyEmailPreferencesRepository(session),
        source=SQLAlchemyNotificationMailSource(session),
        users=SQLAlchemyUserRepository(session),
        frontend_url=settings.FRONTEND_URL,
        api_url=settings.external_api_base,
        sign_unsubscribe=sign_unsubscribe,
        read_unsubscribe=read_unsubscribe,
    )
