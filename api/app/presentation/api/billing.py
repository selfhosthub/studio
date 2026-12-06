# api/app/presentation/api/billing.py

"""Billing: the super-admin's settings, plans and grants, and an organization's own account."""

import uuid
from typing import Any, Dict, List, Literal, Optional, Union

from fastapi import APIRouter, Depends, Query, status

from app.application.services.audit_service import AuditService
from app.application.services.billing_account_service import AccountOverview, BillingAccountService
from app.application.services.billing_admin_service import BillingAdminService
from app.application.services.billing_sync_service import BillingSyncService
from app.domain.audit.models import AuditAction, ResourceType
from app.domain.billing.models import GRANTING_STATUSES, BillingPlan, OpenSubscriptionQuery, OpenSubscriptionSort, SubscriptionStatus
from app.domain.common.exceptions import BusinessRuleViolation
from app.presentation.api.billing_audit import audit_billing
from app.presentation.api.dependencies import (
    get_audit_service,
    get_billing_account_service,
    get_billing_admin_service,
    get_billing_sync_service,
    get_billing_sync_service_bypass,
    require_admin,
    require_super_admin,
)
from app.presentation.api.models.billing import (
    AccessResponse,
    AccountOverviewResponse,
    BillingSettingsResponse,
    BillingSettingsUpdate,
    CheckoutRequest,
    GrantRequest,
    ManualSubscriptionRequest,
    BillingSummaryResponse,
    OpenSubscriptionListResponse,
    OpenSubscriptionResponse,
    PlanCreate,
    PlanResponse,
    PublicPlanResponse,
    PlanUpdate,
    QuotaUsageResponse,
    ReasonRequest,
    RunCreditResponse,
    SubscriptionResponse,
    TransactionResponse,
    UrlResponse,
)

router = APIRouter(tags=["Billing"])


def _actor(user: Dict[str, Any]) -> uuid.UUID:
    return uuid.UUID(str(user["id"]))


def _configured(sync: Optional[BillingSyncService]) -> BillingSyncService:
    if sync is None:
        raise BusinessRuleViolation(
            "Stripe is not configured on this deployment", code="BILLING_PROVIDER_UNCONFIGURED"
        )
    return sync


# -- super-admin --


@router.get("/settings", response_model=BillingSettingsResponse)
async def get_billing_settings(
    user: Dict[str, Any] = Depends(require_super_admin),
    service: BillingAdminService = Depends(get_billing_admin_service),
) -> BillingSettingsResponse:
    return BillingSettingsResponse.from_domain(
        await service.get_settings(), service.stripe_configured
    )


@router.patch("/settings", response_model=BillingSettingsResponse)
async def update_billing_settings(
    body: BillingSettingsUpdate,
    user: Dict[str, Any] = Depends(require_super_admin),
    service: BillingAdminService = Depends(get_billing_admin_service),
    audit: AuditService = Depends(get_audit_service),
) -> BillingSettingsResponse:
    """Enabling needs the three Stripe settings in the environment."""
    saved = await service.update_settings(
        _actor(user),
        enabled=body.enabled,
        free_plan_enabled=body.free_plan_enabled,
        trials_enabled=body.trials_enabled,
        trial_days=body.trial_days,
        quota_grace_hours=body.quota_grace_hours,
        access_grace_days=body.access_grace_days,
        pricing_banner_title=body.pricing_banner_title,
        pricing_banner_text=body.pricing_banner_text,
        usage_name=body.usage_name,
        usage_name_plural=body.usage_name_plural,
        run_rollover=body.run_rollover,
        run_rollover_cap=body.run_rollover_cap,
        run_pack_expiry_months=body.run_pack_expiry_months,
    )
    await audit_billing(
        audit, user, AuditAction.UPDATE, ResourceType.BILLING_SETTINGS,
        resource_name="Billing settings", changes=body.model_dump(exclude_unset=True),
    )
    return BillingSettingsResponse.from_domain(saved, service.stripe_configured)


@router.get("/plans", response_model=List[PlanResponse])
async def list_plans(
    active_only: bool = Query(False),
    user: Dict[str, Any] = Depends(require_super_admin),
    service: BillingAdminService = Depends(get_billing_admin_service),
) -> List[PlanResponse]:
    counts = await service.plan_subscriber_counts()
    return [
        PlanResponse.from_domain(p, subscribers=counts.get(p.id, 0))
        for p in await service.list_plans(active_only)
    ]


@router.post("/plans", response_model=PlanResponse, status_code=status.HTTP_201_CREATED)
async def create_plan(
    body: PlanCreate,
    user: Dict[str, Any] = Depends(require_super_admin),
    service: BillingAdminService = Depends(get_billing_admin_service),
    audit: AuditService = Depends(get_audit_service),
) -> PlanResponse:
    """A priced plan is pushed to the provider as a product and price when one is configured."""
    plan = BillingPlan(
        name=body.name,
        slug=body.slug,
        kind=body.kind,
        description=body.description,
        price_cents=body.price_cents,
        annual_price_cents=body.annual_price_cents,
        color=body.color,
        color_text=body.color_text,
        color_button=body.color_button,
        color_button_text=body.color_button_text,
        highlight=body.highlight,
        currency=body.currency,
        interval=body.interval,
        quotas=body.quotas,
        is_active=body.is_active,
        is_default=body.is_default,
        sort_order=body.sort_order,
        plan_metadata=body.metadata,
    )
    created = await service.create_plan(plan)
    await audit_billing(
        audit, user, AuditAction.CREATE, ResourceType.BILLING_PLAN,
        resource_id=created.id, resource_name=created.name, changes=body.model_dump(),
    )
    return PlanResponse.from_domain(created)


@router.patch("/plans/{plan_id}", response_model=PlanResponse)
async def update_plan(
    plan_id: uuid.UUID,
    body: PlanUpdate,
    user: Dict[str, Any] = Depends(require_super_admin),
    service: BillingAdminService = Depends(get_billing_admin_service),
    audit: AuditService = Depends(get_audit_service),
) -> PlanResponse:
    """A price change makes a new provider price; the old one is archived, never edited."""
    plan = await service.update_plan(
        plan_id,
        name=body.name,
        description=body.description,
        price_cents=body.price_cents,
        currency=body.currency,
        quotas=body.quotas,
        is_active=body.is_active,
        is_default=body.is_default,
        sort_order=body.sort_order,
        plan_metadata=body.metadata,
        annual_price_cents=body.annual_price_cents,
        color=body.color,
        color_text=body.color_text,
        color_button=body.color_button,
        color_button_text=body.color_button_text,
        highlight=body.highlight,
    )
    await audit_billing(
        audit, user, AuditAction.UPDATE, ResourceType.BILLING_PLAN,
        resource_id=plan.id, resource_name=plan.name, changes=body.model_dump(exclude_unset=True),
    )
    return PlanResponse.from_domain(plan)


@router.delete("/plans/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_plan(
    plan_id: uuid.UUID,
    user: Dict[str, Any] = Depends(require_super_admin),
    service: BillingAdminService = Depends(get_billing_admin_service),
    audit: AuditService = Depends(get_audit_service),
) -> None:
    """Refused while any organization holds or has held the plan."""
    await service.delete_plan(plan_id)
    await audit_billing(audit, user, AuditAction.DELETE, ResourceType.BILLING_PLAN, resource_id=plan_id)


@router.get("/summary", response_model=BillingSummaryResponse)
async def get_billing_summary(
    user: Dict[str, Any] = Depends(require_super_admin),
    service: BillingAdminService = Depends(get_billing_admin_service),
) -> BillingSummaryResponse:
    """Revenue and open subscription counts for the super admin's dashboard."""
    summary = await service.summary()
    counts = summary.open_by_status
    return BillingSummaryResponse(
        enabled=summary.enabled,
        revenue_30d=summary.revenue_30d,
        active=counts.get(SubscriptionStatus.ACTIVE, 0),
        trialing=counts.get(SubscriptionStatus.TRIALING, 0),
        past_due=counts.get(SubscriptionStatus.PAST_DUE, 0),
        inactive=sum(n for s, n in counts.items() if s not in GRANTING_STATUSES),
    )


@router.get("/subscriptions", response_model=OpenSubscriptionListResponse)
async def list_subscriptions(
    search: Optional[str] = Query(None, max_length=255, description="Match the organization name"),
    status_filter: Optional[Union[SubscriptionStatus, Literal["inactive"]]] = Query(
        None, alias="status", description="A status, or inactive for every status that grants no quotas"
    ),
    plan_id: Optional[uuid.UUID] = Query(None),
    sort_by: OpenSubscriptionSort = Query("organization"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    skip: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=200),
    user: Dict[str, Any] = Depends(require_super_admin),
    service: BillingAdminService = Depends(get_billing_admin_service),
) -> OpenSubscriptionListResponse:
    """One page of the subscriptions that have not ended, across all organizations."""
    query = OpenSubscriptionQuery(
        search=search.strip() if search and search.strip() else None,
        status=status_filter,
        plan_id=plan_id,
        sort_by=sort_by,
        descending=sort_order == "desc",
        skip=skip,
        limit=limit,
    )
    rows, total = await service.list_subscriptions(query)
    return OpenSubscriptionListResponse(
        items=[OpenSubscriptionResponse.from_row(r) for r in rows], total=total, skip=skip, limit=limit
    )


@router.post(
    "/organizations/{organization_id}/manual-subscription",
    response_model=SubscriptionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def assign_manual_subscription(
    organization_id: uuid.UUID,
    body: ManualSubscriptionRequest,
    user: Dict[str, Any] = Depends(require_super_admin),
    service: BillingAdminService = Depends(get_billing_admin_service),
    audit: AuditService = Depends(get_audit_service),
) -> SubscriptionResponse:
    """A client invoiced off platform: the plan applies with no provider behind it."""
    subscription = await service.assign_manual_subscription(
        organization_id,
        body.plan_id,
        _actor(user),
        body.reason,
        started_at=body.started_at,
        until=body.until,
    )
    await audit_billing(
        audit, user, AuditAction.CREATE, ResourceType.SUBSCRIPTION,
        resource_id=subscription.id, resource_name="Manual subscription", organization_id=organization_id,
        plan_id=body.plan_id, started_at=body.started_at, until=body.until, reason=body.reason,
    )
    return SubscriptionResponse.from_domain(subscription)


@router.post(
    "/organizations/{organization_id}/grant",
    response_model=SubscriptionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def grant_free_period(
    organization_id: uuid.UUID,
    body: GrantRequest,
    user: Dict[str, Any] = Depends(require_super_admin),
    service: BillingAdminService = Depends(get_billing_admin_service),
    audit: AuditService = Depends(get_audit_service),
) -> SubscriptionResponse:
    """A free period on a plan until a date, recorded as a grant."""
    subscription = await service.grant_free_period(
        organization_id, body.plan_id, body.until, _actor(user), body.reason
    )
    await audit_billing(
        audit, user, AuditAction.CREATE, ResourceType.SUBSCRIPTION,
        resource_id=subscription.id, resource_name="Free period", organization_id=organization_id,
        plan_id=body.plan_id, until=body.until, reason=body.reason,
    )
    return SubscriptionResponse.from_domain(subscription)


@router.get(
    "/organizations/{organization_id}/subscriptions", response_model=List[SubscriptionResponse]
)
async def list_organization_subscriptions(
    organization_id: uuid.UUID,
    user: Dict[str, Any] = Depends(require_super_admin),
    service: BillingAdminService = Depends(get_billing_admin_service),
) -> List[SubscriptionResponse]:
    return [
        SubscriptionResponse.from_domain(s)
        for s in await service.list_organization_subscriptions(organization_id)
    ]


@router.post("/subscriptions/{subscription_id}/end", response_model=SubscriptionResponse)
async def end_subscription(
    subscription_id: uuid.UUID,
    body: ReasonRequest,
    user: Dict[str, Any] = Depends(require_super_admin),
    service: BillingAdminService = Depends(get_billing_admin_service),
    audit: AuditService = Depends(get_audit_service),
) -> SubscriptionResponse:
    ended = await service.end_subscription(subscription_id, _actor(user), body.reason)
    await audit_billing(
        audit, user, AuditAction.CANCEL, ResourceType.SUBSCRIPTION,
        resource_id=ended.id, organization_id=ended.organization_id, reason=body.reason,
    )
    return SubscriptionResponse.from_domain(ended)


@router.post(
    "/organizations/{organization_id}/sync", response_model=List[SubscriptionResponse]
)
async def sync_organization_subscriptions(
    organization_id: uuid.UUID,
    user: Dict[str, Any] = Depends(require_super_admin),
    sync: Optional[BillingSyncService] = Depends(get_billing_sync_service_bypass),
    service: BillingAdminService = Depends(get_billing_admin_service),
    audit: AuditService = Depends(get_audit_service),
) -> List[SubscriptionResponse]:
    """Reads the organization's subscriptions from the payment provider now, then lists them."""
    await _configured(sync).reconcile_organization(organization_id)
    await audit_billing(
        audit, user, AuditAction.UPDATE, ResourceType.SUBSCRIPTION,
        resource_name="Sync from payment provider", organization_id=organization_id,
    )
    return [
        SubscriptionResponse.from_domain(s)
        for s in await service.list_organization_subscriptions(organization_id)
    ]


@router.get(
    "/organizations/{organization_id}/transactions", response_model=List[TransactionResponse]
)
async def list_organization_transactions(
    organization_id: uuid.UUID,
    limit: int = Query(100, ge=1, le=500),
    user: Dict[str, Any] = Depends(require_super_admin),
    service: BillingAdminService = Depends(get_billing_admin_service),
) -> List[TransactionResponse]:
    return [
        TransactionResponse.from_domain(t)
        for t in await service.list_transactions(organization_id, limit)
    ]


# -- the organization's own account --


def _overview_response(overview: AccountOverview) -> AccountOverviewResponse:
    return AccountOverviewResponse(
        billing_enabled=overview.billing_enabled,
        free_plan_enabled=overview.free_plan_enabled,
        trials_enabled=overview.trials_enabled,
        trial_days=overview.trial_days,
        usage_name=overview.usage_name,
        usage_name_plural=overview.usage_name_plural,
        subscription=(
            SubscriptionResponse.from_domain(overview.subscription)
            if overview.subscription
            else None
        ),
        plan=PlanResponse.from_domain(overview.plan) if overview.plan else None,
        addons=[SubscriptionResponse.from_domain(a) for a in overview.addons],
        run_credits=[RunCreditResponse.from_domain(c) for c in overview.run_credits],
        quotas=[
            QuotaUsageResponse(
                quota=q.quota.value,
                limit=q.limit,
                used=q.used,
                grace_until=q.grace_until,
                overridden=q.overridden,
            )
            for q in overview.quotas
        ],
        window_start=overview.window_start,
        window_end=overview.window_end,
        portal_available=overview.portal_available,
        access=AccessResponse(
            state=overview.access.state.value,
            grace_until=overview.access.grace_until,
            reason=overview.access.reason,
        ),
    )


def _org_id(user: Dict[str, Any]) -> uuid.UUID:
    return uuid.UUID(str(user["org_id"]))


@router.get("/account", response_model=AccountOverviewResponse)
async def get_account(
    user: Dict[str, Any] = Depends(require_admin),
    service: BillingAccountService = Depends(get_billing_account_service),
) -> AccountOverviewResponse:
    return _overview_response(await service.overview(_org_id(user)))


@router.get("/account/plans", response_model=List[PublicPlanResponse])
async def list_account_plans(
    user: Dict[str, Any] = Depends(require_admin),
    service: BillingAccountService = Depends(get_billing_account_service),
) -> List[PlanResponse]:
    return [PlanResponse.from_domain(p) for p in await service.list_plans()]


@router.post("/account/checkout", response_model=UrlResponse)
async def start_checkout(
    body: CheckoutRequest,
    user: Dict[str, Any] = Depends(require_admin),
    service: BillingAccountService = Depends(get_billing_account_service),
) -> UrlResponse:
    """The provider's hosted checkout for a plan or an add-on pack."""
    email: Optional[str] = user.get("email")
    return UrlResponse(
        url=await service.start_checkout(_org_id(user), body.plan_id, email, annual=body.annual)
    )


@router.post("/account/sync", response_model=AccountOverviewResponse)
async def sync_account(
    user: Dict[str, Any] = Depends(require_admin),
    sync: Optional[BillingSyncService] = Depends(get_billing_sync_service),
    service: BillingAccountService = Depends(get_billing_account_service),
) -> AccountOverviewResponse:
    """Reads the organization's subscriptions from the payment provider now, then returns the account."""
    organization_id = _org_id(user)
    await _configured(sync).reconcile_organization(organization_id)
    return _overview_response(await service.overview(organization_id))


@router.post("/account/portal", response_model=UrlResponse)
async def open_portal(
    user: Dict[str, Any] = Depends(require_admin),
    service: BillingAccountService = Depends(get_billing_account_service),
) -> UrlResponse:
    return UrlResponse(url=await service.portal_url(_org_id(user)))


@router.post("/account/subscriptions/{subscription_id}/cancel", response_model=SubscriptionResponse)
async def cancel_subscription(
    subscription_id: uuid.UUID,
    user: Dict[str, Any] = Depends(require_admin),
    service: BillingAccountService = Depends(get_billing_account_service),
) -> SubscriptionResponse:
    """Cancels at the end of the paid period."""
    return SubscriptionResponse.from_domain(
        await service.cancel(_org_id(user), subscription_id)
    )


@router.get("/account/transactions", response_model=List[TransactionResponse])
async def list_account_transactions(
    limit: int = Query(100, ge=1, le=500),
    user: Dict[str, Any] = Depends(require_admin),
    service: BillingAccountService = Depends(get_billing_account_service),
) -> List[TransactionResponse]:
    return [
        TransactionResponse.from_domain(t)
        for t in await service.list_transactions(_org_id(user), limit)
    ]
