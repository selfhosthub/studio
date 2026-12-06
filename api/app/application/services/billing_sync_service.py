# api/app/application/services/billing_sync_service.py

"""Keeps local subscriptions equal to the provider's current state; webhooks only trigger a read."""

import logging
import uuid
from datetime import UTC, datetime
from typing import List, Optional

from app.application.interfaces import EventBus
from app.domain.billing.events import (
    PaymentFailedEvent,
    PaymentSucceededEvent,
    SubscriptionCreatedEvent,
    SubscriptionStatusChangedEvent,
)
from app.domain.billing.models import (
    BillingPlan,
    BillingSettings,
    BillingTransaction,
    PlanKind,
    ProviderEvent,
    ProviderEventStatus,
    ProviderSubscriptionState,
    ProviderWebhookEvent,
    QuotaName,
    RunCredit,
    RunCreditKind,
    Subscription,
    SubscriptionSource,
    TransactionKind,
    add_months,
)
from app.domain.billing.provider import BillingProvider
from app.domain.billing.repository import (
    BillingPlanRepository,
    BillingSettingsRepository,
    RunCreditRepository,
    BillingTransactionRepository,
    ProviderEventRepository,
    SubscriptionRepository,
)
from app.domain.common.events import DomainEvent
from app.infrastructure.errors import safe_error_message

logger = logging.getLogger(__name__)

ORGANIZATION_KEY = "organization_id"
PLAN_KEY = "plan_id"

# Stored statuses a redelivery of the same event may apply again
RETRY_STATUSES = frozenset({ProviderEventStatus.FAILED, ProviderEventStatus.RECEIVED})

TRANSACTION_EVENTS = {
    "invoice.paid": (TransactionKind.CHARGE, "succeeded"),
    "invoice.payment_failed": (TransactionKind.CHARGE, "failed"),
    "charge.refunded": (TransactionKind.REFUND, "succeeded"),
}

DISPUTE_EVENTS = frozenset({"charge.dispute.created", "charge.dispute.closed"})


class BillingSyncService:
    """Applies the provider's current subscription state and records the money events."""

    def __init__(
        self,
        provider: BillingProvider,
        subscription_repository: SubscriptionRepository,
        plan_repository: BillingPlanRepository,
        event_repository: ProviderEventRepository,
        transaction_repository: BillingTransactionRepository,
        event_bus: Optional[EventBus] = None,
        credit_repository: Optional[RunCreditRepository] = None,
        settings_repository: Optional[BillingSettingsRepository] = None,
    ):
        self.provider = provider
        self.subscription_repository = subscription_repository
        self.plan_repository = plan_repository
        self.event_repository = event_repository
        self.transaction_repository = transaction_repository
        self.event_bus = event_bus
        self.credit_repository = credit_repository
        self.settings_repository = settings_repository
        self._pending: List[DomainEvent] = []

    async def publish_pending(self) -> None:
        """Publish the events collected during a sync; call after the transaction commits."""
        events, self._pending = self._pending, []
        if self.event_bus is None:
            return
        for event in events:
            await self.event_bus.publish(event)

    async def _plan_for_price(self, price_id: Optional[str]) -> Optional[BillingPlan]:
        if not price_id:
            return None
        for plan in await self.plan_repository.list(active_only=False):
            if price_id in (plan.provider_price_id, plan.provider_annual_price_id):
                return plan
        return None

    async def _resolve_plan_id(self, state: ProviderSubscriptionState) -> Optional[uuid.UUID]:
        """The plan the subscription's price belongs to, so a plan change made at the provider applies; the checkout metadata is the fallback."""
        plan = await self._plan_for_price(state.price_id)
        if plan is not None:
            return plan.id
        raw = state.metadata.get(PLAN_KEY)
        if raw:
            try:
                return uuid.UUID(raw)
            except ValueError:
                logger.warning("Provider subscription %s carries a bad plan id", state.provider_subscription_id)
        return None

    async def apply_state(self, state: ProviderSubscriptionState) -> Optional[Subscription]:
        """Make the local row equal to the provider's state, creating it from metadata when new.

        Returns None when the provider's row names no organization this deployment knows.
        """
        existing = await self.subscription_repository.get_by_provider_subscription_id(
            self.provider.name, state.provider_subscription_id
        )
        if existing is None:
            raw_org = state.metadata.get(ORGANIZATION_KEY)
            plan_id = await self._resolve_plan_id(state)
            if not raw_org or plan_id is None:
                return None
            try:
                organization_id = uuid.UUID(raw_org)
            except ValueError:
                return None
            created = Subscription(
                organization_id=organization_id,
                plan_id=plan_id,
                status=state.status,
                source=SubscriptionSource(self.provider.name),
                provider_customer_id=state.provider_customer_id,
                provider_subscription_id=state.provider_subscription_id,
                started_at=state.current_period_start or datetime.now(UTC),
                trial_end=state.trial_end,
                current_period_start=state.current_period_start,
                current_period_end=state.current_period_end,
                cancel_at_period_end=state.cancel_at_period_end,
                canceled_at=state.canceled_at,
                ended_at=state.ended_at,
                synced_at=datetime.now(UTC),
                billing_interval=state.interval,
            )
            saved = await self.subscription_repository.create(created)
            self._pending.append(
                SubscriptionCreatedEvent(
                    aggregate_id=saved.id,
                    data={"organization_id": str(saved.organization_id), "status": saved.status.value},
                )
            )
            return saved

        old_status = existing.status
        plan_id = await self._resolve_plan_id(state)
        if plan_id is not None:
            existing.plan_id = plan_id
        existing.status = state.status
        existing.provider_customer_id = state.provider_customer_id or existing.provider_customer_id
        existing.trial_end = state.trial_end
        existing.current_period_start = state.current_period_start
        existing.current_period_end = state.current_period_end
        existing.cancel_at_period_end = state.cancel_at_period_end
        existing.canceled_at = state.canceled_at
        existing.ended_at = state.ended_at
        existing.synced_at = datetime.now(UTC)
        existing.billing_interval = state.interval or existing.billing_interval
        saved = await self.subscription_repository.update(existing)
        if old_status != saved.status:
            self._pending.append(
                SubscriptionStatusChangedEvent(
                    aggregate_id=saved.id,
                    old_status=old_status.value,
                    new_status=saved.status.value,
                    data={"organization_id": str(saved.organization_id)},
                )
            )
        return saved

    async def _sync_ref(self, subscription_ref: str) -> Optional[Subscription]:
        state = await self.provider.get_subscription(subscription_ref)
        if state is None:
            return None
        return await self.apply_state(state)

    async def _record_transaction(
        self, event: ProviderWebhookEvent, subscription: Optional[Subscription]
    ) -> bool:
        kind_status = TRANSACTION_EVENTS.get(event.event_type)
        if kind_status is None or subscription is None or not event.provider_object_id:
            return False
        kind, status = kind_status
        existing = await self.transaction_repository.get_by_provider_object(
            self.provider.name, event.provider_object_id
        )
        if existing is not None:
            # The same invoice paid after a failed attempt: the row follows the money
            if existing.status != status:
                existing.status = status
                existing.amount_cents = event.amount_cents or existing.amount_cents
                existing.receipt_url = event.receipt_url or existing.receipt_url
                await self.transaction_repository.update(existing)
                self._publish_payment(subscription, event, kind, status)
            return True
        await self.transaction_repository.create(
            BillingTransaction(
                organization_id=subscription.organization_id,
                kind=kind,
                provider=self.provider.name,
                provider_ids={
                    "object": event.provider_object_id,
                    "subscription": subscription.provider_subscription_id or "",
                },
                amount_cents=event.amount_cents or 0,
                currency=event.currency or "usd",
                status=status,
                period_start=event.period_start,
                period_end=event.period_end,
                receipt_url=event.receipt_url,
            )
        )
        self._publish_payment(subscription, event, kind, status)
        return True

    def _publish_payment(
        self, subscription: Subscription, event: ProviderWebhookEvent, kind: TransactionKind, status: str
    ) -> None:
        event_cls = PaymentFailedEvent if status == "failed" else PaymentSucceededEvent
        self._pending.append(
            event_cls(
                aggregate_id=subscription.id,
                data={
                    "organization_id": str(subscription.organization_id),
                    "amount_cents": event.amount_cents or 0,
                    "currency": event.currency or "usd",
                    "kind": kind.value,
                },
            )
        )

    async def _apply_dispute(self, event: ProviderWebhookEvent) -> bool:
        """A dispute on a pack takes its runs back until it is won; every dispute is recorded with its outcome."""
        if event.event_type not in DISPUTE_EVENTS or not event.provider_object_id:
            return False
        credit = (
            await self.credit_repository.get_by_provider_ref(event.payment_ref)
            if self.credit_repository is not None and event.payment_ref
            else None
        )
        if credit is not None:
            organization_id = credit.organization_id
        else:
            subscription = (
                await self.subscription_repository.latest_by_customer(self.provider.name, event.customer_ref)
                if event.customer_ref
                else None
            )
            if subscription is None:
                logger.warning("Dispute %s names no pack or customer this deployment knows", event.provider_object_id)
                return False
            organization_id = subscription.organization_id
        closed = event.event_type == "charge.dispute.closed"
        status = (event.dispute_status or ("open" if not closed else "closed")).lower()
        if credit is not None and self.credit_repository is not None:
            if not closed and credit.revoked_at is None:
                credit.revoked_at = datetime.now(UTC)
                await self.credit_repository.update(credit)
            elif closed and status == "won" and credit.revoked_at is not None:
                credit.revoked_at = None
                await self.credit_repository.update(credit)
        existing = await self.transaction_repository.get_by_provider_object(
            self.provider.name, event.provider_object_id
        )
        if existing is None:
            await self.transaction_repository.create(
                BillingTransaction(
                    organization_id=organization_id,
                    kind=TransactionKind.DISPUTE,
                    provider=self.provider.name,
                    provider_ids={"object": event.provider_object_id, "payment": event.payment_ref or ""},
                    amount_cents=event.amount_cents or 0,
                    currency=event.currency or "usd",
                    status=status,
                )
            )
        elif existing.status != status:
            existing.status = status
            await self.transaction_repository.update(existing)
        return True

    async def _grant_pack(self, event: ProviderWebhookEvent) -> bool:
        """Add a paid one-time run pack to the buyer's run credits and record the charge."""
        if not event.one_time_paid or not event.payment_ref or self.credit_repository is None:
            return False
        if await self.credit_repository.get_by_provider_ref(event.payment_ref) is not None:
            return True
        try:
            organization_id = uuid.UUID(event.metadata.get(ORGANIZATION_KEY, ""))
            plan_id = uuid.UUID(event.metadata.get(PLAN_KEY, ""))
        except ValueError:
            logger.warning("One-time payment %s has no organization or plan", event.payment_ref)
            return False
        plan = await self.plan_repository.get_by_id(plan_id)
        runs = plan.quotas.get(QuotaName.EXECUTIONS_PER_MONTH) if plan and plan.kind is PlanKind.ADDON else None
        if not runs:
            logger.warning("One-time payment %s is for a plan with no runs", event.payment_ref)
            return False
        settings = (
            await self.settings_repository.get() if self.settings_repository else None
        ) or BillingSettings()
        now = datetime.now(UTC)
        months = settings.run_pack_expiry_months
        credit = await self.credit_repository.create(
            RunCredit(
                organization_id=organization_id,
                kind=RunCreditKind.PACK,
                runs=runs,
                plan_id=plan_id,
                provider_ref=event.payment_ref,
                expires_at=add_months(now, months) if months else None,
            )
        )
        if not await self.transaction_repository.exists(self.provider.name, event.payment_ref):
            await self.transaction_repository.create(
                BillingTransaction(
                    organization_id=organization_id,
                    kind=TransactionKind.CHARGE,
                    provider=self.provider.name,
                    provider_ids={"object": event.payment_ref},
                    amount_cents=event.amount_cents or 0,
                    currency=event.currency or "usd",
                    status="succeeded",
                    reason=plan.name if plan else None,
                )
            )
        self._pending.append(
            PaymentSucceededEvent(
                aggregate_id=credit.id,
                data={
                    "organization_id": str(organization_id),
                    "amount_cents": event.amount_cents or 0,
                    "currency": event.currency or "usd",
                    "kind": TransactionKind.CHARGE.value,
                },
            )
        )
        return True

    async def _refund_pack(self, event: ProviderWebhookEvent) -> bool:
        """Record a refund of a run pack; a full refund takes back its unused runs."""
        if event.event_type != "charge.refunded" or not event.payment_ref or self.credit_repository is None:
            return False
        credit = await self.credit_repository.get_by_provider_ref(event.payment_ref)
        if credit is None:
            return False
        if event.refunded_in_full and credit.revoked_at is None:
            credit.revoked_at = datetime.now(UTC)
            await self.credit_repository.update(credit)
        refund_ref = event.provider_object_id or event.payment_ref
        if not await self.transaction_repository.exists(self.provider.name, refund_ref):
            await self.transaction_repository.create(
                BillingTransaction(
                    organization_id=credit.organization_id,
                    kind=TransactionKind.REFUND,
                    provider=self.provider.name,
                    provider_ids={"object": refund_ref, "payment": event.payment_ref},
                    amount_cents=event.amount_cents or 0,
                    currency=event.currency or "usd",
                    status="succeeded",
                    receipt_url=event.receipt_url,
                )
            )
        return True

    async def _apply(
        self, event: ProviderWebhookEvent
    ) -> tuple[ProviderEventStatus, Optional[uuid.UUID], Optional[str]]:
        """Apply one reduced delivery: its ledger status, the subscription it touched and a safe error."""
        status = ProviderEventStatus.IGNORED
        subscription_id: Optional[uuid.UUID] = None
        error: Optional[str] = None
        try:
            subscription: Optional[Subscription] = None
            if event.subscription_ref:
                subscription = await self._sync_ref(event.subscription_ref)
                if subscription is None:
                    status = ProviderEventStatus.UNLINKED
                else:
                    status = ProviderEventStatus.APPLIED
                    subscription_id = subscription.id
            if await self._record_transaction(event, subscription):
                status = ProviderEventStatus.APPLIED
            if await self._grant_pack(event) or await self._refund_pack(event) or await self._apply_dispute(event):
                status = ProviderEventStatus.APPLIED
        except Exception as e:
            status = ProviderEventStatus.FAILED
            error = safe_error_message(e)
            logger.exception("Billing webhook %s failed", event.event_id)
        return status, subscription_id, error

    async def _retryable(self, event_id: str) -> bool:
        """A redelivery is applied again when the stored delivery failed or never finished."""
        stored = await self.event_repository.get(self.provider.name, event_id)
        return stored is not None and stored.status in RETRY_STATUSES

    async def handle_webhook(self, payload: bytes, signature: Optional[str]) -> str:
        """Verify, ledger, then apply the delivery. Returns the ledger status."""
        event = self.provider.verify_webhook(payload, signature)
        fresh = await self.event_repository.record(
            ProviderEvent(
                provider=self.provider.name,
                event_id=event.event_id,
                event_type=event.event_type,
                payload=event.payload,
            )
        )
        if not fresh and not await self._retryable(event.event_id):
            return "duplicate"
        status, subscription_id, error = await self._apply(event)
        await self.event_repository.mark(
            self.provider.name, event.event_id, status, error=error, subscription_id=subscription_id
        )
        return status.value

    async def _apply_provider_states(
        self, states: List[ProviderSubscriptionState]
    ) -> tuple[int, set[str]]:
        """Apply the provider's subscriptions, creating any this deployment missed; (touched, ids seen)."""
        touched = 0
        seen: set[str] = set()
        for state in states:
            seen.add(state.provider_subscription_id)
            if await self.apply_state(state) is not None:
                touched += 1
        return touched, seen

    async def reconcile_organization(self, organization_id: uuid.UUID) -> int:
        """Converge one organization's subscriptions to the provider's state, including any it missed."""
        customers = {
            s.provider_customer_id
            for s in await self.subscription_repository.list_granting_for_organization(organization_id)
            if s.provider_customer_id
        }
        mine = [
            state
            for state in await self.provider.list_subscriptions()
            if state.metadata.get(ORGANIZATION_KEY) == str(organization_id)
            or state.provider_customer_id in customers
        ]
        touched, seen = await self._apply_provider_states(mine)
        for local in await self.subscription_repository.list_open(self.provider.name):
            ref = local.provider_subscription_id
            if local.organization_id != organization_id or not ref or ref in seen:
                continue
            if await self._sync_ref(ref) is not None:
                touched += 1
        return touched

    async def reconcile(self) -> int:
        """Converge every subscription, every unlinked delivery and every failed delivery to the provider's state."""
        touched, seen = await self._apply_provider_states(await self.provider.list_subscriptions())
        for local in await self.subscription_repository.list_open(self.provider.name):
            ref = local.provider_subscription_id
            if not ref or ref in seen:
                continue
            if await self._sync_ref(ref) is not None:
                touched += 1
        for pending in await self.event_repository.list_unlinked(self.provider.name):
            ref = pending.payload.get("subscription") or pending.payload.get("id")
            if not isinstance(ref, str):
                continue
            subscription = await self._sync_ref(ref)
            if subscription is not None:
                await self.event_repository.mark(
                    self.provider.name,
                    pending.event_id,
                    ProviderEventStatus.APPLIED,
                    subscription_id=subscription.id,
                )
                touched += 1
        for failed in await self.event_repository.list_failed(self.provider.name):
            event = self.provider.reduce_event(failed.event_id, failed.event_type, failed.payload)
            status, subscription_id, error = await self._apply(event)
            await self.event_repository.mark(
                self.provider.name, failed.event_id, status, error=error, subscription_id=subscription_id
            )
            if status is not ProviderEventStatus.FAILED:
                touched += 1
        return touched
