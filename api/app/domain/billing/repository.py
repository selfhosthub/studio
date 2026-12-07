# api/app/domain/billing/repository.py

"""Repository interfaces for billing settings, plans, subscriptions, org quotas and usage."""

import uuid
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from app.domain.billing.models import (
    BillingPlan,
    BillingSettings,
    BillingTransaction,
    OrganizationQuota,
    ProviderEvent,
    ProviderEventStatus,
    OpenSubscriptionQuery,
    OpenSubscriptionRow,
    QuotaOverrideRecord,
    RunCredit,
    Subscription,
    SubscriptionSource,
    SubscriptionStatus,
    UsageRecord,
)


class BillingSettingsRepository(ABC):
    @abstractmethod
    async def get(self) -> Optional[BillingSettings]: ...

    @abstractmethod
    async def save(self, settings: BillingSettings) -> BillingSettings: ...


class BillingPlanRepository(ABC):
    @abstractmethod
    async def create(self, plan: BillingPlan) -> BillingPlan: ...

    @abstractmethod
    async def get_by_id(self, plan_id: uuid.UUID) -> Optional[BillingPlan]: ...

    @abstractmethod
    async def get_by_slug(self, slug: str) -> Optional[BillingPlan]: ...

    @abstractmethod
    async def get_free(self) -> Optional[BillingPlan]:
        """The active $0 base plan, the fallback for an organization without a paid plan."""
        ...

    @abstractmethod
    async def list(self, active_only: bool = True) -> List[BillingPlan]: ...

    @abstractmethod
    async def update(self, plan: BillingPlan) -> BillingPlan: ...

    @abstractmethod
    async def delete(self, plan_id: uuid.UUID) -> None: ...


class SubscriptionRepository(ABC):
    @abstractmethod
    async def create(self, subscription: Subscription) -> Subscription: ...

    @abstractmethod
    async def get_by_id(self, subscription_id: uuid.UUID) -> Optional[Subscription]: ...

    @abstractmethod
    async def get_current_for_organization(
        self, organization_id: uuid.UUID
    ) -> Optional[Subscription]:
        """The newest subscription that has not ended."""
        ...

    @abstractmethod
    async def get_by_provider_subscription_id(
        self, provider: str, provider_subscription_id: str
    ) -> Optional[Subscription]: ...

    @abstractmethod
    async def list_open(self, provider: str) -> List[Subscription]:
        """Subscriptions from the provider that have not ended."""
        ...

    @abstractmethod
    async def list_granting_for_organization(
        self, organization_id: uuid.UUID
    ) -> List[Subscription]:
        """Every subscription of the organization that has not ended, newest first."""
        ...

    @abstractmethod
    async def latest_by_source(
        self, organization_id: uuid.UUID, source: SubscriptionSource
    ) -> Optional[Subscription]:
        """The organization's most recently started subscription from a source, ended or not."""
        ...

    @abstractmethod
    async def latest_by_customer(
        self, provider: str, provider_customer_id: str
    ) -> Optional[Subscription]:
        """The most recently started subscription of a provider customer, ended or not."""
        ...

    @abstractmethod
    async def latest_base_subscription(self, organization_id: uuid.UUID) -> Optional[Subscription]:
        """The organization's most recently started base-plan subscription that reached trialing or active, ended or not."""
        ...

    @abstractmethod
    async def page_open(self, query: OpenSubscriptionQuery) -> Tuple[List[OpenSubscriptionRow], int]:
        """One page of the subscriptions that have not ended, and how many match in all."""
        ...

    @abstractmethod
    async def open_counts_by_plan(self) -> Dict[uuid.UUID, int]:
        """How many subscriptions that have not ended sit on each plan."""
        ...

    @abstractmethod
    async def open_organization_ids_for_plan(self, plan_id: uuid.UUID) -> List[uuid.UUID]:
        """Each organization with a subscription on the plan that has not ended."""
        ...

    @abstractmethod
    async def open_counts_by_status(self) -> Dict[SubscriptionStatus, int]:
        """How many subscriptions that have not ended are in each status."""
        ...

    @abstractmethod
    async def count_for_plan(self, plan_id: uuid.UUID) -> int:
        """Every subscription, ended or not, that names the plan."""
        ...

    @abstractmethod
    async def update(self, subscription: Subscription) -> Subscription: ...


class OrganizationQuotaRepository(ABC):
    @abstractmethod
    async def get(self, organization_id: uuid.UUID) -> Optional[OrganizationQuota]: ...

    @abstractmethod
    async def save(self, quota: OrganizationQuota) -> OrganizationQuota: ...

    @abstractmethod
    async def lock(self, organization_id: uuid.UUID) -> OrganizationQuota:
        """Create the org's row if missing and lock it for the current transaction."""
        ...

    @abstractmethod
    async def add_override_record(self, record: QuotaOverrideRecord) -> QuotaOverrideRecord: ...

    @abstractmethod
    async def list_override_records(
        self, organization_id: uuid.UUID
    ) -> List[QuotaOverrideRecord]: ...


class UsageRepository(ABC):
    @abstractmethod
    async def record(self, usage: UsageRecord) -> bool:
        """Insert one usage row; False when the org, metric and instance are already counted."""
        ...

    @abstractmethod
    async def count(
        self,
        organization_id: uuid.UUID,
        metric: str,
        window_start: datetime,
        window_end: datetime,
    ) -> int: ...

    @abstractmethod
    async def clear_window(
        self,
        organization_id: uuid.UUID,
        metric: str,
        window_start: datetime,
        window_end: datetime,
    ) -> int:
        """Delete the usage rows of one window; returns how many went."""
        ...


class QuotaCounter(ABC):
    """Live counts of the resources quotas bound."""

    @abstractmethod
    async def count_users(self, organization_id: uuid.UUID) -> int: ...

    @abstractmethod
    async def count_workflows(self, organization_id: uuid.UUID) -> int: ...

    @abstractmethod
    async def storage_bytes(self, organization_id: uuid.UUID) -> int: ...

    @abstractmethod
    async def count_providers(self, organization_id: uuid.UUID) -> int: ...


class ProviderEventRepository(ABC):
    @abstractmethod
    async def record(self, event: ProviderEvent) -> bool:
        """Insert the delivery; False when the provider already delivered this event id."""
        ...

    @abstractmethod
    async def mark(
        self,
        provider: str,
        event_id: str,
        status: ProviderEventStatus,
        error: Optional[str] = None,
        subscription_id: Optional[uuid.UUID] = None,
    ) -> None: ...

    @abstractmethod
    async def get(self, provider: str, event_id: str) -> Optional[ProviderEvent]:
        """The ledger row for a delivery, None when it was never recorded."""
        ...

    @abstractmethod
    async def list_failed(self, provider: str) -> List[ProviderEvent]:
        """Deliveries whose last application failed, oldest first."""
        ...

    @abstractmethod
    async def list_unlinked(self, provider: str) -> List[ProviderEvent]:
        """Deliveries that named a subscription this deployment did not know yet."""
        ...


class BillingTransactionRepository(ABC):
    @abstractmethod
    async def create(self, transaction: BillingTransaction) -> BillingTransaction: ...

    @abstractmethod
    async def exists(self, provider: str, provider_object_id: str) -> bool: ...

    @abstractmethod
    async def get_by_provider_object(
        self, provider: str, provider_object_id: str
    ) -> Optional[BillingTransaction]: ...

    @abstractmethod
    async def update(self, transaction: BillingTransaction) -> BillingTransaction:
        """Write a transaction's status, amount and receipt back."""
        ...

    @abstractmethod
    async def list_by_organization(
        self, organization_id: uuid.UUID, limit: int = 100
    ) -> List[BillingTransaction]: ...

    @abstractmethod
    async def net_revenue_since(self, since: datetime) -> Dict[str, int]:
        """Succeeded charges and manual payments less refunds and disputes since a time, in cents by currency."""
        ...


class RunCreditRepository(ABC):
    """Run packs an organization bought and runs it carried over, drawn down one run at a time."""

    @abstractmethod
    async def create(self, credit: RunCredit) -> RunCredit:
        ...

    @abstractmethod
    async def update(self, credit: RunCredit) -> RunCredit:
        ...

    @abstractmethod
    async def get_by_provider_ref(self, provider_ref: str) -> Optional[RunCredit]:
        """The pack bought with this provider payment, if any."""
        ...

    @abstractmethod
    async def list_usable(self, organization_id: uuid.UUID, now: datetime) -> List[RunCredit]:
        """Unexpired, unrevoked credits with runs left, in the order they are drawn: carried runs, then soonest expiring."""
        ...

    @abstractmethod
    async def latest_rollover(self, organization_id: uuid.UUID) -> Optional[RunCredit]:
        """The most recent carried-over balance."""
        ...
