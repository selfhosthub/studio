# api/app/domain/email/preferences.py

"""Which notifications a user gets by email: off, at once, or in a weekly digest."""

import uuid
from abc import ABC, abstractmethod
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Mapping, Optional, Sequence

from pydantic import Field

from app.domain.common.base_entity import AggregateRoot


class EmailKind(str, Enum):
    RUN_FAILED = "run_failed"
    RUN_NEEDS_ACTION = "run_needs_action"
    RUN_COMPLETED = "run_completed"
    RUN_ACTIVITY = "run_activity"
    WORKFLOW_MESSAGE = "workflow_message"
    BILLING = "billing"
    OTHER = "other"


class EmailMode(str, Enum):
    OFF = "off"
    IMMEDIATE = "immediate"
    WEEKLY = "weekly"


DEFAULT_MODES: Dict[EmailKind, EmailMode] = {
    EmailKind.RUN_FAILED: EmailMode.IMMEDIATE,
    EmailKind.RUN_NEEDS_ACTION: EmailMode.IMMEDIATE,
    EmailKind.RUN_COMPLETED: EmailMode.IMMEDIATE,
    EmailKind.RUN_ACTIVITY: EmailMode.OFF,
    EmailKind.WORKFLOW_MESSAGE: EmailMode.IMMEDIATE,
    EmailKind.BILLING: EmailMode.IMMEDIATE,
    EmailKind.OTHER: EmailMode.OFF,
}

# Run lifecycle tags that name each kind
_RUN_TAG_KINDS = {
    "error": EmailKind.RUN_FAILED,
    "approval": EmailKind.RUN_NEEDS_ACTION,
    "manual_trigger": EmailKind.RUN_NEEDS_ACTION,
    "success": EmailKind.RUN_COMPLETED,
    "started": EmailKind.RUN_ACTIVITY,
    "webhook": EmailKind.RUN_ACTIVITY,
    "cancelled": EmailKind.RUN_ACTIVITY,
}


def kind_for(tags: Sequence[str], metadata: Mapping[str, Any]) -> EmailKind:
    """The email kind of a bell notification, from its tags and metadata."""
    if "billing" in tags:
        return EmailKind.BILLING
    if metadata.get("source") == "core.notify":
        return EmailKind.WORKFLOW_MESSAGE
    for tag in tags:
        if tag in _RUN_TAG_KINDS:
            return _RUN_TAG_KINDS[tag]
    return EmailKind.OTHER


class EmailPreferences(AggregateRoot):
    user_id: uuid.UUID
    modes: Dict[EmailKind, EmailMode] = Field(default_factory=dict)
    unsubscribed: bool = False
    digest_sent_at: Optional[datetime] = None

    def mode(self, kind: EmailKind) -> EmailMode:
        if self.unsubscribed:
            return EmailMode.OFF
        return self.modes.get(kind, DEFAULT_MODES[kind])

    def effective_modes(self) -> Dict[EmailKind, EmailMode]:
        return {kind: self.modes.get(kind, DEFAULT_MODES[kind]) for kind in EmailKind}

    def weekly_kinds(self) -> List[EmailKind]:
        if self.unsubscribed:
            return []
        return [kind for kind, mode in self.effective_modes().items() if mode is EmailMode.WEEKLY]


class EmailPreferencesRepository(ABC):
    @abstractmethod
    async def get(self, user_id: uuid.UUID) -> Optional[EmailPreferences]: ...

    @abstractmethod
    async def save(self, preferences: EmailPreferences) -> EmailPreferences: ...

    @abstractmethod
    async def list_with_weekly(self) -> List[EmailPreferences]:
        """Every saved preference that asks for a weekly digest of at least one kind."""
        ...


class PendingNotification(AggregateRoot):
    """A bell notification not yet considered for email."""

    recipient_id: uuid.UUID
    title: Optional[str] = None
    message: str
    kind: EmailKind
    metadata: Dict[str, Any] = Field(default_factory=dict)


class NotificationMailSource(ABC):
    """Bell notifications as the email delivery reads them."""

    @abstractmethod
    async def list_pending(self, since: datetime, limit: int = 200) -> List[PendingNotification]:
        """In-app notifications created after since that email has not handled, oldest first."""
        ...

    @abstractmethod
    async def mark_handled(self, notification_ids: Sequence[uuid.UUID], now: datetime) -> None: ...

    @abstractmethod
    async def list_for_digest(
        self, recipient_id: uuid.UUID, since: datetime, kinds: Sequence[EmailKind], limit: int = 100
    ) -> List[PendingNotification]:
        """A recipient's notifications of the given kinds created after since, newest first."""
        ...
