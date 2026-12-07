# api/app/application/services/quota_service.py

"""Plan quota enforcement: one check per quota, one atomic reservation per run."""

import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Dict, List, Optional

from app.application.services.billing_access_service import BillingAccessService
from app.domain.billing.models import (
    AccessState,
    EXECUTIONS_METRIC,
    HARD_QUOTAS,
    SOFT_QUOTAS,
    BillingPlan,
    BillingSettings,
    EffectiveQuotas,
    OrganizationQuota,
    PlanQuotas,
    PlanKind,
    QuotaName,
    RunCredit,
    RunCreditKind,
    RunRollover,
    SYSTEM_ORG_SLUG,
    UsageRecord,
    anniversary_window,
)
from app.domain.billing.repository import (
    BillingPlanRepository,
    BillingSettingsRepository,
    OrganizationQuotaRepository,
    QuotaCounter,
    RunCreditRepository,
    SubscriptionRepository,
    UsageRepository,
)
from app.domain.common.exceptions import BillingAccessLockedError, QuotaExceededError
from app.domain.organization.models import Organization
from app.domain.organization.repository import OrganizationRepository


# Limits for an org with no plan to fall back on: nothing can be added or run
NO_PLAN = BillingPlan(
    name="No plan",
    slug="no-plan",
    quotas=PlanQuotas(**{field: 0 for field in PlanQuotas.model_fields}),
)

logger = logging.getLogger(__name__)

BYTES_PER_MB = 1024 * 1024
MAX_ROLLOVER_WINDOWS = 60


class QuotaService:
    """Decides whether an organization may add a user, workflow, provider, file or run."""

    def __init__(
        self,
        settings_repository: BillingSettingsRepository,
        plan_repository: BillingPlanRepository,
        subscription_repository: SubscriptionRepository,
        quota_repository: OrganizationQuotaRepository,
        usage_repository: UsageRepository,
        counter: QuotaCounter,
        organization_repository: OrganizationRepository,
        credit_repository: Optional[RunCreditRepository] = None,
    ):
        self.settings_repository = settings_repository
        self.plan_repository = plan_repository
        self.subscription_repository = subscription_repository
        self.quota_repository = quota_repository
        self.usage_repository = usage_repository
        self.counter = counter
        self.organization_repository = organization_repository
        self.credit_repository = credit_repository

    async def settings(self) -> BillingSettings:
        """The deployment's billing settings; a missing row means billing off."""
        return await self.settings_repository.get() or BillingSettings()

    async def _governed_organization(
        self, organization_id: uuid.UUID
    ) -> Optional[Organization]:
        """The organization when quotas apply to it, else None (billing off, system or staging org)."""
        if not (await self.settings()).enabled:
            return None
        organization = await self.organization_repository.get_by_id(organization_id)
        if organization is None:
            return None
        if organization.slug == SYSTEM_ORG_SLUG or organization.is_staging:
            return None
        return organization

    async def _granting(
        self, organization: Organization, settings: BillingSettings
    ) -> tuple[Optional[BillingPlan], List[BillingPlan], Optional[uuid.UUID], Optional[datetime]]:
        """(base plan, add-on plans, base subscription id, anchor) from the org's granting subscriptions.

        The newest granting plan-kind subscription is the base; without one the free plan
        applies while the org's free window is open, no limit applies through the access grace,
        and no plan (every limit zero) applies once the org is locked. Add-on subscriptions
        stack on top.
        """
        base_plan: Optional[BillingPlan] = None
        base_id: Optional[uuid.UUID] = None
        anchor: Optional[datetime] = None
        addons: List[BillingPlan] = []
        for subscription in await self.subscription_repository.list_granting_for_organization(
            organization.id
        ):
            if not subscription.grants_quotas():
                continue
            plan = await self.plan_repository.get_by_id(subscription.plan_id)
            if plan is None:
                continue
            if plan.kind is PlanKind.ADDON:
                addons.append(plan)
            elif base_plan is None:
                base_plan, base_id, anchor = plan, subscription.id, subscription.started_at
        if base_plan is None and settings.enabled:
            base_plan = await self._fallback_plan(organization, settings)
        return base_plan, addons, base_id, anchor

    async def _fallback_plan(
        self, organization: Organization, settings: BillingSettings
    ) -> Optional[BillingPlan]:
        """The free plan while the org is on it, None (no limit) through the access grace, no plan once locked."""
        access = await self._access().decide(organization.id, settings)
        if access.state is AccessState.LOCKED:
            return NO_PLAN
        if access.reason == "free_plan":
            return await self.plan_repository.get_free()
        return None

    async def effective_quotas(
        self, organization: Organization, settings: Optional[BillingSettings] = None
    ) -> EffectiveQuotas:
        """Plan limits plus add-ons with the org's overrides applied; None means unlimited."""
        settings = settings or await self.settings()
        plan, addons, subscription_id, anchor = await self._granting(organization, settings)
        limits: Dict[QuotaName, Optional[int]] = {}
        for q in QuotaName:
            base = plan.quotas.get(q) if plan else None
            if base is None:
                limits[q] = None
                continue
            limits[q] = base + sum(addon.quotas.get(q) or 0 for addon in addons)
        quota_row = await self.quota_repository.get(organization.id)
        if quota_row is not None:
            for q in QuotaName:
                has_override, value = quota_row.override_for(q)
                if has_override:
                    limits[q] = value
        return EffectiveQuotas(
            limits=limits,
            anchor=anchor or organization.created_at or datetime.now(UTC),
            plan_id=plan.id if plan else None,
            subscription_id=subscription_id,
        )

    async def _current(self, organization_id: uuid.UUID, quota: QuotaName) -> int:
        if quota is QuotaName.USERS:
            return await self.counter.count_users(organization_id)
        if quota is QuotaName.WORKFLOWS:
            return await self.counter.count_workflows(organization_id)
        if quota is QuotaName.STORAGE_MB:
            return await self.counter.storage_bytes(organization_id)
        return await self.counter.count_providers(organization_id)

    async def check(
        self, organization_id: uuid.UUID, quota: QuotaName, additional: int = 1
    ) -> None:
        """Raise QuotaExceededError when adding `additional` units would pass the quota.

        Hard quotas block at the cap. Soft quotas allow one grace window past the cap,
        then block. `additional` is in bytes for storage, units otherwise.
        """
        organization = await self._governed_organization(organization_id)
        if organization is None:
            return
        settings = await self.settings()
        effective = await self.effective_quotas(organization, settings)
        limit = effective.limit(quota)
        if limit is None:
            return
        current = await self._current(organization_id, quota)
        is_storage = quota is QuotaName.STORAGE_MB
        cap = limit * BYTES_PER_MB if is_storage else limit
        shown = current // BYTES_PER_MB if is_storage else current
        if current + additional <= cap:
            if quota in SOFT_QUOTAS:
                await self._clear_grace(organization_id, quota)
            return
        if is_storage:
            raise QuotaExceededError(
                quota.value,
                limit,
                shown,
                f"This would put storage over its {limit:,} MB limit ({shown:,} MB in use). "
                "Free up space or buy more storage.",
            )
        if quota in HARD_QUOTAS:
            raise QuotaExceededError(quota.value, limit, shown)
        await self._soft_limit(organization_id, quota, limit, shown, settings)

    async def _clear_grace(self, organization_id: uuid.UUID, quota: QuotaName) -> None:
        """Drop a soft quota's grace window once the organization is back under the cap."""
        quota_row = await self.quota_repository.get(organization_id)
        if quota_row is None or quota_row.grace_for(quota) is None:
            return
        quota_row.clear_grace(quota)
        await self.quota_repository.save(quota_row)

    async def _soft_limit(
        self,
        organization_id: uuid.UUID,
        quota: QuotaName,
        limit: int,
        current: int,
        settings: BillingSettings,
    ) -> None:
        now = datetime.now(UTC)
        quota_row = await self.quota_repository.get(organization_id) or OrganizationQuota(
            organization_id=organization_id
        )
        until = quota_row.grace_for(quota)
        if until is None:
            quota_row.start_grace(quota, now + timedelta(hours=settings.quota_grace_hours))
            await self.quota_repository.save(quota_row)
            logger.info(
                "Organization %s is over its %s quota; grace until %s",
                organization_id,
                quota.value,
                quota_row.grace_for(quota),
            )
            return
        if now < until:
            return
        raise QuotaExceededError(quota.value, limit, current)

    def _access(self) -> BillingAccessService:
        return BillingAccessService(
            settings_repository=self.settings_repository,
            subscription_repository=self.subscription_repository,
            plan_repository=self.plan_repository,
            quota_repository=self.quota_repository,
            organization_repository=self.organization_repository,
        )

    async def _locked(self, organization_id: uuid.UUID) -> bool:
        """True once an org is locked; no run starts from any source."""
        return (await self._access().decide(organization_id)).state is AccessState.LOCKED

    async def reserve_execution(
        self, organization_id: uuid.UUID, instance_id: uuid.UUID
    ) -> None:
        """Count one run in the current window, refusing at the run cap or with storage full; serialized per organization.

        Past the plan's monthly runs, a run draws one from the organization's run credits.
        """
        organization = await self._governed_organization(organization_id)
        if organization is None:
            return
        if await self._locked(organization_id):
            raise BillingAccessLockedError()
        settings = await self.settings()
        effective = await self.effective_quotas(organization, settings)
        now = datetime.now(UTC)
        window_start, window_end = anniversary_window(effective.anchor, now)
        await self.quota_repository.lock(organization_id)
        storage_limit = effective.limit(QuotaName.STORAGE_MB)
        if storage_limit is not None:
            stored = await self.counter.storage_bytes(organization_id)
            if stored >= storage_limit * BYTES_PER_MB:
                shown = stored // BYTES_PER_MB
                raise QuotaExceededError(
                    QuotaName.STORAGE_MB.value,
                    storage_limit,
                    shown,
                    f"Storage is full ({shown:,} MB of {storage_limit:,} MB). "
                    "Free up space or buy more storage to start runs.",
                )
        limit = effective.limit(QuotaName.EXECUTIONS_PER_MONTH)
        if limit is not None:
            used = await self.usage_repository.count(
                organization_id, EXECUTIONS_METRIC, window_start, window_end
            )
            await self._settle_rollover(organization_id, limit, effective.anchor, settings, now)
            if used >= limit:
                credit = await self._next_credit(organization_id, now)
                if credit is None or self.credit_repository is None:
                    raise QuotaExceededError(QuotaName.EXECUTIONS_PER_MONTH.value, limit, used)
                credit.used += 1
                await self.credit_repository.update(credit)
        await self.usage_repository.record(
            UsageRecord(
                organization_id=organization_id,
                metric=EXECUTIONS_METRIC,
                instance_id=instance_id,
                window_start=window_start,
                recorded_at=now,
            )
        )

    async def _next_credit(self, organization_id: uuid.UUID, now: datetime) -> Optional[RunCredit]:
        """The run credit drawn next: carried runs first, then the pack that expires soonest."""
        if self.credit_repository is None:
            return None
        credits = await self.credit_repository.list_usable(organization_id, now)
        return credits[0] if credits else None

    async def _settle_rollover(
        self,
        organization_id: uuid.UUID,
        limit: int,
        anchor: datetime,
        settings: BillingSettings,
        now: datetime,
        persist: bool = True,
    ) -> Optional[RunCredit]:
        """The runs carried into the current window under the rollover setting, created on first use of the window."""
        if self.credit_repository is None or settings.run_rollover is not RunRollover.ROLLOVER:
            return None
        start, end = anniversary_window(anchor, now)
        last = await self.credit_repository.latest_rollover(organization_id)
        if last is not None and last.window_start is not None and last.window_start >= start:
            return last
        if last is not None and last.window_start is not None:
            carry, cursor = last.remaining, last.window_start
        else:
            # Only windows the plan was held for carry: never one before its anchor
            previous = anniversary_window(anchor, start - timedelta(microseconds=1))[0]
            carry, cursor = 0, max(previous, anchor.astimezone(UTC))
        for _ in range(MAX_ROLLOVER_WINDOWS):
            if cursor >= start:
                break
            window_start, window_end = anniversary_window(anchor, cursor)
            used = await self.usage_repository.count(
                organization_id, EXECUTIONS_METRIC, window_start, min(window_end, start)
            )
            carry += max(0, limit - used)
            if settings.run_rollover_cap is not None:
                carry = min(carry, settings.run_rollover_cap)
            cursor = window_end
        credit = RunCredit(
            organization_id=organization_id,
            kind=RunCreditKind.ROLLOVER,
            runs=carry,
            window_start=start,
            expires_at=end,
        )
        return await self.credit_repository.create(credit) if persist else credit

    async def run_credits(self, organization: Organization, settings: BillingSettings) -> List[RunCredit]:
        """The organization's usable run credits in draw order, including runs carried into this window."""
        if self.credit_repository is None:
            return []
        now = datetime.now(UTC)
        credits = await self.credit_repository.list_usable(organization.id, now)
        effective = await self.effective_quotas(organization, settings)
        limit = effective.limit(QuotaName.EXECUTIONS_PER_MONTH)
        if limit is None:
            return credits
        carried = await self._settle_rollover(
            organization.id, limit, effective.anchor, settings, now, persist=False
        )
        if carried is not None and carried.remaining > 0 and all(c.id != carried.id for c in credits):
            credits.insert(0, carried)
        return credits
