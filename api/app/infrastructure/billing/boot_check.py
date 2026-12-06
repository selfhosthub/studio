# api/app/infrastructure/billing/boot_check.py

"""Boot-time check: billing switched on needs every Stripe setting present."""

import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.infrastructure.repositories.billing_repository import (
    SQLAlchemyBillingSettingsRepository,
)

logger = logging.getLogger(__name__)


class BillingMisconfiguredError(RuntimeError):
    """Billing is enabled but the Stripe settings are incomplete."""


async def check_billing_boot(
    session_factory: async_sessionmaker[AsyncSession], settings: Any
) -> None:
    """Refuse to boot when billing is on and a Stripe setting is missing.

    A settings read that fails (schema not migrated yet) is logged and skipped, never fatal.
    """
    try:
        async with session_factory() as session:
            row = await SQLAlchemyBillingSettingsRepository(session).get()
    except Exception as e:
        logger.warning("Billing boot check could not read billing settings: %s", e)
        return
    if row is None or not row.enabled:
        return
    if not settings.stripe_configured:
        raise BillingMisconfiguredError(
            "Billing is enabled but SHS_STRIPE_SECRET_KEY, SHS_STRIPE_WEBHOOK_SECRET "
            "or SHS_STRIPE_PUBLISHABLE_KEY is not set"
        )
    logger.info("Billing enabled; Stripe settings present")
