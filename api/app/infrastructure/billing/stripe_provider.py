# api/app/infrastructure/billing/stripe_provider.py

"""Stripe behind the BillingProvider port: webhook verification and current subscription state."""

import asyncio
import logging
from datetime import UTC, datetime
from typing import Any, Dict, List, Optional, Tuple, cast

import stripe

from app.domain.billing.models import (
    BillingInterval,
    BillingPlan,
    ProviderSubscriptionState,
    ProviderWebhookEvent,
    SubscriptionStatus,
)
from app.domain.billing.provider import BillingProvider, WebhookVerificationError

logger = logging.getLogger(__name__)

STRIPE = "stripe"

STATUS_MAP = {
    "trialing": SubscriptionStatus.TRIALING,
    "active": SubscriptionStatus.ACTIVE,
    "past_due": SubscriptionStatus.PAST_DUE,
    "paused": SubscriptionStatus.PAST_DUE,
    "unpaid": SubscriptionStatus.UNPAID,
    "canceled": SubscriptionStatus.CANCELED,
    "incomplete": SubscriptionStatus.INCOMPLETE,
    "incomplete_expired": SubscriptionStatus.INCOMPLETE,
}

SUBSCRIPTION_EVENTS = (
    "customer.subscription.",
    "checkout.session.completed",
)


def _ts(value: Any) -> Optional[datetime]:
    """A Stripe unix timestamp as an aware datetime."""
    if value is None:
        return None
    return datetime.fromtimestamp(int(value), tz=UTC)


def _ref(value: Any) -> Optional[str]:
    """A Stripe id whether expanded or not."""
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return value.get("id") if hasattr(value, "get") else getattr(value, "id", None)


def _plain(obj: Any) -> Any:
    """A Stripe object as dicts and lists, however deep; anything else passes through."""
    if hasattr(obj, "to_dict"):
        obj = obj.to_dict()
    if isinstance(obj, dict):
        return {str(k): _plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_plain(v) for v in obj]
    return obj


def _json_safe(obj: Any) -> Any:
    """_plain, with every leaf the JSON column cannot hold rendered as a string."""
    plain = _plain(obj)
    if isinstance(plain, dict):
        return {k: _json_safe(v) for k, v in plain.items()}
    if isinstance(plain, list):
        return [_json_safe(v) for v in plain]
    if plain is None or isinstance(plain, (str, int, float, bool)):
        return plain
    return str(plain)


def _field(obj: Any, key: str) -> Any:
    """A field of a Stripe object whether it behaves as a dict or an object."""
    if hasattr(obj, "get"):
        return obj.get(key)
    return getattr(obj, key, None)


INTERVAL_MAP = {"month": BillingInterval.MONTHLY, "year": BillingInterval.YEARLY}


def map_subscription(sub: Any) -> ProviderSubscriptionState:
    """Normalize a Stripe subscription object or dict."""
    sub = _plain(sub)
    items = _field(sub, "items") or {}
    rows = _field(items, "data")
    first = rows[0] if rows else None
    price = _field(first, "price") if first is not None else None
    price_id = _ref(price)
    recurring = _field(price, "recurring") if price is not None and not isinstance(price, str) else None
    interval = INTERVAL_MAP.get(str(_field(recurring, "interval"))) if recurring else None
    # Newer Stripe API versions carry the period on the subscription item, not the subscription.
    period_start = _field(sub, "current_period_start")
    period_end = _field(sub, "current_period_end")
    if first is not None:
        period_start = period_start if period_start is not None else _field(first, "current_period_start")
        period_end = period_end if period_end is not None else _field(first, "current_period_end")
    return ProviderSubscriptionState(
        provider_subscription_id=str(_field(sub, "id")),
        provider_customer_id=_ref(_field(sub, "customer")),
        status=STATUS_MAP.get(str(_field(sub, "status")), SubscriptionStatus.INCOMPLETE),
        price_id=price_id,
        interval=interval,
        trial_end=_ts(_field(sub, "trial_end")),
        current_period_start=_ts(period_start),
        current_period_end=_ts(period_end),
        cancel_at_period_end=bool(_field(sub, "cancel_at_period_end")),
        canceled_at=_ts(_field(sub, "canceled_at")),
        ended_at=_ts(_field(sub, "ended_at")),
        metadata={str(k): str(v) for k, v in dict(_field(sub, "metadata") or {}).items()},
    )


# Checkout sessions whose payment is complete, at once or after an asynchronous method settles
CHECKOUT_PAID_EVENTS = frozenset({"checkout.session.completed", "checkout.session.async_payment_succeeded"})


def portal_features(plans: List[BillingPlan]) -> Dict[str, Any]:
    """The portal features Studio relies on: invoices, cards, cancel at period end, prorated switches among the plans."""
    products = [
        {
            "product": plan.provider_product_id,
            "prices": [p for p in (plan.provider_price_id, plan.provider_annual_price_id) if p],
        }
        for plan in plans
        if plan.provider_product_id and plan.provider_price_id
    ]
    subscription_update: Dict[str, Any] = {"enabled": bool(products)}
    if products:
        subscription_update.update(
            default_allowed_updates=["price"],
            products=products,
            proration_behavior="create_prorations",
        )
    return {
        "invoice_history": {"enabled": True},
        "payment_method_update": {"enabled": True},
        "subscription_cancel": {"enabled": True, "mode": "at_period_end"},
        "subscription_update": subscription_update,
    }


class StripeProvider(BillingProvider):
    def __init__(self, secret_key: str, webhook_secret: str, client: Optional[Any] = None):
        self._webhook_secret = webhook_secret
        self._client = client or stripe.StripeClient(secret_key)

    @property
    def name(self) -> str:
        return STRIPE

    def verify_webhook(self, payload: bytes, signature: Optional[str]) -> ProviderWebhookEvent:
        try:
            event = stripe.Webhook.construct_event(payload, signature, self._webhook_secret)
        except (stripe.SignatureVerificationError, ValueError) as e:
            raise WebhookVerificationError(type(e).__name__) from e
        return self.reduce_event(event["id"], event["type"], _json_safe(event["data"]["object"]))

    def reduce_event(self, event_id: str, event_type: str, data: Dict[str, Any]) -> ProviderWebhookEvent:
        reduced = ProviderWebhookEvent(event_id=event_id, event_type=event_type, payload=data)
        if event_type.startswith("customer.subscription."):
            reduced.subscription_ref = data.get("id")
            reduced.customer_ref = _ref(data.get("customer"))
        elif event_type in CHECKOUT_PAID_EVENTS:
            reduced.subscription_ref = _ref(data.get("subscription"))
            reduced.customer_ref = _ref(data.get("customer"))
            if data.get("mode") == "payment":
                reduced.one_time_paid = data.get("payment_status") == "paid"
                reduced.payment_ref = _ref(data.get("payment_intent"))
                reduced.metadata = {str(k): str(v) for k, v in (data.get("metadata") or {}).items()}
                reduced.amount_cents = data.get("amount_total")
                reduced.currency = data.get("currency")
        elif event_type.startswith("invoice."):
            parent = (data.get("parent") or {}).get("subscription_details") or {}
            reduced.subscription_ref = _ref(data.get("subscription")) or _ref(parent.get("subscription"))
            reduced.customer_ref = _ref(data.get("customer"))
            reduced.amount_cents = data.get("amount_paid")
            if reduced.amount_cents is None:
                reduced.amount_cents = data.get("amount_due")
            reduced.currency = data.get("currency")
            reduced.receipt_url = data.get("hosted_invoice_url")
            reduced.provider_object_id = data.get("id")
            reduced.period_start = _ts(data.get("period_start"))
            reduced.period_end = _ts(data.get("period_end"))
        elif event_type.startswith("charge."):
            reduced.customer_ref = _ref(data.get("customer"))
            reduced.payment_ref = _ref(data.get("payment_intent"))
            reduced.refunded_in_full = bool(data.get("refunded"))
            reduced.amount_cents = data.get("amount_refunded") or data.get("amount")
            reduced.currency = data.get("currency")
            reduced.receipt_url = data.get("receipt_url")
            reduced.provider_object_id = data.get("id")
            if event_type.startswith("charge.dispute."):
                reduced.dispute_status = data.get("status")
        return reduced

    async def get_subscription(
        self, provider_subscription_id: str
    ) -> Optional[ProviderSubscriptionState]:
        try:
            sub = await asyncio.to_thread(
                self._client.v1.subscriptions.retrieve, provider_subscription_id
            )
        except stripe.InvalidRequestError as e:
            if getattr(e, "code", None) == "resource_missing":
                return None
            raise
        return map_subscription(sub)

    async def list_subscriptions(self) -> List[ProviderSubscriptionState]:
        states: List[ProviderSubscriptionState] = []
        starting_after: Optional[str] = None
        while True:
            params: Dict[str, Any] = {"status": "all", "limit": 100}
            if starting_after:
                params["starting_after"] = starting_after
            page = await asyncio.to_thread(
                self._client.v1.subscriptions.list, cast(Any, params)
            )
            rows = list(page.data)
            states.extend(map_subscription(s) for s in rows)
            if not page.has_more or not rows:
                break
            starting_after = rows[-1].id
        return states

    async def create_customer(
        self, name: str, email: Optional[str], metadata: Dict[str, str]
    ) -> str:
        params: Dict[str, Any] = {"name": name, "metadata": metadata}
        if email:
            params["email"] = email
        customer = await asyncio.to_thread(self._client.v1.customers.create, cast(Any, params))
        return str(_field(customer, "id"))

    async def sync_plan(self, plan: BillingPlan) -> Tuple[str, str]:
        """Products are reused and renamed; a price is never edited, a change makes a new one."""
        product_id = plan.provider_product_id
        product_params: Dict[str, Any] = {
            "name": plan.name,
            "metadata": {"plan_id": str(plan.id), "slug": plan.slug, "kind": plan.kind.value},
        }
        if plan.description:
            product_params["description"] = plan.description
        if product_id:
            await asyncio.to_thread(
                self._client.v1.products.update, product_id, cast(Any, product_params)
            )
        else:
            product = await asyncio.to_thread(
                self._client.v1.products.create, cast(Any, product_params)
            )
            product_id = str(_field(product, "id"))
        interval = None
        if plan.interval is not BillingInterval.ONE_TIME:
            interval = "year" if plan.interval is BillingInterval.YEARLY else "month"
        price_id = await self._ensure_price(
            plan, product_id, plan.provider_price_id, plan.price_cents, interval
        )
        return product_id, price_id

    async def sync_annual_price(self, plan: BillingPlan, product_id: str) -> Optional[str]:
        if not plan.offers_annual:
            if plan.provider_annual_price_id:
                await self._archive_price(plan.provider_annual_price_id)
            return None
        return await self._ensure_price(
            plan, product_id, plan.provider_annual_price_id, int(plan.annual_price_cents or 0), "year"
        )

    async def archive_plan(self, plan: BillingPlan) -> None:
        for price_id in (plan.provider_price_id, plan.provider_annual_price_id):
            if price_id:
                await self._archive_price(price_id)
        if plan.provider_product_id:
            await asyncio.to_thread(
                self._client.v1.products.update,
                plan.provider_product_id,
                cast(Any, {"active": False}),
            )

    async def _archive_price(self, price_id: str) -> None:
        await asyncio.to_thread(
            self._client.v1.prices.update, price_id, cast(Any, {"active": False})
        )

    async def _ensure_price(
        self,
        plan: BillingPlan,
        product_id: str,
        current_id: Optional[str],
        amount: int,
        interval: Optional[str],
    ) -> str:
        """Keeps the current price when it matches; otherwise archives it and makes a new one."""
        price_params: Dict[str, Any] = {
            "product": product_id,
            "unit_amount": amount,
            "currency": plan.currency,
            "metadata": {"plan_id": str(plan.id)},
        }
        if interval:
            price_params["recurring"] = {"interval": interval}
        if current_id:
            current = _plain(
                await asyncio.to_thread(self._client.v1.prices.retrieve, current_id)
            )
            recurring = _field(current, "recurring") or {}
            same = (
                _field(current, "unit_amount") == amount
                and _field(current, "currency") == plan.currency
                and (_field(recurring, "interval") if recurring else None) == interval
            )
            if same:
                return current_id
            await self._archive_price(current_id)
        price = await asyncio.to_thread(self._client.v1.prices.create, cast(Any, price_params))
        return str(_field(price, "id"))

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
        price_id = plan.provider_annual_price_id if annual else plan.provider_price_id
        if not price_id:
            raise ValueError("Plan has no provider price; sync it first")
        recurring = plan.interval is not BillingInterval.ONE_TIME
        params: Dict[str, Any] = {
            "mode": "subscription" if recurring else "payment",
            "customer": customer_id,
            "line_items": [{"price": price_id, "quantity": 1}],
            "success_url": success_url,
            "cancel_url": cancel_url,
            "metadata": metadata,
        }
        if recurring:
            subscription_data: Dict[str, Any] = {"metadata": metadata}
            if trial_days:
                subscription_data["trial_period_days"] = trial_days
            params["subscription_data"] = subscription_data
        session = await asyncio.to_thread(
            self._client.v1.checkout.sessions.create, cast(Any, params)
        )
        return str(_field(session, "url"))

    async def sync_portal_configuration(
        self, plans: List[BillingPlan], configuration_id: Optional[str]
    ) -> Optional[str]:
        """One portal configuration offering every plan's product and prices; a missing one is recreated."""
        params = cast(Any, {"features": portal_features(plans)})
        if configuration_id:
            try:
                configuration = await asyncio.to_thread(
                    self._client.v1.billing_portal.configurations.update, configuration_id, params
                )
                return str(_field(configuration, "id"))
            except stripe.InvalidRequestError as e:
                if getattr(e, "code", None) != "resource_missing":
                    raise
        configuration = await asyncio.to_thread(
            self._client.v1.billing_portal.configurations.create, params
        )
        return str(_field(configuration, "id"))

    async def create_portal_session(
        self, customer_id: str, return_url: str, configuration_id: Optional[str] = None
    ) -> str:
        params: Dict[str, Any] = {"customer": customer_id, "return_url": return_url}
        if configuration_id:
            params["configuration"] = configuration_id
        try:
            session = await asyncio.to_thread(
                self._client.v1.billing_portal.sessions.create, cast(Any, params)
            )
        except Exception as e:
            logger.warning("Stripe customer portal session failed for %s: %s", customer_id, e)
            raise
        return str(_field(session, "url"))

    async def cancel_subscription(
        self, provider_subscription_id: str, at_period_end: bool = True
    ) -> ProviderSubscriptionState:
        if at_period_end:
            sub = await asyncio.to_thread(
                self._client.v1.subscriptions.update,
                provider_subscription_id,
                cast(Any, {"cancel_at_period_end": True}),
            )
        else:
            sub = await asyncio.to_thread(
                self._client.v1.subscriptions.cancel, provider_subscription_id
            )
        return map_subscription(sub)


def stripe_provider_from_settings(settings: Any) -> Optional[StripeProvider]:
    """A StripeProvider when the three Stripe settings are present, else None."""
    if not settings.stripe_configured:
        return None
    return StripeProvider(settings.STRIPE_SECRET_KEY, settings.STRIPE_WEBHOOK_SECRET)
