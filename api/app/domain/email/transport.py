# api/app/domain/email/transport.py

"""The port that hands one message to a mail server."""

from abc import ABC, abstractmethod
from typing import Optional

from app.domain.email.models import EmailSettings, OutboundEmail


class EmailDeliveryError(Exception):
    """A send the mail server refused or never reached; its message is safe to show a super admin."""


class EmailTransport(ABC):
    @abstractmethod
    async def send(self, settings: EmailSettings, password: Optional[str], email: OutboundEmail) -> None:
        """Deliver one message; raises EmailDeliveryError with a readable reason on any failure."""
        ...
