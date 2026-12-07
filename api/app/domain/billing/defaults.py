# api/app/domain/billing/defaults.py

"""The base plans a new deployment starts with, disabled until the super admin enables them."""

from typing import List

from app.domain.billing.models import BillingInterval, BillingPlan, PlanKind, PlanQuotas

_GB = 1024

# (slug, name, monthly price cents, users, workflows, runs a month, storage MB, providers, description); None is unlimited
_PLANS = (
    ("free", "Free", 0, 1, 3, 100, 1 * _GB, 2, "Try Studio on your own"),
    ("starter", "Starter", 1900, 3, 25, 2_000, 10 * _GB, 5, "A small team getting started"),
    ("pro", "Pro", 4900, 10, None, 20_000, 100 * _GB, None, "Unlimited workflows for a growing team"),
    ("team", "Team", 9900, 25, None, 50_000, 250 * _GB, None, "More people and runs for a larger team"),
)

DEFAULT_PLAN_SLUG = "free"


def default_plans() -> List[BillingPlan]:
    """Fresh, disabled copies of the base plans; Free is the default plan."""
    return [
        BillingPlan(
            name=name,
            slug=slug,
            kind=PlanKind.PLAN,
            description=description,
            price_cents=price,
            interval=BillingInterval.MONTHLY,
            quotas=PlanQuotas(
                max_users=users,
                max_workflows=workflows,
                max_executions_per_month=runs,
                max_storage_mb=storage,
                max_providers=providers,
            ),
            is_active=False,
            is_default=slug == DEFAULT_PLAN_SLUG,
            sort_order=order,
        )
        for order, (slug, name, price, users, workflows, runs, storage, providers, description) in enumerate(_PLANS)
    ]
