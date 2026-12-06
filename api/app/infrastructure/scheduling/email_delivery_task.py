# api/app/infrastructure/scheduling/email_delivery_task.py

"""Periodic delivery of the email outbox."""

import logging
from typing import Any, Awaitable, Callable, Optional

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.application.interfaces import EventBus
from app.infrastructure.email.factory import (
    abandoned_mail_service_for_session,
    account_email_service_for_session,
    email_service_for_session,
)
from app.infrastructure.email.notification_factory import notification_email_service_for_session
from app.infrastructure.errors import safe_error_message

logger = logging.getLogger(__name__)


def build_email_delivery_callback(
    session_factory: async_sessionmaker[AsyncSession],
    event_bus: Optional[EventBus] = None,
) -> Callable[[], Awaitable[Any]]:
    """A zero-arg callback: queues new notification email and due digests, then sends every due message once."""

    async def _run() -> None:
        try:
            async with session_factory() as session:
                notices = notification_email_service_for_session(session)
                queued = await notices.deliver_immediate()
                digests = await notices.send_digests()
                sent, failed, abandoned = await email_service_for_session(session).deliver_due()
                await abandoned_mail_service_for_session(session, event_bus).handle(abandoned)
                released = await account_email_service_for_session(session).release_unconfirmed()
            if sent or failed or queued or digests or abandoned or released:
                logger.info(
                    "Email delivery queued %d notices and %d digests, sent %d, %d failed attempts, "
                    "%d given up, %d unconfirmed sign-ups released",
                    queued, digests, sent, failed, len(abandoned), released,
                )
        except Exception as e:
            logger.error("Email delivery failed: %s", safe_error_message(e))

    return _run
