# api/app/domain/email/repository.py

"""Ports for the SMTP settings and the outbox."""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import List, Optional

from app.domain.email.models import EmailSettings, OutboundEmail


class EmailSettingsRepository(ABC):
    @abstractmethod
    async def get(self) -> Optional[EmailSettings]: ...

    @abstractmethod
    async def save(self, settings: EmailSettings) -> EmailSettings: ...


class OutboundEmailRepository(ABC):
    @abstractmethod
    async def create(self, email: OutboundEmail) -> OutboundEmail: ...

    @abstractmethod
    async def update(self, email: OutboundEmail) -> OutboundEmail: ...

    @abstractmethod
    async def list_due(self, now: datetime, limit: int = 50) -> List[OutboundEmail]:
        """Pending messages whose next attempt is due, oldest first."""
        ...

    @abstractmethod
    async def any_sent(self, kind: str) -> bool:
        """True when a message of this kind was ever sent."""
        ...

    @abstractmethod
    async def list_recent(self, limit: int = 50, failing: bool = False) -> List[OutboundEmail]:
        """The newest messages, newest first; failing keeps only those retrying or given up on."""
        ...
