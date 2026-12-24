# api/app/application/services/billing_admin_service.py

"""The super-admin's billing operations: settings, plans, grants, manual subscriptions, quota overrides."""

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Awaitable, Callable, Dict, List, Optional, Tuple

from app.domain.billing.models import (
    EXECUTIONS_METRIC,
    BillingInterval,
    BillingPlan,
    BillingSettings,
    BillingTransaction,
    OpenSubscriptionQuery,
    OpenSubscriptionRow,
    OrganizationQuota,
    PlanKind,
    PlanQuotas,
    QuotaName,
    QuotaOverrideRecord,
    RunRollover,
    Subscription,
    SubscriptionSource,
    SubscriptionStatus,
    TransactionKind,
    anniversary_window,
)
from app.domain.billing.provider import BillingProvider
from app.domain.billing.repository import (
    BillingPlanRepository,
    BillingSettingsRepository,
    BillingTransactionRepository,
    OrganizationQuotaRepository,
    SubscriptionRepository,
    UsageRepository,
)
from app.domain.common.exceptions import (
    BillingProviderError,
    BusinessRuleViolation,
    DuplicateEntityError,
    EntityNotFoundError,
)
from app.domain.organization.repository import OrganizationRepository
from app.infrastructure.errors import safe_error_message

logger = logging.getLogger(__name__)

OrganizationNotifier = Callable[[uuid.UUID, str, str], Awaitable[None]]


@dataclass(frozen=True)
class BillingSummary:
    enabled: bool
    revenue_30d: Dict[str, int]
    open_by_status: Dict[SubscriptionStatus, int]


_LIMIT_LABELS = {
    QuotaName.USERS: "Users",
    QuotaName.WORKFLOWS: "Workflows",
    QuotaName.STORAGE_MB: "Storage",
    QuotaName.PROVIDERS: "Providers",
}
_MB_PER_GB = 1024


def _format_limit(quota: QuotaName, value: Optional[int], addon: bool) -> str:
    """A limit as the plans table shows it: Unlimited, a count, MB or GB, with + on a pack."""
    if value is None or (addon and not value):
        return "none" if addon else "Unlimited"
    if quota is QuotaName.STORAGE_MB and value >= _MB_PER_GB:
        text = f"{int(value / _MB_PER_GB * 10 + 0.5) / 10:,.1f}".removesuffix(".0") + " GB"
    elif quota is QuotaName.STORAGE_MB:
        text = f"{value:,} MB"
    else:
        text = f"{value:,}"
    return f"+{text}" if addon else text


def limit_changes(before: PlanQuotas, after: PlanQuotas, addon: bool, usage_plural: str) -> List[str]:
    """One line per changed limit, like 'Runs a month: 2,000 to 1,000'."""
    lines = []
    for quota in QuotaName:
        old, new = before.get(quota), after.get(quota)
        if old == new:
            continue
        label = f"{usage_plural.capitalize()} a month" if quota is QuotaName.EXECUTIONS_PER_MONTH else _LIMIT_LABELS[quota]
        lines.append(f"{label}: {_format_limit(quota, old, addon)} to {_format_limit(quota, new, addon)}")
    return lines


class BillingAdminService:
    def __init__(
        self,
        settings_repository: BillingSettingsRepository,
        plan_repository: BillingPlanRepository,
        subscription_repository: SubscriptionRepository,
        transaction_repository: BillingTransactionRepository,
        quota_repository: OrganizationQuotaRepository,
        usage_repository: UsageRepository,
        organization_repository: OrganizationRepository,
        provider: Optional[BillingProvider] = None,
        stripe_configured: bool = False,
        notify_organization: Optional[OrganizationNotifier] = None,
    ):
        self.settings_repository = settings_repository
        self.plan_repository = plan_repository
        self.subscription_repository = subscription_repository
        self.transaction_repository = transaction_repository
        self.quota_repository = quota_repository
        self.usage_repository = usage_repository
        self.organization_repository = organization_repository
        self.provider = provider
        self.stripe_configured = stripe_configured
        self.notify_organization = notify_organization

    # -- settings --

    async def get_settings(self) -> BillingSettings:
        return await self.settings_repository.get() or BillingSettings()

    async def update_settings(
        self,
        actor_id: uuid.UUID,
        enabled: Optional[bool] = None,
        quota_grace_hours: Optional[int] = None,
        access_grace_days: Optional[int] = None,
        pricing_banner_title: Optional[str] = None,
        pricing_banner_text: Optional[str] = None,
        usage_name: Optional[str] = None,
        usage_name_plural: Optional[str] = None,
        run_rollover: Optional[RunRollover] = None,
        run_rollover_cap: Optional[int] = None,
        run_pack_expiry_months: Optional[int] = None,
    ) -> BillingSettings:
        """Enabling billing needs every Stripe setting present; an empty banner field clears it.

        A rollover cap of 0 means no cap and a pack expiry of 0 months means packs never expire.
        Turning billing on stamps enabled_at, the line between organizations that get the
        access grace and those that start locked without a free plan.
        """
        settings = await self.get_settings()
        if enabled is True and not self.stripe_configured:
            raise BusinessRuleViolation(
                "Billing cannot be enabled until SHS_STRIPE_SECRET_KEY, "
                "SHS_STRIPE_WEBHOOK_SECRET and SHS_STRIPE_PUBLISHABLE_KEY are set",
                code="STRIPE_NOT_CONFIGURED",
            )
        if enabled is not None and enabled != settings.enabled:
            settings.enabled = enabled
            settings.enabled_at = datetime.now(UTC) if enabled else None
        if quota_grace_hours is not None:
            settings.quota_grace_hours = quota_grace_hours
        if access_grace_days is not None:
            settings.access_grace_days = access_grace_days
        if pricing_banner_title is not None:
            settings.pricing_banner_title = pricing_banner_title.strip() or None
        if pricing_banner_text is not None:
            settings.pricing_banner_text = pricing_banner_text.strip() or None
        if usage_name is not None:
            settings.usage_name = usage_name.strip() or None
        if usage_name_plural is not None:
            settings.usage_name_plural = usage_name_plural.strip() or None
        if run_rollover is not None:
            settings.run_rollover = run_rollover
        if run_rollover_cap is not None:
            settings.run_rollover_cap = run_rollover_cap or None
        if run_pack_expiry_months is not None:
            settings.run_pack_expiry_months = run_pack_expiry_months or None
        settings.updated_by = actor_id
        return await self.settings_repository.save(settings)

    # -- plans --

    async def list_plans(self, active_only: bool = False) -> List[BillingPlan]:
        return await self.plan_repository.list(active_only=active_only)

    async def _get_plan(self, plan_id: uuid.UUID) -> BillingPlan:
        plan = await self.plan_repository.get_by_id(plan_id)
        if plan is None:
            raise EntityNotFoundError("BillingPlan", plan_id, code="PLAN_NOT_FOUND")
        return plan

    async def _sync(self, plan: BillingPlan) -> BillingPlan:
        """Push an enabled, priced plan to the provider when one is configured."""
        if self.provider is None or plan.price_cents <= 0 or not plan.is_active:
            return plan
        try:
            product_id, price_id = await self.provider.sync_plan(plan)
            annual_price_id = await self.provider.sync_annual_price(plan, product_id)
        except Exception as e:
            raise BillingProviderError(safe_error_message(e)) from e
        plan.provider_product_id = product_id
        plan.provider_price_id = price_id
        plan.provider_annual_price_id = annual_price_id
        return plan

    @staticmethod
    def _check_annual(plan: BillingPlan) -> None:
        """A yearly price belongs only to a paid monthly plan."""
        if plan.annual_price_cents and not plan.offers_annual:
            raise BusinessRuleViolation(
                "An annual price needs a paid monthly plan", code="ANNUAL_PRICE_INVALID"
            )

    @staticmethod
    def _check_one_time_pack(plan: BillingPlan) -> None:
        """A one-time add-on pack is a number of runs and nothing else."""
        if plan.kind is not PlanKind.ADDON or plan.interval is not BillingInterval.ONE_TIME:
            return
        others = [q for q in QuotaName if q is not QuotaName.EXECUTIONS_PER_MONTH and plan.quotas.get(q)]
        if not plan.quotas.get(QuotaName.EXECUTIONS_PER_MONTH) or others:
            raise BusinessRuleViolation(
                "A one-time pack adds runs only; set its runs and leave the other quotas empty",
                code="ONE_TIME_PACK_INVALID",
            )

    async def _check_one_free_plan(self, plan: BillingPlan) -> None:
        """One active $0 base plan at a time."""
        if not (plan.is_free_plan and plan.is_active):
            return
        existing = await self.plan_repository.get_free()
        if existing is not None and existing.id != plan.id:
            raise BusinessRuleViolation(
                f"{existing.name} is already the free plan; set it inactive or price this plan",
                code="FREE_PLAN_EXISTS",
            )

    @staticmethod
    def _settle_trial_days(plan: BillingPlan) -> None:
        """A free plan's trial days is empty or above 0; a paid plan's 0 means no trial; a pack has none."""
        if plan.kind is PlanKind.ADDON:
            plan.trial_days = None
            return
        if plan.is_free and plan.trial_days == 0:
            raise BusinessRuleViolation(
                "A free plan's trial days is empty for no end, or a number of days above 0",
                code="TRIAL_DAYS_INVALID",
            )
        plan.trial_days = plan.trial_days or None

    @staticmethod
    def _check_one_time_plan(plan: BillingPlan) -> None:
        """Only an add-on pack is sold once; a base plan renews."""
        if plan.kind is PlanKind.PLAN and plan.interval is BillingInterval.ONE_TIME:
            raise BusinessRuleViolation(
                "A plan renews monthly or yearly; only an add-on pack can be sold one time",
                code="ONE_TIME_PLAN_UNSUPPORTED",
            )

    async def create_plan(self, plan: BillingPlan) -> BillingPlan:
        self._check_one_time_plan(plan)
        if await self.plan_repository.get_by_slug(plan.slug):
            raise DuplicateEntityError("BillingPlan", "slug", plan.slug)
        plan.annual_price_cents = plan.annual_price_cents or None
        plan.color = plan.color.lower() if plan.color else None
        plan.color_text = plan.color_text.lower() if plan.color_text else None
        plan.color_button = plan.color_button.lower() if plan.color_button else None
        plan.highlight = (plan.highlight or "").strip() or None
        plan.color_button_text = plan.color_button_text.lower() if plan.color_button_text else None
        self._check_annual(plan)
        self._check_one_time_pack(plan)
        self._settle_trial_days(plan)
        await self._check_one_free_plan(plan)
        plan = await self._sync(plan)
        created = await self.plan_repository.create(plan)
        await self._sync_portal()
        return created

    async def update_plan(
        self,
        plan_id: uuid.UUID,
        name: Optional[str] = None,
        description: Optional[str] = None,
        price_cents: Optional[int] = None,
        currency: Optional[str] = None,
        quotas: Optional[PlanQuotas] = None,
        is_active: Optional[bool] = None,
        sort_order: Optional[int] = None,
        plan_metadata: Optional[Dict[str, object]] = None,
        annual_price_cents: Optional[int] = None,
        color: Optional[str] = None,
        color_text: Optional[str] = None,
        color_button: Optional[str] = None,
        color_button_text: Optional[str] = None,
        highlight: Optional[str] = None,
        trial_days: Optional[int] = None,
        trial_days_set: bool = False,
        kind: Optional[PlanKind] = None,
        interval: Optional[BillingInterval] = None,
    ) -> BillingPlan:
        """An annual price of 0 removes it; an empty color or highlight removes it; trial_days applies when trial_days_set.

        Kind and interval change only while no organization is on the plan."""
        plan = await self._get_plan(plan_id)
        limits_before = plan.quotas.model_copy()
        if (kind is not None and kind is not plan.kind) or (
            interval is not None and interval is not plan.interval
        ):
            open_count = (await self.subscription_repository.open_counts_by_plan()).get(plan_id, 0)
            if open_count:
                raise BusinessRuleViolation(
                    f"{open_count} organization{'s are' if open_count != 1 else ' is'} on this plan, "
                    "so its kind and interval are locked. Duplicate it to offer a different kind or interval.",
                    code="PLAN_TERMS_LOCKED",
                )
            if kind is not None:
                plan.kind = kind
            if interval is not None:
                plan.interval = interval
        if name is not None:
            plan.name = name
        if description is not None:
            plan.description = description
        if price_cents is not None:
            plan.price_cents = price_cents
        if currency is not None:
            plan.currency = currency
        if quotas is not None:
            plan.quotas = quotas
        if is_active is not None:
            plan.is_active = is_active
        if sort_order is not None:
            plan.sort_order = sort_order
        if plan_metadata is not None:
            plan.plan_metadata = dict(plan_metadata)
        if annual_price_cents is not None:
            plan.annual_price_cents = annual_price_cents or None
        if color is not None:
            plan.color = color.lower() or None
        if color_text is not None:
            plan.color_text = color_text.lower() or None
        if color_button is not None:
            plan.color_button = color_button.lower() or None
        if color_button_text is not None:
            plan.color_button_text = color_button_text.lower() or None
        if highlight is not None:
            plan.highlight = highlight.strip() or None
        if trial_days_set:
            plan.trial_days = trial_days
        self._check_one_time_plan(plan)
        self._check_annual(plan)
        self._check_one_time_pack(plan)
        self._settle_trial_days(plan)
        await self._check_one_free_plan(plan)
        plan = await self._sync(plan)
        plan = await self.plan_repository.update(plan)
        await self._sync_portal()
        await self._announce_limit_changes(plan, limits_before)
        return plan

    async def _sync_portal(self) -> None:
        """Keep the provider's portal configuration offering every active paid base plan; never fails the save."""
        if self.provider is None:
            return
        settings = await self.get_settings()
        plans = [
            p
            for p in await self.plan_repository.list(active_only=True)
            if p.kind is PlanKind.PLAN and p.price_cents > 0 and p.provider_product_id and p.provider_price_id
        ]
        try:
            configuration_id = await self.provider.sync_portal_configuration(
                plans, settings.portal_configuration_id
            )
        except Exception as e:
            logger.warning(f"Portal configuration sync failed: {safe_error_message(e)}")
            return
        if configuration_id != settings.portal_configuration_id:
            settings.portal_configuration_id = configuration_id
            await self.settings_repository.save(settings)

    async def _announce_limit_changes(self, plan: BillingPlan, before: PlanQuotas) -> None:
        """Tell the admins of every organization on the plan which limits changed; never fails the save."""
        if self.notify_organization is None or plan.interval is BillingInterval.ONE_TIME:
            return
        settings = await self.get_settings()
        addon = plan.kind is PlanKind.ADDON
        lines = limit_changes(before, plan.quotas, addon, settings.usage_name_plural or "runs")
        if not lines:
            return
        title = f"Your {plan.name} {'add-on' if addon else 'plan'} changed"
        message = "Its limits for your organization changed:\n" + "\n".join(lines)
        for organization_id in await self.subscription_repository.open_organization_ids_for_plan(plan.id):
            try:
                await self.notify_organization(organization_id, title, message)
            except Exception as e:
                logger.warning(f"Plan change notice for org {organization_id} failed: {safe_error_message(e)}")

    async def summary(self, now: Optional[datetime] = None) -> BillingSummary:
        """Revenue over the last 30 days and open subscriptions by status, for the dashboard."""
        now = now or datetime.now(UTC)
        settings = await self.get_settings()
        return BillingSummary(
            enabled=settings.enabled,
            revenue_30d=await self.transaction_repository.net_revenue_since(now - timedelta(days=30)),
            open_by_status=await self.subscription_repository.open_counts_by_status(),
        )

    async def plan_subscriber_counts(self) -> Dict[uuid.UUID, int]:
        return await self.subscription_repository.open_counts_by_plan()

    async def delete_plan(self, plan_id: uuid.UUID) -> None:
        """Only a plan no organization has ever held is deleted; one in use is set inactive instead."""
        plan = await self._get_plan(plan_id)
        open_count = (await self.subscription_repository.open_counts_by_plan()).get(plan_id, 0)
        if open_count:
            raise BusinessRuleViolation(
                f"{open_count} organization{'s are' if open_count != 1 else ' is'} on this plan. "
                "Set it inactive to stop new sign-ups; they keep it until they change plans.",
                code="PLAN_IN_USE",
            )
        if await self.subscription_repository.count_for_plan(plan_id):
            raise BusinessRuleViolation(
                "This plan has billing history. Set it inactive instead.",
                code="PLAN_HAS_HISTORY",
            )
        if self.provider is not None and plan.provider_product_id:
            try:
                await self.provider.archive_plan(plan)
            except Exception as e:
                raise BillingProviderError(safe_error_message(e)) from e
        await self.plan_repository.delete(plan_id)
        await self._sync_portal()

    # -- subscriptions the super-admin assigns --

    async def _organization_exists(self, organization_id: uuid.UUID) -> None:
        if await self.organization_repository.get_by_id(organization_id) is None:
            raise EntityNotFoundError("Organization", organization_id, code="ORGANIZATION_NOT_FOUND")

    async def _end_manual_subscriptions(self, organization_id: uuid.UUID, now: datetime) -> None:
        for existing in await self.subscription_repository.list_granting_for_organization(
            organization_id
        ):
            if existing.source is SubscriptionSource.MANUAL:
                existing.status = SubscriptionStatus.CANCELED
                existing.canceled_at = now
                existing.ended_at = now
                await self.subscription_repository.update(existing)

    async def assign_manual_subscription(
        self,
        organization_id: uuid.UUID,
        plan_id: uuid.UUID,
        actor_id: uuid.UUID,
        reason: str,
        started_at: Optional[datetime] = None,
        until: Optional[datetime] = None,
        kind: TransactionKind = TransactionKind.MANUAL,
    ) -> Subscription:
        """A subscription with no provider behind it: a client invoiced off platform, or a granted period.

        Refused while the organization pays through the provider: its admin owns that plan,
        and a quota override is the super admin's lever for a paying organization.
        """
        await self._organization_exists(organization_id)
        plan = await self._get_plan(plan_id)
        now = datetime.now(UTC)
        granting = await self.subscription_repository.list_granting_for_organization(organization_id)
        if any(
            s.source is not SubscriptionSource.MANUAL and s.grants_quotas() for s in granting
        ):
            raise BusinessRuleViolation(
                "This organization pays through the payment provider; change its quotas with "
                "an override instead of assigning a plan",
                code="PAID_SUBSCRIPTION_ACTIVE",
            )
        if plan.kind is PlanKind.PLAN:
            await self._end_manual_subscriptions(organization_id, now)
        subscription = await self.subscription_repository.create(
            Subscription(
                organization_id=organization_id,
                plan_id=plan.id,
                status=SubscriptionStatus.ACTIVE,
                source=SubscriptionSource.MANUAL,
                started_at=started_at or now,
                current_period_start=started_at or now,
                current_period_end=until,
            )
        )
        await self.transaction_repository.create(
            BillingTransaction(
                organization_id=organization_id,
                kind=kind,
                provider="manual",
                provider_ids={"subscription": str(subscription.id), "plan": plan.slug},
                amount_cents=0 if kind is TransactionKind.GRANT else plan.price_cents,
                currency=plan.currency,
                status="succeeded",
                period_start=subscription.current_period_start,
                period_end=until,
                reason=reason,
                actor_id=actor_id,
            )
        )
        return subscription

    async def grant_free_period(
        self,
        organization_id: uuid.UUID,
        plan_id: uuid.UUID,
        until: datetime,
        actor_id: uuid.UUID,
        reason: str,
    ) -> Subscription:
        return await self.assign_manual_subscription(
            organization_id, plan_id, actor_id, reason, until=until, kind=TransactionKind.GRANT
        )

    async def end_subscription(
        self, subscription_id: uuid.UUID, actor_id: uuid.UUID, reason: str
    ) -> Subscription:
        """End a manual subscription now; provider-backed ones end through the provider."""
        subscription = await self.subscription_repository.get_by_id(subscription_id)
        if subscription is None:
            raise EntityNotFoundError("Subscription", subscription_id, code="SUBSCRIPTION_NOT_FOUND")
        if subscription.source is not SubscriptionSource.MANUAL:
            raise BusinessRuleViolation(
                "A provider-backed subscription is canceled through the provider",
                code="PROVIDER_SUBSCRIPTION",
            )
        now = datetime.now(UTC)
        subscription.status = SubscriptionStatus.CANCELED
        subscription.canceled_at = now
        subscription.ended_at = now
        saved = await self.subscription_repository.update(subscription)
        await self.transaction_repository.create(
            BillingTransaction(
                organization_id=saved.organization_id,
                kind=TransactionKind.ADJUSTMENT,
                provider="manual",
                provider_ids={"subscription": str(saved.id)},
                status="ended",
                reason=reason,
                actor_id=actor_id,
            )
        )
        return saved

    async def expire_manual_subscriptions(self, now: Optional[datetime] = None) -> int:
        """End manual subscriptions whose period is over; returns how many."""
        now = now or datetime.now(UTC)
        ended = 0
        for subscription in await self.subscription_repository.list_open("manual"):
            if subscription.current_period_end and subscription.current_period_end <= now:
                subscription.status = SubscriptionStatus.CANCELED
                subscription.ended_at = now
                await self.subscription_repository.update(subscription)
                ended += 1
        return ended

    # -- quotas --

    async def set_quota_override(
        self,
        organization_id: uuid.UUID,
        quota: QuotaName,
        value: Optional[int],
        actor_id: uuid.UUID,
        reason: str,
    ) -> OrganizationQuota:
        """value None means unlimited; the change is recorded."""
        await self._organization_exists(organization_id)
        row = await self.quota_repository.get(organization_id) or OrganizationQuota(
            organization_id=organization_id
        )
        _, old = row.override_for(quota)
        row.overrides = {**row.overrides, quota.value: value}
        row.reason = reason
        row.updated_by = actor_id
        saved = await self.quota_repository.save(row)
        await self.quota_repository.add_override_record(
            QuotaOverrideRecord(
                organization_id=organization_id,
                quota=quota,
                old_value=old,
                new_value=value,
                reason=reason,
                actor_id=actor_id,
            )
        )
        return saved

    async def clear_quota_override(
        self, organization_id: uuid.UUID, quota: QuotaName, actor_id: uuid.UUID, reason: str
    ) -> OrganizationQuota:
        await self._organization_exists(organization_id)
        row = await self.quota_repository.get(organization_id)
        if row is None or quota.value not in row.overrides:
            raise EntityNotFoundError("QuotaOverride", quota.value, code="OVERRIDE_NOT_FOUND")
        _, old = row.override_for(quota)
        row.overrides = {k: v for k, v in row.overrides.items() if k != quota.value}
        row.reason = reason
        row.updated_by = actor_id
        saved = await self.quota_repository.save(row)
        await self.quota_repository.add_override_record(
            QuotaOverrideRecord(
                organization_id=organization_id,
                quota=quota,
                old_value=old,
                new_value=None,
                reason=f"cleared: {reason}",
                actor_id=actor_id,
            )
        )
        return saved

    async def reset_usage(
        self, organization_id: uuid.UUID, anchor: datetime, actor_id: uuid.UUID, reason: str
    ) -> int:
        """Forget this window's runs for an organization (disputes); recorded as an adjustment."""
        await self._organization_exists(organization_id)
        start, end = anniversary_window(anchor, datetime.now(UTC))
        removed = await self.usage_repository.clear_window(
            organization_id, EXECUTIONS_METRIC, start, end
        )
        await self.transaction_repository.create(
            BillingTransaction(
                organization_id=organization_id,
                kind=TransactionKind.ADJUSTMENT,
                provider="manual",
                provider_ids={"usage_reset": str(removed)},
                status="succeeded",
                period_start=start,
                period_end=end,
                reason=reason,
                actor_id=actor_id,
            )
        )
        return removed

    async def list_override_records(self, organization_id: uuid.UUID) -> List[QuotaOverrideRecord]:
        await self._organization_exists(organization_id)
        return await self.quota_repository.list_override_records(organization_id)

    async def list_transactions(
        self, organization_id: uuid.UUID, limit: int = 100
    ) -> List[BillingTransaction]:
        return await self.transaction_repository.list_by_organization(organization_id, limit)

    async def list_subscriptions(self, query: OpenSubscriptionQuery) -> Tuple[List[OpenSubscriptionRow], int]:
        """One page of the subscriptions that have not ended, and how many match in all."""
        return await self.subscription_repository.page_open(query)

    async def list_organization_subscriptions(
        self, organization_id: uuid.UUID
    ) -> List[Subscription]:
        """The organization's subscriptions that have not ended, newest first."""
        await self._organization_exists(organization_id)
        return await self.subscription_repository.list_granting_for_organization(organization_id)
