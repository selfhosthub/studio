# api/app/application/services/billing_access_service.py

"""Whether an organization may use the product: open, in its access grace, or locked to the billing page."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Optional

from app.domain.billing.models import (
    SYSTEM_ORG_SLUG,
    AccessDecision,
    AccessState,
    BillingSettings,
    OrganizationQuota,
    PlanKind,
)
from app.domain.billing.repository import (
    BillingPlanRepository,
    BillingSettingsRepository,
    OrganizationQuotaRepository,
    SubscriptionRepository,
)
from app.domain.organization.models import Organization
from app.domain.organization.repository import OrganizationRepository


class BillingAccessService:
    def __init__(
        self,
        settings_repository: BillingSettingsRepository,
        subscription_repository: SubscriptionRepository,
        plan_repository: BillingPlanRepository,
        quota_repository: OrganizationQuotaRepository,
        organization_repository: OrganizationRepository,
    ):
        self.settings_repository = settings_repository
        self.subscription_repository = subscription_repository
        self.plan_repository = plan_repository
        self.quota_repository = quota_repository
        self.organization_repository = organization_repository

    async def _has_granting_plan(self, organization_id: uuid.UUID) -> bool:
        for subscription in await self.subscription_repository.list_granting_for_organization(
            organization_id
        ):
            if not subscription.grants_quotas():
                continue
            plan = await self.plan_repository.get_by_id(subscription.plan_id)
            if plan is not None and plan.kind is PlanKind.PLAN:
                return True
        return False

    async def _clear_access_grace(self, row: Optional[OrganizationQuota]) -> None:
        if row is not None and row.access_grace_until is not None:
            row.access_grace_until = None
            await self.quota_repository.save(row)

    async def decide(
        self, organization_id: uuid.UUID, settings: Optional[BillingSettings] = None
    ) -> AccessDecision:
        """The access matrix: billing off, exempt org, a granting plan or an open free window open it;
        a canceled or unpaid provider subscription, a free window that ended, or no free plan for an
        organization created after billing was turned on lock it at once; an organization from before
        billing was turned on gets a grace window on first sight and locks when it ends."""
        settings = settings or await self.settings_repository.get() or BillingSettings()
        if not settings.enabled:
            return AccessDecision(state=AccessState.OPEN, reason="billing_disabled")
        organization = await self.organization_repository.get_by_id(organization_id)
        if organization is None:
            return AccessDecision(state=AccessState.OPEN, reason="unknown_organization")
        if organization.slug == SYSTEM_ORG_SLUG or organization.is_staging:
            return AccessDecision(state=AccessState.OPEN, reason="exempt")
        row = await self.quota_repository.get(organization_id)
        if await self._has_granting_plan(organization_id):
            await self._clear_access_grace(row)
            return AccessDecision(state=AccessState.OPEN, reason="subscription")
        now = datetime.now(UTC)
        free = await self.plan_repository.get_free()
        if free is not None and free.free_open(organization.created_at, now):
            await self._clear_access_grace(row)
            return AccessDecision(state=AccessState.OPEN, reason="free_plan")
        last = await self.subscription_repository.latest_base_subscription(organization_id)
        if last is not None and last.lapsed():
            return AccessDecision(state=AccessState.LOCKED, reason="subscription_ended")
        if free is not None:
            return AccessDecision(
                state=AccessState.LOCKED, grace_until=free.free_until(organization.created_at), reason="free_ended"
            )
        if not self._predates_billing(organization, settings):
            return AccessDecision(state=AccessState.LOCKED, reason="no_plan")
        if row is None:
            row = OrganizationQuota(organization_id=organization_id)
        if row.access_grace_until is None:
            row.access_grace_until = now + timedelta(days=settings.access_grace_days)
            await self.quota_repository.save(row)
        if now < row.access_grace_until:
            return AccessDecision(
                state=AccessState.GRACE, grace_until=row.access_grace_until, reason="no_plan"
            )
        return AccessDecision(
            state=AccessState.LOCKED, grace_until=row.access_grace_until, reason="no_plan"
        )

    @staticmethod
    def _predates_billing(organization: Organization, settings: BillingSettings) -> bool:
        """True when the organization existed before billing was turned on."""
        if settings.enabled_at is None or organization.created_at is None:
            return True
        return organization.created_at < settings.enabled_at
