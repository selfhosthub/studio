# api/app/application/services/billing_account_service.py

"""An organization's own billing: what it has, buying a plan or a pack, the portal, cancellation."""

import uuid
from datetime import UTC, datetime
from typing import Dict, List, Optional

from pydantic import BaseModel

from app.application.services.billing_access_service import BillingAccessService
from app.application.services.billing_sync_service import BillingSyncService
from app.application.services.quota_service import BYTES_PER_MB, SYSTEM_ORG_SLUG, QuotaService
from app.domain.billing.models import (
    EXECUTIONS_METRIC,
    SOFT_QUOTAS,
    AccessDecision,
    AccessState,
    BillingPlan,
    BillingSettings,
    BillingTransaction,
    PlanKind,
    QuotaName,
    RunCredit,
    Subscription,
    SubscriptionSource,
    anniversary_window,
)
from app.domain.billing.provider import BillingProvider
from app.domain.billing.repository import (
    BillingPlanRepository,
    BillingSettingsRepository,
    BillingTransactionRepository,
    SubscriptionRepository,
    UsageRepository,
)
from app.domain.common.exceptions import (
    BillingProviderError,
    BusinessRuleViolation,
    EntityNotFoundError,
)
from app.domain.organization.repository import OrganizationRepository
from app.infrastructure.errors import safe_error_message


class QuotaUsage(BaseModel):
    quota: QuotaName
    limit: Optional[int]
    used: int
    grace_until: Optional[datetime] = None
    overridden: bool = False


class AccountOverview(BaseModel):
    billing_enabled: bool
    free_plan_enabled: bool
    trials_enabled: bool
    trial_days: int
    usage_name: Optional[str] = None
    usage_name_plural: Optional[str] = None
    subscription: Optional[Subscription]
    plan: Optional[BillingPlan]
    addons: List[Subscription]
    quotas: List[QuotaUsage]
    run_credits: List[RunCredit] = []
    window_start: Optional[datetime]
    window_end: Optional[datetime]
    portal_available: bool
    access: AccessDecision = AccessDecision(state=AccessState.OPEN, reason="unchecked")


class BillingAccountService:
    def __init__(
        self,
        settings_repository: BillingSettingsRepository,
        plan_repository: BillingPlanRepository,
        subscription_repository: SubscriptionRepository,
        transaction_repository: BillingTransactionRepository,
        usage_repository: UsageRepository,
        organization_repository: OrganizationRepository,
        quota_service: QuotaService,
        sync_service: Optional[BillingSyncService] = None,
        provider: Optional[BillingProvider] = None,
        frontend_url: str = "",
        access_service: Optional[BillingAccessService] = None,
    ):
        self.access_service = access_service
        self.settings_repository = settings_repository
        self.plan_repository = plan_repository
        self.subscription_repository = subscription_repository
        self.transaction_repository = transaction_repository
        self.usage_repository = usage_repository
        self.organization_repository = organization_repository
        self.quota_service = quota_service
        self.sync_service = sync_service
        self.provider = provider
        self.frontend_url = frontend_url.rstrip("/")

    async def _settings(self) -> BillingSettings:
        return await self.settings_repository.get() or BillingSettings()

    async def _granting(self, organization_id: uuid.UUID) -> List[Subscription]:
        return [
            s
            for s in await self.subscription_repository.list_granting_for_organization(
                organization_id
            )
            if s.grants_quotas()
        ]

    async def _base_and_addons(
        self, organization_id: uuid.UUID
    ) -> tuple[Optional[Subscription], Optional[BillingPlan], List[Subscription]]:
        base: Optional[Subscription] = None
        base_plan: Optional[BillingPlan] = None
        addons: List[Subscription] = []
        for subscription in await self._granting(organization_id):
            plan = await self.plan_repository.get_by_id(subscription.plan_id)
            if plan is None:
                continue
            if plan.kind is PlanKind.ADDON:
                addons.append(subscription)
            elif base is None:
                base, base_plan = subscription, plan
        return base, base_plan, addons

    async def overview(self, organization_id: uuid.UUID) -> AccountOverview:
        organization = await self.organization_repository.get_by_id(organization_id)
        if organization is None:
            raise EntityNotFoundError("Organization", organization_id, code="ORGANIZATION_NOT_FOUND")
        settings = await self._settings()
        # The operator's own and staging organizations keep their plan in view but are never limited.
        exempt = organization.slug == SYSTEM_ORG_SLUG or organization.is_staging
        base, plan, addons = await self._base_and_addons(organization_id)
        if plan is None and settings.free_plan_enabled:
            plan = await self.plan_repository.get_default()
        effective = await self.quota_service.effective_quotas(organization, settings)
        quota_row = await self.quota_service.quota_repository.get(organization_id)
        now = datetime.now(UTC)
        window_start, window_end = anniversary_window(effective.anchor, now)
        usages: List[QuotaUsage] = []
        for quota in QuotaName:
            if quota is QuotaName.EXECUTIONS_PER_MONTH:
                used = await self.usage_repository.count(
                    organization_id, EXECUTIONS_METRIC, window_start, window_end
                )
            else:
                used = await self.quota_service._current(organization_id, quota)
                if quota is QuotaName.STORAGE_MB:
                    used = used // BYTES_PER_MB
            usages.append(
                QuotaUsage(
                    quota=quota,
                    limit=None if exempt else effective.limit(quota),
                    used=used,
                    grace_until=quota_row.grace_for(quota) if quota_row and not exempt and quota in SOFT_QUOTAS else None,
                    overridden=quota_row.override_for(quota)[0] if quota_row and not exempt else False,
                )
            )
        return AccountOverview(
            billing_enabled=settings.enabled,
            free_plan_enabled=settings.free_plan_enabled,
            trials_enabled=settings.trials_enabled,
            trial_days=settings.trial_days,
            usage_name=settings.usage_name,
            usage_name_plural=settings.usage_name_plural,
            subscription=base,
            plan=plan,
            addons=addons,
            quotas=usages,
            run_credits=[] if exempt else await self.quota_service.run_credits(organization, settings),
            window_start=window_start if settings.enabled else None,
            window_end=window_end if settings.enabled else None,
            portal_available=bool(
                self.provider is not None and base and base.provider_customer_id
            ),
            access=(
                await self.access_service.decide(organization_id)
                if self.access_service is not None
                else AccessDecision(state=AccessState.OPEN, reason="unchecked")
            ),
        )

    async def list_plans(self) -> List[BillingPlan]:
        return await self.plan_repository.list(active_only=True)

    def _require_provider(self) -> BillingProvider:
        if self.provider is None:
            raise BusinessRuleViolation(
                "Payments are not configured on this deployment", code="BILLING_UNAVAILABLE"
            )
        return self.provider

    async def _customer_id(
        self, organization_id: uuid.UUID, email: Optional[str], provider: BillingProvider
    ) -> str:
        """One provider customer per organization, kept across ended subscriptions."""
        latest = await self.subscription_repository.latest_by_source(
            organization_id, SubscriptionSource(provider.name)
        )
        if latest is not None and latest.provider_customer_id:
            return latest.provider_customer_id
        for subscription in await self.subscription_repository.list_granting_for_organization(
            organization_id
        ):
            if subscription.provider_customer_id:
                return subscription.provider_customer_id
        organization = await self.organization_repository.get_by_id(organization_id)
        if organization is None:
            raise EntityNotFoundError("Organization", organization_id, code="ORGANIZATION_NOT_FOUND")
        try:
            return await provider.create_customer(
                organization.name, email, {"organization_id": str(organization_id)}
            )
        except Exception as e:
            raise BillingProviderError(safe_error_message(e)) from e

    async def start_checkout(
        self,
        organization_id: uuid.UUID,
        plan_id: uuid.UUID,
        actor_email: Optional[str] = None,
        annual: bool = False,
    ) -> str:
        """The hosted checkout URL for a plan or an add-on pack, billed yearly when annual is set."""
        settings = await self._settings()
        if not settings.enabled:
            raise BusinessRuleViolation("Billing is not enabled", code="BILLING_DISABLED")
        provider = self._require_provider()
        plan = await self.plan_repository.get_by_id(plan_id)
        if plan is None or not plan.is_active:
            raise EntityNotFoundError("BillingPlan", plan_id, code="PLAN_NOT_FOUND")
        if plan.price_cents <= 0:
            raise BusinessRuleViolation("A free plan needs no checkout", code="PLAN_IS_FREE")
        if not plan.provider_price_id:
            raise BusinessRuleViolation(
                "The plan is not synced to the payment provider", code="PLAN_NOT_SYNCED"
            )
        if annual and not (plan.offers_annual and plan.provider_annual_price_id):
            raise BusinessRuleViolation(
                "This plan has no annual price", code="ANNUAL_PRICE_UNAVAILABLE"
            )
        if plan.kind is PlanKind.PLAN:
            base, _, _ = await self._base_and_addons(organization_id)
            if base is not None and base.source is SubscriptionSource(provider.name):
                raise BusinessRuleViolation(
                    "Your organization already pays for a plan. Change it from the billing portal.",
                    code="PLAN_ALREADY_HELD",
                )
        customer_id = await self._customer_id(organization_id, actor_email, provider)
        trial_days: Optional[int] = None
        if plan.kind is PlanKind.PLAN and settings.trials_enabled:
            # One trial per organization, however many subscriptions it has started and ended
            had_paid = (
                await self.subscription_repository.latest_by_source(
                    organization_id, SubscriptionSource(provider.name)
                )
                is not None
            )
            trial_days = None if had_paid else settings.trial_days
        metadata: Dict[str, str] = {
            "organization_id": str(organization_id),
            "plan_id": str(plan.id),
            "kind": plan.kind.value,
        }
        try:
            return await provider.create_checkout_session(
                plan,
                customer_id,
                success_url=f"{self.frontend_url}/organization/manage/billing?checkout=success",
                cancel_url=f"{self.frontend_url}/organization/manage/billing?checkout=canceled",
                metadata=metadata,
                trial_days=trial_days,
                annual=annual,
            )
        except Exception as e:
            raise BillingProviderError(safe_error_message(e)) from e

    async def portal_url(self, organization_id: uuid.UUID) -> str:
        provider = self._require_provider()
        base, _, _ = await self._base_and_addons(organization_id)
        if base is None or not base.provider_customer_id:
            raise BusinessRuleViolation(
                "No payment provider customer exists for this organization yet",
                code="NO_PROVIDER_CUSTOMER",
            )
        try:
            return await provider.create_portal_session(
                base.provider_customer_id, f"{self.frontend_url}/organization/manage/billing"
            )
        except Exception as e:
            raise BillingProviderError(safe_error_message(e)) from e

    async def cancel(self, organization_id: uuid.UUID, subscription_id: uuid.UUID) -> Subscription:
        """Cancel at period end through the provider, then mirror its state."""
        provider = self._require_provider()
        subscription = await self.subscription_repository.get_by_id(subscription_id)
        if subscription is None or subscription.organization_id != organization_id:
            raise EntityNotFoundError("Subscription", subscription_id, code="SUBSCRIPTION_NOT_FOUND")
        if subscription.source is not SubscriptionSource.STRIPE or not subscription.provider_subscription_id:
            raise BusinessRuleViolation(
                "This subscription was assigned by the operator and is ended by them",
                code="MANUAL_SUBSCRIPTION",
            )
        try:
            state = await provider.cancel_subscription(
                subscription.provider_subscription_id, at_period_end=True
            )
        except Exception as e:
            raise BillingProviderError(safe_error_message(e)) from e
        if self.sync_service is not None:
            applied = await self.sync_service.apply_state(state)
            if applied is not None:
                return applied
        subscription.cancel_at_period_end = state.cancel_at_period_end
        subscription.canceled_at = state.canceled_at
        subscription.status = state.status
        return await self.subscription_repository.update(subscription)

    async def list_transactions(
        self, organization_id: uuid.UUID, limit: int = 100
    ) -> List[BillingTransaction]:
        return await self.transaction_repository.list_by_organization(organization_id, limit)
