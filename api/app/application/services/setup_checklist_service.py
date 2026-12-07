# api/app/application/services/setup_checklist_service.py

"""The first-run setup checklist a super admin sees on a new deployment; each item ticks itself from real settings."""

import uuid
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from app.domain.billing.models import PlanKind
from app.domain.billing.repository import BillingPlanRepository, BillingSettingsRepository
from app.domain.common.exceptions import BusinessRuleViolation
from app.domain.email.repository import EmailSettingsRepository, OutboundEmailRepository
from app.domain.site_content.repository import SiteContentRepository

SETTINGS_PAGE = "settings"
CHECKLIST_KEY = "setup_checklist"

# Items in the order shown; a skippable item can be set aside when the deployment does without it
ITEMS = ("public_addresses", "email", "bot_protection", "billing", "signups")
SKIPPABLE = frozenset({"email", "bot_protection", "billing"})


@dataclass(frozen=True)
class ChecklistItem:
    key: str
    done: bool
    skipped: bool
    skippable: bool


@dataclass(frozen=True)
class Checklist:
    items: List[ChecklistItem]
    hidden: bool

    @property
    def complete(self) -> bool:
        return all(i.done or i.skipped for i in self.items)


class SetupChecklistService:
    def __init__(
        self,
        site_content: SiteContentRepository,
        email_settings: EmailSettingsRepository,
        outbox: OutboundEmailRepository,
        billing_settings: BillingSettingsRepository,
        billing_plans: BillingPlanRepository,
        frontend_url: str,
        public_api_url: str,
        stripe_configured: bool,
    ):
        self.site_content = site_content
        self.email_settings = email_settings
        self.outbox = outbox
        self.billing_settings = billing_settings
        self.billing_plans = billing_plans
        self.frontend_url = frontend_url
        self.public_api_url = public_api_url
        self.stripe_configured = stripe_configured

    async def _saved(self) -> Dict[str, Any]:
        page = await self.site_content.get_by_page_id(SETTINGS_PAGE)
        return dict((page.content or {}) if page else {})

    async def _sells_a_paid_plan(self) -> bool:
        plans = await self.billing_plans.list(active_only=True)
        return any(p.kind is PlanKind.PLAN and p.price_cents > 0 for p in plans)

    async def get(self) -> Checklist:
        saved = await self._saved()
        state = saved.get(CHECKLIST_KEY) or {}
        skipped = set(state.get("skipped") or [])
        email = await self.email_settings.get()
        billing = await self.billing_settings.get()
        done = {
            "public_addresses": bool(self.frontend_url and self.public_api_url),
            "email": bool(email and email.configured and await self.outbox.any_sent("test")),
            "bot_protection": bool(email and email.turnstile_enabled),
            "billing": bool(billing and billing.enabled and self.stripe_configured and await self._sells_a_paid_plan()),
            "signups": "allow_registration" in (saved.get("site_settings") or {}),
        }
        items = [
            ChecklistItem(key, done[key], key in skipped and key in SKIPPABLE, key in SKIPPABLE) for key in ITEMS
        ]
        return Checklist(items=items, hidden=bool(state.get("hidden")))

    async def update(
        self, actor_id: uuid.UUID, skip: Optional[str] = None, unskip: Optional[str] = None, hidden: Optional[bool] = None
    ) -> Checklist:
        for key in (skip, unskip):
            if key is not None and key not in SKIPPABLE:
                raise BusinessRuleViolation(f"{key} cannot be skipped", code="SETUP_ITEM_NOT_SKIPPABLE")
        state = dict((await self._saved()).get(CHECKLIST_KEY) or {})
        skipped = set(state.get("skipped") or [])
        if skip:
            skipped.add(skip)
        if unskip:
            skipped.discard(unskip)
        state["skipped"] = sorted(skipped)
        if hidden is not None:
            state["hidden"] = hidden
        await self.site_content.merge_content(SETTINGS_PAGE, CHECKLIST_KEY, state, actor_id)
        return await self.get()
