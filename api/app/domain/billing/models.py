# api/app/domain/billing/models.py

"""Billing domain: the deployment's billing settings, quota plans, subscriptions, per-org quota rows and usage."""

import calendar
import uuid
from datetime import UTC, datetime, timedelta
from enum import Enum
from typing import Any, Dict, Literal, Optional, Tuple, Union

from pydantic import BaseModel, Field

from app.domain.common.base_entity import AggregateRoot, Entity


class PlanKind(str, Enum):
    PLAN = "plan"
    ADDON = "addon"


class BillingInterval(str, Enum):
    MONTHLY = "monthly"
    YEARLY = "yearly"
    ONE_TIME = "one_time"


class SubscriptionStatus(str, Enum):
    INCOMPLETE = "incomplete"
    TRIALING = "trialing"
    ACTIVE = "active"
    PAST_DUE = "past_due"
    UNPAID = "unpaid"
    CANCELED = "canceled"


# Money in and money out, for revenue totals.
REVENUE_KINDS = ("charge", "manual")
REVERSAL_KINDS = ("refund", "dispute")

# Statuses under which a plan's quotas apply.
GRANTING_STATUSES = frozenset({SubscriptionStatus.TRIALING, SubscriptionStatus.ACTIVE, SubscriptionStatus.PAST_DUE})

# Statuses of a paid-for subscription that lock the organization at once.
LAPSED_STATUSES = frozenset({SubscriptionStatus.CANCELED, SubscriptionStatus.UNPAID})


class RunRollover(str, Enum):
    RESET = "reset"
    ROLLOVER = "rollover"


class RunCreditKind(str, Enum):
    PACK = "pack"
    ROLLOVER = "rollover"


class SubscriptionSource(str, Enum):
    STRIPE = "stripe"
    MANUAL = "manual"


class QuotaName(str, Enum):
    USERS = "users"
    WORKFLOWS = "workflows"
    EXECUTIONS_PER_MONTH = "executions_per_month"
    STORAGE_MB = "storage_mb"
    PROVIDERS = "providers"


# Quotas that block at the cap; the rest warn, then block after one grace window.
HARD_QUOTAS = frozenset({QuotaName.USERS, QuotaName.PROVIDERS, QuotaName.STORAGE_MB})
SOFT_QUOTAS = frozenset({QuotaName.WORKFLOWS})

# The platform's own organization, never governed by billing
SYSTEM_ORG_SLUG = "system"

EXECUTIONS_METRIC = "executions"


QUOTA_FIELDS = {
    QuotaName.USERS: "max_users",
    QuotaName.WORKFLOWS: "max_workflows",
    QuotaName.EXECUTIONS_PER_MONTH: "max_executions_per_month",
    QuotaName.STORAGE_MB: "max_storage_mb",
    QuotaName.PROVIDERS: "max_providers",
}


class PlanQuotas(BaseModel):
    """Per-plan limits; None means unlimited."""

    max_users: Optional[int] = None
    max_workflows: Optional[int] = None
    max_executions_per_month: Optional[int] = None
    max_storage_mb: Optional[int] = None
    max_providers: Optional[int] = None

    def get(self, quota: QuotaName) -> Optional[int]:
        return getattr(self, QUOTA_FIELDS[quota])

    def as_dict(self) -> Dict[str, Optional[int]]:
        return {q.value: self.get(q) for q in QuotaName}


class BillingSettings(AggregateRoot):
    """The deployment's one billing configuration; billing is off until enabled is set."""

    enabled: bool = False
    enabled_at: Optional[datetime] = None
    quota_grace_hours: int = 72
    access_grace_days: int = 7
    pricing_banner_title: Optional[str] = None
    pricing_banner_text: Optional[str] = None
    usage_name: Optional[str] = None
    usage_name_plural: Optional[str] = None
    run_rollover: RunRollover = RunRollover.RESET
    run_rollover_cap: Optional[int] = None
    run_pack_expiry_months: Optional[int] = 12
    portal_configuration_id: Optional[str] = None
    updated_by: Optional[uuid.UUID] = None


class BillingPlan(AggregateRoot):
    """A plan or add-on pack the super-admin sells; a plan is a bundle of quotas.

    A $0 base plan is the free plan. Its trial_days is how long an organization is free,
    counted from the organization's creation, or None for no end. A paid plan's trial_days
    is the provider trial on checkout, None for none.
    """

    name: str
    slug: str
    kind: PlanKind = PlanKind.PLAN
    description: Optional[str] = None
    price_cents: int = 0
    currency: str = "usd"
    interval: BillingInterval = BillingInterval.MONTHLY
    quotas: PlanQuotas = Field(default_factory=PlanQuotas)
    is_active: bool = True
    trial_days: Optional[int] = None
    sort_order: int = 0
    provider_product_id: Optional[str] = None
    provider_price_id: Optional[str] = None
    annual_price_cents: Optional[int] = None
    provider_annual_price_id: Optional[str] = None
    color: Optional[str] = None
    color_text: Optional[str] = None
    color_button: Optional[str] = None
    color_button_text: Optional[str] = None
    highlight: Optional[str] = None
    plan_metadata: Dict[str, Any] = Field(default_factory=dict)

    @property
    def is_free(self) -> bool:
        return self.price_cents == 0

    @property
    def is_free_plan(self) -> bool:
        """True for a $0 base plan, the plan organizations without a paid one fall back to."""
        return self.kind is PlanKind.PLAN and self.is_free

    def free_until(self, created_at: Optional[datetime]) -> Optional[datetime]:
        """When an organization created at created_at stops being free on this plan; None for no end."""
        if not self.trial_days:
            return None
        return (created_at or datetime.now(UTC)) + timedelta(days=self.trial_days)

    def free_open(self, created_at: Optional[datetime], now: datetime) -> bool:
        """True while an organization created at created_at is free on this plan."""
        until = self.free_until(created_at)
        return until is None or now < until

    @property
    def offers_annual(self) -> bool:
        """True when a paid monthly plan also sells a yearly price."""
        return (
            self.kind is PlanKind.PLAN
            and self.interval is BillingInterval.MONTHLY
            and self.price_cents > 0
            and bool(self.annual_price_cents)
        )


class Subscription(AggregateRoot):
    """An organization's subscription to a plan; started_at is the billing anchor."""

    organization_id: uuid.UUID
    plan_id: uuid.UUID
    status: SubscriptionStatus = SubscriptionStatus.INCOMPLETE
    source: SubscriptionSource = SubscriptionSource.STRIPE
    provider_customer_id: Optional[str] = None
    provider_subscription_id: Optional[str] = None
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    trial_end: Optional[datetime] = None
    current_period_start: Optional[datetime] = None
    current_period_end: Optional[datetime] = None
    cancel_at_period_end: bool = False
    canceled_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    synced_at: Optional[datetime] = None
    billing_interval: Optional[BillingInterval] = None

    def grants_quotas(self) -> bool:
        """True while the plan's quotas apply: trialing, active, or in the past-due dunning window."""
        return self.status in GRANTING_STATUSES

    def lapsed(self) -> bool:
        """True when a provider subscription is canceled or unpaid; a manual one ends into the access grace."""
        return self.source is not SubscriptionSource.MANUAL and self.status in LAPSED_STATUSES


class RunCredit(AggregateRoot):
    """Runs an organization holds beyond its plan's monthly runs: a bought pack or runs carried over."""

    organization_id: uuid.UUID
    kind: RunCreditKind
    runs: int
    used: int = 0
    expires_at: Optional[datetime] = None
    window_start: Optional[datetime] = None
    plan_id: Optional[uuid.UUID] = None
    provider_ref: Optional[str] = None
    revoked_at: Optional[datetime] = None

    @property
    def remaining(self) -> int:
        return 0 if self.revoked_at else max(0, self.runs - self.used)

    def usable(self, now: datetime) -> bool:
        """True while it has runs left, is not revoked and has not expired."""
        return self.remaining > 0 and (self.expires_at is None or self.expires_at > now)


def add_months(moment: datetime, months: int) -> datetime:
    """The same day and time `months` later, clamped to the month's last day."""
    month_index = moment.month - 1 + months
    year, month = moment.year + month_index // 12, month_index % 12 + 1
    day = min(moment.day, calendar.monthrange(year, month)[1])
    return moment.replace(year=year, month=month, day=day)


class OrganizationQuota(AggregateRoot):
    """Per-org quota overrides and soft-quota grace windows; one row per organization."""

    organization_id: uuid.UUID
    overrides: Dict[str, Optional[int]] = Field(default_factory=dict)
    grace_until: Dict[str, datetime] = Field(default_factory=dict)
    access_grace_until: Optional[datetime] = None
    reason: Optional[str] = None
    updated_by: Optional[uuid.UUID] = None

    def override_for(self, quota: QuotaName) -> Tuple[bool, Optional[int]]:
        """(has_override, value); value None with has_override means unlimited."""
        if quota.value in self.overrides:
            return True, self.overrides[quota.value]
        return False, None

    def grace_for(self, quota: QuotaName) -> Optional[datetime]:
        return self.grace_until.get(quota.value)

    def start_grace(self, quota: QuotaName, until: datetime) -> None:
        self.grace_until = {**self.grace_until, quota.value: until}

    def clear_grace(self, quota: QuotaName) -> None:
        self.grace_until = {k: v for k, v in self.grace_until.items() if k != quota.value}


class QuotaOverrideRecord(Entity):
    """Audit row for one super-admin quota change."""

    organization_id: uuid.UUID
    quota: QuotaName
    old_value: Optional[int] = None
    new_value: Optional[int] = None
    reason: Optional[str] = None
    actor_id: Optional[uuid.UUID] = None


class UsageRecord(Entity):
    """One counted unit of a metered quota, unique per org, metric and instance."""

    organization_id: uuid.UUID
    metric: str = EXECUTIONS_METRIC
    instance_id: uuid.UUID
    quantity: int = 1
    window_start: datetime
    recorded_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class EffectiveQuotas(BaseModel):
    """What applies to one organization right now: limits by quota name and the window anchor."""

    limits: Dict[QuotaName, Optional[int]]
    anchor: datetime
    plan_id: Optional[uuid.UUID] = None
    subscription_id: Optional[uuid.UUID] = None

    def limit(self, quota: QuotaName) -> Optional[int]:
        return self.limits.get(quota)


def _clamp_day(year: int, month: int, day: int) -> datetime:
    last = calendar.monthrange(year, month)[1]
    return datetime(year, month, min(day, last), tzinfo=UTC)


def anniversary_window(anchor: datetime, now: datetime) -> Tuple[datetime, datetime]:
    """The monthly window containing now, opening on the anchor's day of month."""
    anchor = anchor.astimezone(UTC)
    now = now.astimezone(UTC)
    start = _clamp_day(now.year, now.month, anchor.day)
    if start > now:
        year, month = (now.year - 1, 12) if now.month == 1 else (now.year, now.month - 1)
        start = _clamp_day(year, month, anchor.day)
    year, month = (start.year + 1, 1) if start.month == 12 else (start.year, start.month + 1)
    end = _clamp_day(year, month, anchor.day)
    return start, end


class ProviderEventStatus(str, Enum):
    RECEIVED = "received"
    APPLIED = "applied"
    IGNORED = "ignored"
    UNLINKED = "unlinked"
    FAILED = "failed"


class ProviderEvent(Entity):
    """One webhook delivery from a payment provider, keyed by the provider's event id."""

    provider: str
    event_id: str
    event_type: str
    payload: Dict[str, Any] = Field(default_factory=dict)
    status: ProviderEventStatus = ProviderEventStatus.RECEIVED
    error: Optional[str] = None
    subscription_id: Optional[uuid.UUID] = None
    received_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    processed_at: Optional[datetime] = None


class TransactionKind(str, Enum):
    CHARGE = "charge"
    REFUND = "refund"
    DISPUTE = "dispute"
    GRANT = "grant"
    ADJUSTMENT = "adjustment"
    MANUAL = "manual"


class BillingTransaction(Entity):
    """One money or access event for an organization, provider-neutral and kept across providers."""

    organization_id: uuid.UUID
    kind: TransactionKind
    provider: str = "manual"
    provider_ids: Dict[str, str] = Field(default_factory=dict)
    amount_cents: int = 0
    currency: str = "usd"
    status: str = "succeeded"
    period_start: Optional[datetime] = None
    period_end: Optional[datetime] = None
    receipt_url: Optional[str] = None
    reason: Optional[str] = None
    actor_id: Optional[uuid.UUID] = None
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ProviderSubscriptionState(BaseModel):
    """A provider's current view of one subscription, normalized."""

    provider_subscription_id: str
    provider_customer_id: Optional[str] = None
    status: SubscriptionStatus
    price_id: Optional[str] = None
    interval: Optional[BillingInterval] = None
    trial_end: Optional[datetime] = None
    current_period_start: Optional[datetime] = None
    current_period_end: Optional[datetime] = None
    cancel_at_period_end: bool = False
    canceled_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    metadata: Dict[str, str] = Field(default_factory=dict)


class ProviderWebhookEvent(BaseModel):
    """A verified webhook delivery, reduced to what the sync needs."""

    event_id: str
    event_type: str
    payload: Dict[str, Any] = Field(default_factory=dict)
    subscription_ref: Optional[str] = None
    customer_ref: Optional[str] = None
    amount_cents: Optional[int] = None
    currency: Optional[str] = None
    receipt_url: Optional[str] = None
    provider_object_id: Optional[str] = None
    period_start: Optional[datetime] = None
    period_end: Optional[datetime] = None
    one_time_paid: bool = False
    metadata: Dict[str, str] = Field(default_factory=dict)
    payment_ref: Optional[str] = None
    refunded_in_full: bool = False
    dispute_status: Optional[str] = None


class AccessState(str, Enum):
    OPEN = "open"
    GRACE = "grace"
    LOCKED = "locked"


class AccessDecision(BaseModel):
    """Whether an organization may use the product right now, and until when a grace runs."""

    state: AccessState
    grace_until: Optional[datetime] = None
    reason: str = ""


OpenSubscriptionSort = Literal["organization", "plan", "status", "started_at", "current_period_end"]


class OpenSubscriptionQuery(BaseModel):
    """One page of the subscriptions that have not ended, filtered and sorted."""

    search: Optional[str] = None
    status: Optional[Union[SubscriptionStatus, Literal["inactive"]]] = None
    plan_id: Optional[uuid.UUID] = None
    sort_by: OpenSubscriptionSort = "organization"
    descending: bool = False
    skip: int = 0
    limit: int = 25


class OpenSubscriptionRow(BaseModel):
    """A subscription that has not ended, with its organization's name."""

    subscription: Subscription
    organization_name: str
