# api/app/presentation/api/models/billing.py

"""Request and response models for the billing and quota endpoints."""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Self

from pydantic import BaseModel, Field

from app.domain.billing.models import (
    BillingInterval,
    BillingPlan,
    BillingSettings,
    BillingTransaction,
    OpenSubscriptionRow,
    OrganizationQuota,
    PlanKind,
    PlanQuotas,
    QuotaName,
    QuotaOverrideRecord,
    RunCredit,
    RunCreditKind,
    RunRollover,
    Subscription,
)


COLOR_PATTERN = r"^(#[0-9a-fA-F]{6})?$"


class BillingSettingsResponse(BaseModel):
    enabled: bool
    free_plan_enabled: bool
    trials_enabled: bool
    trial_days: int
    quota_grace_hours: int
    access_grace_days: int
    pricing_banner_title: Optional[str]
    pricing_banner_text: Optional[str]
    usage_name: Optional[str]
    usage_name_plural: Optional[str]
    run_rollover: RunRollover
    run_rollover_cap: Optional[int]
    run_pack_expiry_months: Optional[int]
    stripe_configured: bool

    @classmethod
    def from_domain(cls, s: BillingSettings, stripe_configured: bool) -> "BillingSettingsResponse":
        return cls(
            enabled=s.enabled,
            free_plan_enabled=s.free_plan_enabled,
            trials_enabled=s.trials_enabled,
            trial_days=s.trial_days,
            quota_grace_hours=s.quota_grace_hours,
            access_grace_days=s.access_grace_days,
            pricing_banner_title=s.pricing_banner_title,
            pricing_banner_text=s.pricing_banner_text,
            usage_name=s.usage_name,
            usage_name_plural=s.usage_name_plural,
            run_rollover=s.run_rollover,
            run_rollover_cap=s.run_rollover_cap,
            run_pack_expiry_months=s.run_pack_expiry_months,
            stripe_configured=stripe_configured,
        )


class BillingSettingsUpdate(BaseModel):
    enabled: Optional[bool] = None
    free_plan_enabled: Optional[bool] = None
    trials_enabled: Optional[bool] = None
    trial_days: Optional[int] = Field(None, ge=0, le=365)
    quota_grace_hours: Optional[int] = Field(None, ge=0, le=24 * 30)
    access_grace_days: Optional[int] = Field(None, ge=0, le=365)
    pricing_banner_title: Optional[str] = Field(None, max_length=120)
    pricing_banner_text: Optional[str] = Field(None, max_length=500)
    usage_name: Optional[str] = Field(None, max_length=40)
    usage_name_plural: Optional[str] = Field(None, max_length=40)
    run_rollover: Optional[RunRollover] = None
    run_rollover_cap: Optional[int] = Field(None, ge=0, le=10_000_000, description="0 means no cap")
    run_pack_expiry_months: Optional[int] = Field(None, ge=0, le=120, description="0 means packs never expire")


class PlanResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    kind: PlanKind
    description: Optional[str]
    price_cents: int
    annual_price_cents: Optional[int]
    currency: str
    interval: BillingInterval
    quotas: PlanQuotas
    is_active: bool
    is_default: bool
    sort_order: int
    synced: bool
    annual_available: bool
    color: Optional[str]
    color_text: Optional[str] = None
    color_button: Optional[str] = None
    color_button_text: Optional[str] = None
    highlight: Optional[str] = None
    subscribers: Optional[int] = None
    metadata: Dict[str, Any]

    @classmethod
    def from_domain(cls, p: BillingPlan, subscribers: Optional[int] = None) -> Self:
        return cls(
            id=p.id,
            name=p.name,
            slug=p.slug,
            kind=p.kind,
            description=p.description,
            price_cents=p.price_cents,
            annual_price_cents=p.annual_price_cents if p.offers_annual else None,
            currency=p.currency,
            interval=p.interval,
            quotas=p.quotas,
            is_active=p.is_active,
            is_default=p.is_default,
            sort_order=p.sort_order,
            synced=bool(p.provider_price_id),
            annual_available=p.offers_annual and bool(p.provider_annual_price_id),
            color=p.color,
            color_text=p.color_text,
            color_button=p.color_button,
            color_button_text=p.color_button_text,
            highlight=p.highlight,
            subscribers=subscribers,
            metadata=p.plan_metadata,
        )


class PlanCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    slug: str = Field(..., min_length=1, max_length=255, pattern=r"^[a-z0-9][a-z0-9-]*$")
    kind: PlanKind = PlanKind.PLAN
    description: Optional[str] = Field(None, max_length=2000)
    price_cents: int = Field(0, ge=0)
    annual_price_cents: Optional[int] = Field(None, ge=0)
    color: Optional[str] = Field(None, pattern=COLOR_PATTERN)
    color_text: Optional[str] = Field(None, pattern=COLOR_PATTERN)
    color_button: Optional[str] = Field(None, pattern=COLOR_PATTERN)
    color_button_text: Optional[str] = Field(None, pattern=COLOR_PATTERN)
    highlight: Optional[str] = Field(None, max_length=40, description="A ribbon on the pricing card, like Most popular")
    currency: str = Field("usd", min_length=3, max_length=8)
    interval: BillingInterval = BillingInterval.MONTHLY
    quotas: PlanQuotas = Field(default_factory=PlanQuotas)
    is_active: bool = True
    is_default: bool = False
    sort_order: int = 0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class PlanUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=2000)
    price_cents: Optional[int] = Field(None, ge=0)
    annual_price_cents: Optional[int] = Field(None, ge=0)
    color: Optional[str] = Field(None, pattern=COLOR_PATTERN)
    color_text: Optional[str] = Field(None, pattern=COLOR_PATTERN)
    color_button: Optional[str] = Field(None, pattern=COLOR_PATTERN)
    color_button_text: Optional[str] = Field(None, pattern=COLOR_PATTERN)
    highlight: Optional[str] = Field(None, max_length=40, description="Empty removes the ribbon")
    currency: Optional[str] = Field(None, min_length=3, max_length=8)
    quotas: Optional[PlanQuotas] = None
    is_active: Optional[bool] = None
    is_default: Optional[bool] = None
    sort_order: Optional[int] = None
    metadata: Optional[Dict[str, Any]] = None


class SubscriptionResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    plan_id: uuid.UUID
    status: str
    source: str
    started_at: datetime
    trial_end: Optional[datetime]
    current_period_start: Optional[datetime]
    current_period_end: Optional[datetime]
    cancel_at_period_end: bool
    canceled_at: Optional[datetime]
    ended_at: Optional[datetime]
    synced_at: Optional[datetime]
    billing_interval: Optional[BillingInterval]
    portal_available: bool

    @classmethod
    def from_domain(cls, s: Subscription) -> "SubscriptionResponse":
        return cls(
            id=s.id,
            organization_id=s.organization_id,
            plan_id=s.plan_id,
            status=s.status.value,
            source=s.source.value,
            started_at=s.started_at,
            trial_end=s.trial_end,
            current_period_start=s.current_period_start,
            current_period_end=s.current_period_end,
            cancel_at_period_end=s.cancel_at_period_end,
            canceled_at=s.canceled_at,
            ended_at=s.ended_at,
            synced_at=s.synced_at,
            billing_interval=s.billing_interval,
            portal_available=bool(s.provider_customer_id),
        )


class OpenSubscriptionResponse(SubscriptionResponse):
    organization_name: str

    @classmethod
    def from_row(cls, row: OpenSubscriptionRow) -> "OpenSubscriptionResponse":
        return cls(
            **SubscriptionResponse.from_domain(row.subscription).model_dump(),
            organization_name=row.organization_name,
        )


class BillingSummaryResponse(BaseModel):
    enabled: bool
    revenue_30d: Dict[str, int] = Field(description="Net cents by currency over the last 30 days")
    active: int
    trialing: int
    past_due: int
    inactive: int = Field(description="Open subscriptions that grant no quotas: incomplete, unpaid, canceled")


class OpenSubscriptionListResponse(BaseModel):
    items: List[OpenSubscriptionResponse]
    total: int
    skip: int
    limit: int


class TransactionResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    kind: str
    provider: str
    amount_cents: int
    currency: str
    status: str
    period_start: Optional[datetime]
    period_end: Optional[datetime]
    receipt_url: Optional[str]
    reason: Optional[str]
    occurred_at: datetime

    @classmethod
    def from_domain(cls, t: BillingTransaction) -> "TransactionResponse":
        return cls(
            id=t.id,
            organization_id=t.organization_id,
            kind=t.kind.value,
            provider=t.provider,
            amount_cents=t.amount_cents,
            currency=t.currency,
            status=t.status,
            period_start=t.period_start,
            period_end=t.period_end,
            receipt_url=t.receipt_url,
            reason=t.reason,
            occurred_at=t.occurred_at,
        )


class ManualSubscriptionRequest(BaseModel):
    plan_id: uuid.UUID
    reason: str = Field(..., min_length=1, max_length=500)
    started_at: Optional[datetime] = None
    until: Optional[datetime] = None


class GrantRequest(BaseModel):
    plan_id: uuid.UUID
    until: datetime
    reason: str = Field(..., min_length=1, max_length=500)


class ReasonRequest(BaseModel):
    reason: str = Field(..., min_length=1, max_length=500)


class QuotaOverrideRequest(BaseModel):
    quota: QuotaName
    value: Optional[int] = Field(None, ge=0, description="None means unlimited")
    reason: str = Field(..., min_length=1, max_length=500)


class OrganizationQuotaResponse(BaseModel):
    organization_id: uuid.UUID
    overrides: Dict[str, Optional[int]]
    grace_until: Dict[str, datetime]
    reason: Optional[str]

    @classmethod
    def from_domain(cls, q: OrganizationQuota) -> "OrganizationQuotaResponse":
        return cls(
            organization_id=q.organization_id,
            overrides=q.overrides,
            grace_until=q.grace_until,
            reason=q.reason,
        )


class QuotaOverrideRecordResponse(BaseModel):
    id: uuid.UUID
    quota: str
    old_value: Optional[int]
    new_value: Optional[int]
    reason: Optional[str]
    actor_id: Optional[uuid.UUID]
    created_at: Optional[datetime]

    @classmethod
    def from_domain(cls, r: QuotaOverrideRecord) -> "QuotaOverrideRecordResponse":
        return cls(
            id=r.id,
            quota=r.quota.value,
            old_value=r.old_value,
            new_value=r.new_value,
            reason=r.reason,
            actor_id=r.actor_id,
            created_at=r.created_at,
        )


class QuotaUsageResponse(BaseModel):
    quota: str
    limit: Optional[int]
    used: int
    grace_until: Optional[datetime]
    overridden: bool = False


class AccessResponse(BaseModel):
    state: str
    grace_until: Optional[datetime]
    reason: str


class RunCreditResponse(BaseModel):
    kind: RunCreditKind
    runs: int
    remaining: int
    expires_at: Optional[datetime]

    @classmethod
    def from_domain(cls, c: RunCredit) -> "RunCreditResponse":
        return cls(kind=c.kind, runs=c.runs, remaining=c.remaining, expires_at=c.expires_at)


class AccountOverviewResponse(BaseModel):
    billing_enabled: bool
    free_plan_enabled: bool
    trials_enabled: bool
    trial_days: int
    usage_name: Optional[str] = None
    usage_name_plural: Optional[str] = None
    subscription: Optional[SubscriptionResponse]
    plan: Optional[PlanResponse]
    addons: List[SubscriptionResponse]
    quotas: List[QuotaUsageResponse]
    run_credits: List[RunCreditResponse] = []
    window_start: Optional[datetime]
    window_end: Optional[datetime]
    portal_available: bool
    access: AccessResponse


class CheckoutRequest(BaseModel):
    plan_id: uuid.UUID
    annual: bool = False


class UrlResponse(BaseModel):
    url: str


class UsageResetResponse(BaseModel):
    removed: int


class PublicPlanResponse(PlanResponse):
    """A plan as customers see it: the operator's metadata stays inside."""

    metadata: Dict[str, Any] = Field(default_factory=dict, exclude=True)


class PublicPlansResponse(BaseModel):
    billing_enabled: bool
    free_plan_enabled: bool
    trials_enabled: bool
    trial_days: int
    banner_title: Optional[str] = None
    banner_text: Optional[str] = None
    usage_name: Optional[str] = None
    usage_name_plural: Optional[str] = None
    plans: List[PublicPlanResponse]
