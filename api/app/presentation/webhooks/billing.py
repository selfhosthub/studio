# api/app/presentation/webhooks/billing.py

"""Payment provider webhooks: verified, ledgered, then reconciled against the provider's state."""

import logging
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import settings
from app.domain.billing.models import ProviderEventStatus
from app.domain.billing.provider import WebhookVerificationError
from app.infrastructure.billing import stripe_provider_from_settings
from app.infrastructure.persistence.database import get_db_session_service
from app.infrastructure.repositories.billing_repository import (
    billing_sync_service_for_session,
)
from app.presentation.api.dependencies import get_event_bus

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Billing Webhooks"])


@router.post("/stripe", status_code=status.HTTP_200_OK, summary="Stripe webhook")
async def handle_stripe_webhook(
    request: Request,
    session: AsyncSession = Depends(get_db_session_service),
) -> Dict[str, Any]:
    """Ledger the delivery and reconcile its subscription; 503 until Stripe is configured."""
    provider = stripe_provider_from_settings(settings)
    if provider is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Stripe is not configured on this deployment",
        )
    payload = await request.body()
    signature = request.headers.get("Stripe-Signature")
    sync = billing_sync_service_for_session(session, provider, get_event_bus())
    try:
        outcome = await sync.handle_webhook(payload, signature)
    except WebhookVerificationError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Webhook signature could not be verified",
        )
    await session.commit()
    if outcome == ProviderEventStatus.FAILED.value:
        # A non-2xx makes the provider redeliver; the stored failed row lets the redelivery apply
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The delivery could not be applied and will be retried",
        )
    await sync.publish_pending()
    return {"received": True, "status": outcome}
