# api/app/domain/billing/provider.py

"""The payment provider port; Stripe is the one implementation shipped."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple

from app.domain.billing.models import (
    BillingPlan,
    ProviderSubscriptionState,
    ProviderWebhookEvent,
)


class WebhookVerificationError(Exception):
    """The delivery's signature did not verify."""


class BillingProvider(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...

    @abstractmethod
    def verify_webhook(self, payload: bytes, signature: Optional[str]) -> ProviderWebhookEvent:
        """Verify the delivery and reduce it; raises WebhookVerificationError."""
        ...

    @abstractmethod
    def reduce_event(self, event_id: str, event_type: str, data: Dict[str, Any]) -> ProviderWebhookEvent:
        """Reduce a delivery's object to what the sync needs; the same reduction a verified delivery gets."""
        ...

    @abstractmethod
    async def get_subscription(
        self, provider_subscription_id: str
    ) -> Optional[ProviderSubscriptionState]:
        """The provider's current state, None when the provider does not know the id."""
        ...

    @abstractmethod
    async def list_subscriptions(self) -> List[ProviderSubscriptionState]:
        """Every subscription on the provider account, for reconcile."""
        ...

    @abstractmethod
    async def create_customer(
        self, name: str, email: Optional[str], metadata: Dict[str, str]
    ) -> str:
        """Create the provider's customer for an organization; returns its id."""
        ...

    @abstractmethod
    async def sync_plan(self, plan: BillingPlan) -> Tuple[str, str]:
        """Create or update the provider's product and price for a plan; returns (product_id, price_id)."""
        ...

    @abstractmethod
    async def sync_annual_price(self, plan: BillingPlan, product_id: str) -> Optional[str]:
        """Create or archive the plan's yearly price on its product; returns the price id, or None when the plan has none."""
        ...

    @abstractmethod
    async def archive_plan(self, plan: BillingPlan) -> None:
        """Archive the plan's product and prices at the provider so nothing new can buy them."""
        ...

    @abstractmethod
    async def create_checkout_session(
        self,
        plan: BillingPlan,
        customer_id: str,
        success_url: str,
        cancel_url: str,
        metadata: Dict[str, str],
        trial_days: Optional[int] = None,
        annual: bool = False,
    ) -> str:
        """A hosted checkout for the plan's price, or its yearly price; returns the URL to send the buyer to."""
        ...

    @abstractmethod
    async def sync_portal_configuration(
        self, plans: List[BillingPlan], configuration_id: Optional[str]
    ) -> Optional[str]:
        """Create or update the portal configuration that lets subscribers switch among plans; returns its id."""
        ...

    @abstractmethod
    async def create_portal_session(
        self, customer_id: str, return_url: str, configuration_id: Optional[str] = None
    ) -> str:
        """The provider's self-service portal for cards, receipts, plan changes and cancellation; returns its URL."""
        ...

    @abstractmethod
    async def cancel_subscription(
        self, provider_subscription_id: str, at_period_end: bool = True
    ) -> ProviderSubscriptionState:
        """Cancel at the provider; returns the resulting state."""
        ...
