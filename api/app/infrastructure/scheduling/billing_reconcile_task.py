# api/app/infrastructure/scheduling/billing_reconcile_task.py

"""Periodic reconcile of subscriptions against the payment provider."""

import logging
from typing import Any, Awaitable, Callable, Optional

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.application.interfaces import EventBus
from app.domain.billing.provider import BillingProvider
from app.infrastructure.errors import safe_error_message
from app.infrastructure.repositories.billing_repository import (
    SQLAlchemyBillingSettingsRepository,
    billing_admin_service_for_session,
    billing_sync_service_for_session,
)
from app.infrastructure.repositories.organization_repository import (
    SQLAlchemyOrganizationRepository,
)

logger = logging.getLogger(__name__)


def build_billing_reconcile_callback(
    session_factory: async_sessionmaker[AsyncSession],
    provider: Optional[BillingProvider],
    event_bus: Optional[EventBus] = None,
) -> Callable[[], Awaitable[Any]]:
    """A zero-arg callback: ends expired manual subscriptions, and reconciles with the provider when one is configured."""

    async def _run() -> None:
        try:
            async with session_factory() as session:
                settings = await SQLAlchemyBillingSettingsRepository(session).get()
                if settings is None or not settings.enabled:
                    return
                admin = billing_admin_service_for_session(
                    session, SQLAlchemyOrganizationRepository(session), provider, provider is not None
                )
                expired = await admin.expire_manual_subscriptions()
                sync = None
                touched = 0
                if provider is not None:
                    sync = billing_sync_service_for_session(session, provider, event_bus)
                    touched = await sync.reconcile()
                await session.commit()
            if sync is not None:
                await sync.publish_pending()
            if touched or expired:
                logger.info(
                    "Billing reconcile touched %d subscriptions, ended %d manual", touched, expired
                )
        except Exception as e:
            logger.error("Billing reconcile failed: %s", safe_error_message(e))

    return _run
