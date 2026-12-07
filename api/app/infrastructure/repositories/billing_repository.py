# api/app/infrastructure/repositories/billing_repository.py

"""SQLAlchemy repositories for billing settings, plans, subscriptions, org quotas, usage and live counts."""

import uuid
from datetime import UTC, datetime
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import case, delete, func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.interfaces import EventBus
from app.application.services.billing_access_service import BillingAccessService
from app.application.services.billing_account_service import BillingAccountService
from app.application.services.billing_admin_service import BillingAdminService
from app.application.services.billing_sync_service import BillingSyncService
from app.application.services.organization_admin_notifier import OrganizationAdminNotifier
from app.application.services.quota_service import QuotaService
from app.domain.billing.provider import BillingProvider
from app.domain.billing.models import (
    BillingInterval,
    BillingPlan,
    BillingSettings,
    BillingTransaction,
    OrganizationQuota,
    PlanKind,
    PlanQuotas,
    ProviderEvent,
    ProviderEventStatus,
    QuotaName,
    GRANTING_STATUSES,
    OpenSubscriptionQuery,
    OpenSubscriptionRow,
    QuotaOverrideRecord,
    RunCredit,
    RunCreditKind,
    RunRollover,
    Subscription,
    SubscriptionSource,
    REVENUE_KINDS,
    REVERSAL_KINDS,
    SubscriptionStatus,
    TransactionKind,
    UsageRecord,
)
from app.domain.billing.repository import (
    BillingPlanRepository,
    BillingSettingsRepository,
    BillingTransactionRepository,
    OrganizationQuotaRepository,
    ProviderEventRepository,
    QuotaCounter,
    RunCreditRepository,
    SubscriptionRepository,
    UsageRepository,
)
from app.domain.organization.repository import OrganizationRepository
from app.infrastructure.persistence.models import (
    BillingPlanModel,
    BillingSettingsModel,
    OrganizationModel,
    BillingTransactionModel,
    OrganizationQuotaModel,
    ProviderEventModel,
    OrgFileModel,
    ProviderCredentialModel,
    QuotaOverrideRecordModel,
    RunCreditModel,
    SubscriptionModel,
    UsageRecordModel,
    UserModel,
    WorkflowModel,
)
from app.infrastructure.repositories.notification_repository import SQLAlchemyNotificationRepository
from app.infrastructure.repositories.organization_repository import SQLAlchemyUserRepository


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class SQLAlchemyBillingSettingsRepository(BillingSettingsRepository):
    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _to_domain(model: BillingSettingsModel) -> BillingSettings:
        return BillingSettings(
            id=model.id,
            enabled=model.enabled,
            enabled_at=model.enabled_at,
            quota_grace_hours=model.quota_grace_hours,
            access_grace_days=model.access_grace_days,
            pricing_banner_title=model.pricing_banner_title,
            pricing_banner_text=model.pricing_banner_text,
            usage_name=model.usage_name,
            usage_name_plural=model.usage_name_plural,
            run_rollover=RunRollover(model.run_rollover),
            run_rollover_cap=model.run_rollover_cap,
            run_pack_expiry_months=model.run_pack_expiry_months,
            portal_configuration_id=model.portal_configuration_id,
            updated_by=model.updated_by,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    async def _first(self) -> Optional[BillingSettingsModel]:
        result = await self.session.execute(
            select(BillingSettingsModel).order_by(BillingSettingsModel.created_at).limit(1)
        )
        return result.scalars().first()

    async def get(self) -> Optional[BillingSettings]:
        model = await self._first()
        return self._to_domain(model) if model else None

    async def save(self, settings: BillingSettings) -> BillingSettings:
        """Write onto the deployment's single row, creating it on first save."""
        model = await self._first()
        if model is None:
            model = BillingSettingsModel(id=settings.id)
            self.session.add(model)
        model.enabled = settings.enabled
        model.enabled_at = settings.enabled_at
        model.quota_grace_hours = settings.quota_grace_hours
        model.access_grace_days = settings.access_grace_days
        model.pricing_banner_title = settings.pricing_banner_title
        model.pricing_banner_text = settings.pricing_banner_text
        model.usage_name = settings.usage_name
        model.usage_name_plural = settings.usage_name_plural
        model.run_rollover = settings.run_rollover.value
        model.run_rollover_cap = settings.run_rollover_cap
        model.run_pack_expiry_months = settings.run_pack_expiry_months
        model.portal_configuration_id = settings.portal_configuration_id
        model.updated_by = settings.updated_by
        await self.session.commit()
        return self._to_domain(model)


class SQLAlchemyBillingPlanRepository(BillingPlanRepository):
    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _to_domain(model: BillingPlanModel) -> BillingPlan:
        return BillingPlan(
            id=model.id,
            name=model.name,
            slug=model.slug,
            kind=PlanKind(model.kind),
            description=model.description,
            price_cents=model.price_cents,
            currency=model.currency,
            interval=BillingInterval(model.interval),
            quotas=PlanQuotas(**(model.quotas or {})),
            is_active=model.is_active,
            trial_days=model.trial_days,
            sort_order=model.sort_order,
            provider_product_id=model.provider_product_id,
            provider_price_id=model.provider_price_id,
            annual_price_cents=model.annual_price_cents,
            provider_annual_price_id=model.provider_annual_price_id,
            color=model.color,
            color_text=model.color_text,
            color_button=model.color_button,
            color_button_text=model.color_button_text,
            highlight=model.highlight,
            plan_metadata=model.plan_metadata or {},
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    @staticmethod
    def _apply(model: BillingPlanModel, plan: BillingPlan) -> None:
        model.name = plan.name
        model.slug = plan.slug
        model.kind = plan.kind.value
        model.description = plan.description
        model.price_cents = plan.price_cents
        model.currency = plan.currency
        model.interval = plan.interval.value
        model.quotas = plan.quotas.model_dump()
        model.is_active = plan.is_active
        model.trial_days = plan.trial_days
        model.sort_order = plan.sort_order
        model.provider_product_id = plan.provider_product_id
        model.provider_price_id = plan.provider_price_id
        model.annual_price_cents = plan.annual_price_cents
        model.provider_annual_price_id = plan.provider_annual_price_id
        model.color = plan.color
        model.color_text = plan.color_text
        model.color_button = plan.color_button
        model.color_button_text = plan.color_button_text
        model.highlight = plan.highlight
        model.plan_metadata = dict(plan.plan_metadata)

    async def create(self, plan: BillingPlan) -> BillingPlan:
        model = BillingPlanModel(id=plan.id)
        self._apply(model, plan)
        self.session.add(model)
        await self.session.commit()
        return self._to_domain(model)

    async def get_by_id(self, plan_id: uuid.UUID) -> Optional[BillingPlan]:
        model = await self.session.get(BillingPlanModel, plan_id)
        return self._to_domain(model) if model else None

    async def get_by_slug(self, slug: str) -> Optional[BillingPlan]:
        result = await self.session.execute(
            select(BillingPlanModel).where(BillingPlanModel.slug == slug)
        )
        model = result.scalars().first()
        return self._to_domain(model) if model else None

    async def get_free(self) -> Optional[BillingPlan]:
        result = await self.session.execute(
            select(BillingPlanModel)
            .where(BillingPlanModel.is_active.is_(True))
            .where(BillingPlanModel.price_cents == 0)
            .where(BillingPlanModel.kind == PlanKind.PLAN.value)
            .order_by(BillingPlanModel.sort_order)
            .limit(1)
        )
        model = result.scalars().first()
        return self._to_domain(model) if model else None

    async def list(self, active_only: bool = True) -> List[BillingPlan]:
        stmt = select(BillingPlanModel).order_by(
            BillingPlanModel.sort_order, BillingPlanModel.price_cents
        )
        if active_only:
            stmt = stmt.where(BillingPlanModel.is_active.is_(True))
        result = await self.session.execute(stmt)
        return [self._to_domain(m) for m in result.scalars().all()]

    async def update(self, plan: BillingPlan) -> BillingPlan:
        model = await self.session.get(BillingPlanModel, plan.id)
        if model is None:
            raise ValueError(f"Billing plan {plan.id} not found")
        self._apply(model, plan)
        await self.session.commit()
        return self._to_domain(model)

    async def delete(self, plan_id: uuid.UUID) -> None:
        await self.session.execute(delete(BillingPlanModel).where(BillingPlanModel.id == plan_id))
        await self.session.commit()


class SQLAlchemySubscriptionRepository(SubscriptionRepository):
    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _to_domain(model: SubscriptionModel) -> Subscription:
        return Subscription(
            id=model.id,
            organization_id=model.organization_id,
            plan_id=model.plan_id,
            status=SubscriptionStatus(model.status),
            source=SubscriptionSource(model.source),
            provider_customer_id=model.provider_customer_id,
            provider_subscription_id=model.provider_subscription_id,
            started_at=model.started_at,
            trial_end=model.trial_end,
            current_period_start=model.current_period_start,
            current_period_end=model.current_period_end,
            cancel_at_period_end=model.cancel_at_period_end,
            canceled_at=model.canceled_at,
            ended_at=model.ended_at,
            synced_at=model.synced_at,
            billing_interval=BillingInterval(model.billing_interval) if model.billing_interval else None,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    @staticmethod
    def _apply(model: SubscriptionModel, sub: Subscription) -> None:
        model.organization_id = sub.organization_id
        model.plan_id = sub.plan_id
        model.status = sub.status.value
        model.source = sub.source.value
        model.provider_customer_id = sub.provider_customer_id
        model.provider_subscription_id = sub.provider_subscription_id
        model.started_at = sub.started_at
        model.trial_end = sub.trial_end
        model.current_period_start = sub.current_period_start
        model.current_period_end = sub.current_period_end
        model.cancel_at_period_end = sub.cancel_at_period_end
        model.canceled_at = sub.canceled_at
        model.ended_at = sub.ended_at
        model.synced_at = sub.synced_at
        model.billing_interval = sub.billing_interval.value if sub.billing_interval else None

    async def create(self, subscription: Subscription) -> Subscription:
        model = SubscriptionModel(id=subscription.id)
        self._apply(model, subscription)
        self.session.add(model)
        await self.session.commit()
        return self._to_domain(model)

    async def get_by_id(self, subscription_id: uuid.UUID) -> Optional[Subscription]:
        model = await self.session.get(SubscriptionModel, subscription_id)
        return self._to_domain(model) if model else None

    async def get_current_for_organization(
        self, organization_id: uuid.UUID
    ) -> Optional[Subscription]:
        result = await self.session.execute(
            select(SubscriptionModel)
            .where(SubscriptionModel.organization_id == organization_id)
            .where(SubscriptionModel.ended_at.is_(None))
            .order_by(SubscriptionModel.started_at.desc())
            .limit(1)
        )
        model = result.scalars().first()
        return self._to_domain(model) if model else None

    async def get_by_provider_subscription_id(
        self, provider: str, provider_subscription_id: str
    ) -> Optional[Subscription]:
        result = await self.session.execute(
            select(SubscriptionModel)
            .where(SubscriptionModel.source == provider)
            .where(SubscriptionModel.provider_subscription_id == provider_subscription_id)
        )
        model = result.scalars().first()
        return self._to_domain(model) if model else None

    async def list_open(self, provider: str) -> List[Subscription]:
        result = await self.session.execute(
            select(SubscriptionModel)
            .where(SubscriptionModel.source == provider)
            .where(SubscriptionModel.ended_at.is_(None))
            .order_by(SubscriptionModel.started_at)
        )
        return [self._to_domain(m) for m in result.scalars().all()]

    async def list_granting_for_organization(
        self, organization_id: uuid.UUID
    ) -> List[Subscription]:
        result = await self.session.execute(
            select(SubscriptionModel)
            .where(SubscriptionModel.organization_id == organization_id)
            .where(SubscriptionModel.ended_at.is_(None))
            .order_by(SubscriptionModel.started_at.desc())
        )
        return [self._to_domain(m) for m in result.scalars().all()]

    async def latest_by_source(
        self, organization_id: uuid.UUID, source: SubscriptionSource
    ) -> Optional[Subscription]:
        result = await self.session.execute(
            select(SubscriptionModel)
            .where(SubscriptionModel.organization_id == organization_id)
            .where(SubscriptionModel.source == source.value)
            .order_by(SubscriptionModel.started_at.desc())
            .limit(1)
        )
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model else None

    async def latest_by_customer(
        self, provider: str, provider_customer_id: str
    ) -> Optional[Subscription]:
        result = await self.session.execute(
            select(SubscriptionModel)
            .where(SubscriptionModel.source == provider)
            .where(SubscriptionModel.provider_customer_id == provider_customer_id)
            .order_by(SubscriptionModel.started_at.desc())
            .limit(1)
        )
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model else None

    async def latest_base_subscription(self, organization_id: uuid.UUID) -> Optional[Subscription]:
        result = await self.session.execute(
            select(SubscriptionModel)
            .join(BillingPlanModel, BillingPlanModel.id == SubscriptionModel.plan_id)
            .where(SubscriptionModel.organization_id == organization_id)
            .where(BillingPlanModel.kind == PlanKind.PLAN.value)
            .where(SubscriptionModel.status != SubscriptionStatus.INCOMPLETE.value)
            .order_by(SubscriptionModel.started_at.desc())
            .limit(1)
        )
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model else None

    async def page_open(self, query: OpenSubscriptionQuery) -> Tuple[List[OpenSubscriptionRow], int]:
        matching = (
            select(SubscriptionModel, OrganizationModel.name)
            .join(OrganizationModel, OrganizationModel.id == SubscriptionModel.organization_id)
            .join(BillingPlanModel, BillingPlanModel.id == SubscriptionModel.plan_id)
            .where(SubscriptionModel.ended_at.is_(None))
        )
        if query.search:
            matching = matching.where(OrganizationModel.name.ilike(f"%{_escape_like(query.search)}%", escape="\\"))
        if query.status == "inactive":
            matching = matching.where(SubscriptionModel.status.not_in([s.value for s in GRANTING_STATUSES]))
        elif query.status:
            matching = matching.where(SubscriptionModel.status == query.status.value)
        if query.plan_id:
            matching = matching.where(SubscriptionModel.plan_id == query.plan_id)

        total = await self.session.scalar(select(func.count()).select_from(matching.subquery()))
        column = {
            "organization": func.lower(OrganizationModel.name),
            "plan": func.lower(BillingPlanModel.name),
            "status": SubscriptionModel.status,
            "started_at": SubscriptionModel.started_at,
            "current_period_end": SubscriptionModel.current_period_end,
        }[query.sort_by]
        order = column.desc().nulls_last() if query.descending else column.asc().nulls_last()
        result = await self.session.execute(
            matching.order_by(order, SubscriptionModel.id).offset(query.skip).limit(query.limit)
        )
        rows = [
            OpenSubscriptionRow(subscription=self._to_domain(model), organization_name=name)
            for model, name in result.all()
        ]
        return rows, int(total or 0)

    async def open_counts_by_plan(self) -> Dict[uuid.UUID, int]:
        result = await self.session.execute(
            select(SubscriptionModel.plan_id, func.count())
            .where(SubscriptionModel.ended_at.is_(None))
            .group_by(SubscriptionModel.plan_id)
        )
        return {plan_id: int(n) for plan_id, n in result.all()}

    async def open_counts_by_status(self) -> Dict[SubscriptionStatus, int]:
        result = await self.session.execute(
            select(SubscriptionModel.status, func.count())
            .where(SubscriptionModel.ended_at.is_(None))
            .group_by(SubscriptionModel.status)
        )
        return {SubscriptionStatus(status): int(n) for status, n in result.all()}

    async def open_organization_ids_for_plan(self, plan_id: uuid.UUID) -> List[uuid.UUID]:
        result = await self.session.execute(
            select(SubscriptionModel.organization_id)
            .where(SubscriptionModel.plan_id == plan_id, SubscriptionModel.ended_at.is_(None))
            .distinct()
        )
        return list(result.scalars().all())

    async def count_for_plan(self, plan_id: uuid.UUID) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(SubscriptionModel).where(SubscriptionModel.plan_id == plan_id)
        )
        return int(result.scalar_one())

    async def update(self, subscription: Subscription) -> Subscription:
        model = await self.session.get(SubscriptionModel, subscription.id)
        if model is None:
            raise ValueError(f"Subscription {subscription.id} not found")
        self._apply(model, subscription)
        await self.session.commit()
        return self._to_domain(model)


class SQLAlchemyProviderEventRepository(ProviderEventRepository):
    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _to_domain(m: ProviderEventModel) -> ProviderEvent:
        return ProviderEvent(
            id=m.id,
            provider=m.provider,
            event_id=m.event_id,
            event_type=m.event_type,
            payload=dict(m.payload or {}),
            status=ProviderEventStatus(m.status),
            error=m.error,
            subscription_id=m.subscription_id,
            received_at=m.received_at,
            processed_at=m.processed_at,
        )

    async def record(self, event: ProviderEvent) -> bool:
        result = await self.session.execute(
            pg_insert(ProviderEventModel)
            .values(
                id=event.id,
                provider=event.provider,
                event_id=event.event_id,
                event_type=event.event_type,
                payload=event.payload,
                status=event.status.value,
                error=event.error,
                subscription_id=event.subscription_id,
                received_at=event.received_at,
                processed_at=event.processed_at,
            )
            .on_conflict_do_nothing(constraint="uix_provider_event")
        )
        await self.session.commit()
        return bool(result.rowcount)

    async def mark(
        self,
        provider: str,
        event_id: str,
        status: ProviderEventStatus,
        error: Optional[str] = None,
        subscription_id: Optional[uuid.UUID] = None,
    ) -> None:
        await self.session.execute(
            update(ProviderEventModel)
            .where(ProviderEventModel.provider == provider)
            .where(ProviderEventModel.event_id == event_id)
            .values(
                status=status.value,
                error=error,
                subscription_id=subscription_id,
                processed_at=datetime.now(UTC),
            )
        )
        await self.session.commit()

    async def get(self, provider: str, event_id: str) -> Optional[ProviderEvent]:
        result = await self.session.execute(
            select(ProviderEventModel)
            .where(ProviderEventModel.provider == provider)
            .where(ProviderEventModel.event_id == event_id)
        )
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model else None

    async def list_failed(self, provider: str) -> List[ProviderEvent]:
        result = await self.session.execute(
            select(ProviderEventModel)
            .where(ProviderEventModel.provider == provider)
            .where(ProviderEventModel.status == ProviderEventStatus.FAILED.value)
            .order_by(ProviderEventModel.received_at)
        )
        return [self._to_domain(m) for m in result.scalars().all()]

    async def list_unlinked(self, provider: str) -> List[ProviderEvent]:
        result = await self.session.execute(
            select(ProviderEventModel)
            .where(ProviderEventModel.provider == provider)
            .where(ProviderEventModel.status == ProviderEventStatus.UNLINKED.value)
            .order_by(ProviderEventModel.received_at)
        )
        return [self._to_domain(m) for m in result.scalars().all()]


class SQLAlchemyBillingTransactionRepository(BillingTransactionRepository):
    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _to_domain(m: BillingTransactionModel) -> BillingTransaction:
        return BillingTransaction(
            id=m.id,
            organization_id=m.organization_id,
            kind=TransactionKind(m.kind),
            provider=m.provider,
            provider_ids={str(k): str(v) for k, v in (m.provider_ids or {}).items()},
            amount_cents=m.amount_cents,
            currency=m.currency,
            status=m.status,
            period_start=m.period_start,
            period_end=m.period_end,
            receipt_url=m.receipt_url,
            reason=m.reason,
            actor_id=m.actor_id,
            occurred_at=m.occurred_at,
            created_at=m.created_at,
        )

    async def create(self, transaction: BillingTransaction) -> BillingTransaction:
        model = BillingTransactionModel(
            id=transaction.id,
            organization_id=transaction.organization_id,
            kind=transaction.kind.value,
            provider=transaction.provider,
            provider_ids=dict(transaction.provider_ids),
            amount_cents=transaction.amount_cents,
            currency=transaction.currency,
            status=transaction.status,
            period_start=transaction.period_start,
            period_end=transaction.period_end,
            receipt_url=transaction.receipt_url,
            reason=transaction.reason,
            actor_id=transaction.actor_id,
            occurred_at=transaction.occurred_at,
        )
        self.session.add(model)
        await self.session.commit()
        return self._to_domain(model)

    async def exists(self, provider: str, provider_object_id: str) -> bool:
        result = await self.session.execute(
            select(func.count())
            .select_from(BillingTransactionModel)
            .where(BillingTransactionModel.provider == provider)
            .where(BillingTransactionModel.provider_ids["object"].as_string() == provider_object_id)
        )
        return bool(result.scalar())

    async def get_by_provider_object(
        self, provider: str, provider_object_id: str
    ) -> Optional[BillingTransaction]:
        result = await self.session.execute(
            select(BillingTransactionModel)
            .where(BillingTransactionModel.provider == provider)
            .where(BillingTransactionModel.provider_ids["object"].as_string() == provider_object_id)
            .order_by(BillingTransactionModel.created_at.desc())
            .limit(1)
        )
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model else None

    async def update(self, transaction: BillingTransaction) -> BillingTransaction:
        model = await self.session.get(BillingTransactionModel, transaction.id)
        if model is None:
            raise ValueError(f"Billing transaction {transaction.id} not found")
        model.status = transaction.status
        model.amount_cents = transaction.amount_cents
        model.receipt_url = transaction.receipt_url
        model.reason = transaction.reason
        await self.session.commit()
        return self._to_domain(model)

    async def list_by_organization(
        self, organization_id: uuid.UUID, limit: int = 100
    ) -> List[BillingTransaction]:
        result = await self.session.execute(
            select(BillingTransactionModel)
            .where(BillingTransactionModel.organization_id == organization_id)
            .order_by(BillingTransactionModel.occurred_at.desc())
            .limit(limit)
        )
        return [self._to_domain(m) for m in result.scalars().all()]

    async def net_revenue_since(self, since: datetime) -> Dict[str, int]:
        signed = case(
            (BillingTransactionModel.kind.in_(REVERSAL_KINDS), -BillingTransactionModel.amount_cents),
            else_=BillingTransactionModel.amount_cents,
        )
        result = await self.session.execute(
            select(BillingTransactionModel.currency, func.sum(signed))
            .where(
                BillingTransactionModel.status == "succeeded",
                BillingTransactionModel.kind.in_(REVENUE_KINDS + REVERSAL_KINDS),
                BillingTransactionModel.occurred_at >= since,
            )
            .group_by(BillingTransactionModel.currency)
        )
        return {currency: int(total or 0) for currency, total in result.all()}


class SQLAlchemyOrganizationQuotaRepository(OrganizationQuotaRepository):
    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _to_domain(model: OrganizationQuotaModel) -> OrganizationQuota:
        return OrganizationQuota(
            id=model.id,
            organization_id=model.organization_id,
            overrides=dict(model.overrides or {}),
            grace_until={
                k: datetime.fromisoformat(v) for k, v in (model.grace_until or {}).items()
            },
            access_grace_until=model.access_grace_until,
            reason=model.reason,
            updated_by=model.updated_by,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    @staticmethod
    def _grace_json(quota: OrganizationQuota) -> Dict[str, Any]:
        return {k: v.isoformat() for k, v in quota.grace_until.items()}

    async def get(self, organization_id: uuid.UUID) -> Optional[OrganizationQuota]:
        result = await self.session.execute(
            select(OrganizationQuotaModel).where(
                OrganizationQuotaModel.organization_id == organization_id
            )
        )
        model = result.scalars().first()
        return self._to_domain(model) if model else None

    async def save(self, quota: OrganizationQuota) -> OrganizationQuota:
        result = await self.session.execute(
            select(OrganizationQuotaModel).where(
                OrganizationQuotaModel.organization_id == quota.organization_id
            )
        )
        model = result.scalars().first()
        if model is None:
            model = OrganizationQuotaModel(id=quota.id, organization_id=quota.organization_id)
            self.session.add(model)
        model.overrides = dict(quota.overrides)
        model.grace_until = self._grace_json(quota)
        model.access_grace_until = quota.access_grace_until
        model.reason = quota.reason
        model.updated_by = quota.updated_by
        await self.session.commit()
        return self._to_domain(model)

    async def lock(self, organization_id: uuid.UUID) -> OrganizationQuota:
        await self.session.execute(
            pg_insert(OrganizationQuotaModel)
            .values(
                id=uuid.uuid4(),
                organization_id=organization_id,
                overrides={},
                grace_until={},
            )
            .on_conflict_do_nothing(index_elements=["organization_id"])
        )
        result = await self.session.execute(
            select(OrganizationQuotaModel)
            .where(OrganizationQuotaModel.organization_id == organization_id)
            .with_for_update()
        )
        return self._to_domain(result.scalars().one())

    async def add_override_record(self, record: QuotaOverrideRecord) -> QuotaOverrideRecord:
        model = QuotaOverrideRecordModel(
            id=record.id,
            organization_id=record.organization_id,
            quota=record.quota.value,
            old_value=record.old_value,
            new_value=record.new_value,
            reason=record.reason,
            actor_id=record.actor_id,
        )
        self.session.add(model)
        await self.session.commit()
        return self._record_to_domain(model)

    @staticmethod
    def _record_to_domain(m: QuotaOverrideRecordModel) -> QuotaOverrideRecord:
        return QuotaOverrideRecord(
            id=m.id,
            organization_id=m.organization_id,
            quota=QuotaName(m.quota),
            old_value=m.old_value,
            new_value=m.new_value,
            reason=m.reason,
            actor_id=m.actor_id,
            created_at=m.created_at,
        )

    async def list_override_records(
        self, organization_id: uuid.UUID
    ) -> List[QuotaOverrideRecord]:
        result = await self.session.execute(
            select(QuotaOverrideRecordModel)
            .where(QuotaOverrideRecordModel.organization_id == organization_id)
            .order_by(QuotaOverrideRecordModel.created_at.desc())
        )
        return [self._record_to_domain(m) for m in result.scalars().all()]


class SQLAlchemyRunCreditRepository(RunCreditRepository):
    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _to_domain(model: RunCreditModel) -> RunCredit:
        return RunCredit(
            id=model.id,
            organization_id=model.organization_id,
            kind=RunCreditKind(model.kind),
            runs=model.runs,
            used=model.used,
            expires_at=model.expires_at,
            window_start=model.window_start,
            plan_id=model.plan_id,
            provider_ref=model.provider_ref,
            revoked_at=model.revoked_at,
            created_at=model.created_at,
        )

    async def create(self, credit: RunCredit) -> RunCredit:
        model = RunCreditModel(
            id=credit.id,
            organization_id=credit.organization_id,
            kind=credit.kind.value,
            runs=credit.runs,
            used=credit.used,
            expires_at=credit.expires_at,
            window_start=credit.window_start,
            plan_id=credit.plan_id,
            provider_ref=credit.provider_ref,
            revoked_at=credit.revoked_at,
            created_at=credit.created_at,
        )
        self.session.add(model)
        await self.session.commit()
        return self._to_domain(model)

    async def update(self, credit: RunCredit) -> RunCredit:
        model = await self.session.get(RunCreditModel, credit.id)
        if model is None:
            raise ValueError(f"Run credit {credit.id} not found")
        model.used = credit.used
        model.revoked_at = credit.revoked_at
        await self.session.commit()
        return self._to_domain(model)

    async def get_by_provider_ref(self, provider_ref: str) -> Optional[RunCredit]:
        result = await self.session.execute(
            select(RunCreditModel).where(RunCreditModel.provider_ref == provider_ref)
        )
        model = result.scalars().first()
        return self._to_domain(model) if model else None

    async def list_usable(self, organization_id: uuid.UUID, now: datetime) -> List[RunCredit]:
        result = await self.session.execute(
            select(RunCreditModel)
            .where(RunCreditModel.organization_id == organization_id)
            .where(RunCreditModel.revoked_at.is_(None))
            .where(RunCreditModel.used < RunCreditModel.runs)
            .where((RunCreditModel.expires_at.is_(None)) | (RunCreditModel.expires_at > now))
            .order_by(
                (RunCreditModel.kind != RunCreditKind.ROLLOVER.value),
                RunCreditModel.expires_at.asc().nulls_last(),
                RunCreditModel.created_at,
            )
        )
        return [self._to_domain(m) for m in result.scalars().all()]

    async def latest_rollover(self, organization_id: uuid.UUID) -> Optional[RunCredit]:
        result = await self.session.execute(
            select(RunCreditModel)
            .where(RunCreditModel.organization_id == organization_id)
            .where(RunCreditModel.kind == RunCreditKind.ROLLOVER.value)
            .order_by(RunCreditModel.window_start.desc().nulls_last())
            .limit(1)
        )
        model = result.scalars().first()
        return self._to_domain(model) if model else None


class SQLAlchemyUsageRepository(UsageRepository):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def record(self, usage: UsageRecord) -> bool:
        result = await self.session.execute(
            pg_insert(UsageRecordModel)
            .values(
                id=usage.id,
                organization_id=usage.organization_id,
                metric=usage.metric,
                instance_id=usage.instance_id,
                quantity=usage.quantity,
                window_start=usage.window_start,
                recorded_at=usage.recorded_at,
            )
            .on_conflict_do_nothing(constraint="uix_usage_org_metric_instance")
        )
        return bool(result.rowcount)

    async def count(
        self,
        organization_id: uuid.UUID,
        metric: str,
        window_start: datetime,
        window_end: datetime,
    ) -> int:
        result = await self.session.execute(
            select(func.coalesce(func.sum(UsageRecordModel.quantity), 0))
            .where(UsageRecordModel.organization_id == organization_id)
            .where(UsageRecordModel.metric == metric)
            .where(UsageRecordModel.recorded_at >= window_start)
            .where(UsageRecordModel.recorded_at < window_end)
        )
        return int(result.scalar() or 0)

    async def clear_window(
        self,
        organization_id: uuid.UUID,
        metric: str,
        window_start: datetime,
        window_end: datetime,
    ) -> int:
        result = await self.session.execute(
            delete(UsageRecordModel)
            .where(UsageRecordModel.organization_id == organization_id)
            .where(UsageRecordModel.metric == metric)
            .where(UsageRecordModel.recorded_at >= window_start)
            .where(UsageRecordModel.recorded_at < window_end)
        )
        await self.session.commit()
        return int(result.rowcount or 0)


class SQLAlchemyQuotaCounter(QuotaCounter):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def _scalar_int(self, stmt: Any) -> int:
        result = await self.session.execute(stmt)
        return int(result.scalar() or 0)

    async def count_users(self, organization_id: uuid.UUID) -> int:
        return await self._scalar_int(
            select(func.count())
            .select_from(UserModel)
            .where(UserModel.organization_id == organization_id)
            .where(UserModel.is_active.is_(True))
        )

    async def count_workflows(self, organization_id: uuid.UUID) -> int:
        return await self._scalar_int(
            select(func.count())
            .select_from(WorkflowModel)
            .where(WorkflowModel.organization_id == organization_id)
        )

    async def storage_bytes(self, organization_id: uuid.UUID) -> int:
        return await self._scalar_int(
            select(func.coalesce(func.sum(OrgFileModel.file_size), 0)).where(
                OrgFileModel.organization_id == organization_id
            )
        )

    async def count_providers(self, organization_id: uuid.UUID) -> int:
        return await self._scalar_int(
            select(func.count(func.distinct(ProviderCredentialModel.provider_slug)))
            .where(ProviderCredentialModel.organization_id == organization_id)
            .where(ProviderCredentialModel.is_active.is_(True))
        )


def quota_service_for_session(
    session: AsyncSession, organization_repository: OrganizationRepository
) -> QuotaService:
    """A QuotaService whose repositories all ride the given session."""
    return QuotaService(
        settings_repository=SQLAlchemyBillingSettingsRepository(session),
        plan_repository=SQLAlchemyBillingPlanRepository(session),
        subscription_repository=SQLAlchemySubscriptionRepository(session),
        quota_repository=SQLAlchemyOrganizationQuotaRepository(session),
        usage_repository=SQLAlchemyUsageRepository(session),
        counter=SQLAlchemyQuotaCounter(session),
        organization_repository=organization_repository,
        credit_repository=SQLAlchemyRunCreditRepository(session),
    )


def billing_sync_service_for_session(
    session: AsyncSession, provider: BillingProvider, event_bus: Optional[EventBus] = None
) -> BillingSyncService:
    """A BillingSyncService whose repositories all ride the given session."""
    return BillingSyncService(
        provider=provider,
        subscription_repository=SQLAlchemySubscriptionRepository(session),
        plan_repository=SQLAlchemyBillingPlanRepository(session),
        event_repository=SQLAlchemyProviderEventRepository(session),
        transaction_repository=SQLAlchemyBillingTransactionRepository(session),
        event_bus=event_bus,
        credit_repository=SQLAlchemyRunCreditRepository(session),
        settings_repository=SQLAlchemyBillingSettingsRepository(session),
    )


def billing_admin_service_for_session(
    session: AsyncSession,
    organization_repository: OrganizationRepository,
    provider: Optional[BillingProvider],
    stripe_configured: bool,
    event_bus: Optional[EventBus] = None,
) -> BillingAdminService:
    """A BillingAdminService whose repositories all ride the given session."""
    return BillingAdminService(
        settings_repository=SQLAlchemyBillingSettingsRepository(session),
        plan_repository=SQLAlchemyBillingPlanRepository(session),
        subscription_repository=SQLAlchemySubscriptionRepository(session),
        transaction_repository=SQLAlchemyBillingTransactionRepository(session),
        quota_repository=SQLAlchemyOrganizationQuotaRepository(session),
        usage_repository=SQLAlchemyUsageRepository(session),
        organization_repository=organization_repository,
        provider=provider,
        stripe_configured=stripe_configured,
        notify_organization=(
            OrganizationAdminNotifier(
                SQLAlchemyNotificationRepository(session), SQLAlchemyUserRepository(session), event_bus
            )
            if event_bus is not None
            else None
        ),
    )


def billing_account_service_for_session(
    session: AsyncSession,
    organization_repository: OrganizationRepository,
    provider: Optional[BillingProvider],
    frontend_url: str,
    event_bus: Optional[EventBus] = None,
) -> BillingAccountService:
    """A BillingAccountService whose repositories all ride the given session."""
    return BillingAccountService(
        settings_repository=SQLAlchemyBillingSettingsRepository(session),
        plan_repository=SQLAlchemyBillingPlanRepository(session),
        subscription_repository=SQLAlchemySubscriptionRepository(session),
        transaction_repository=SQLAlchemyBillingTransactionRepository(session),
        usage_repository=SQLAlchemyUsageRepository(session),
        organization_repository=organization_repository,
        quota_service=quota_service_for_session(session, organization_repository),
        sync_service=(
            billing_sync_service_for_session(session, provider, event_bus) if provider else None
        ),
        provider=provider,
        frontend_url=frontend_url,
        access_service=billing_access_service_for_session(session, organization_repository),
    )


def billing_access_service_for_session(
    session: AsyncSession, organization_repository: OrganizationRepository
) -> BillingAccessService:
    """A BillingAccessService whose repositories all ride the given session."""
    return BillingAccessService(
        settings_repository=SQLAlchemyBillingSettingsRepository(session),
        subscription_repository=SQLAlchemySubscriptionRepository(session),
        plan_repository=SQLAlchemyBillingPlanRepository(session),
        quota_repository=SQLAlchemyOrganizationQuotaRepository(session),
        organization_repository=organization_repository,
    )
