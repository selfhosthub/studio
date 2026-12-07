# api/app/domain/contact/repository.py

"""Port for the stored contact form messages."""

import uuid
from abc import ABC, abstractmethod
from datetime import datetime
from typing import List, Optional, Tuple

from app.domain.contact.models import ContactMessage


class ContactMessageRepository(ABC):
    @abstractmethod
    async def create(self, message: ContactMessage) -> ContactMessage: ...

    @abstractmethod
    async def list_page(self, skip: int, limit: int) -> Tuple[List[ContactMessage], int]:
        """One page, newest first, and the total count."""
        ...

    @abstractmethod
    async def count_unread(self) -> int: ...

    @abstractmethod
    async def mark_read(self, message_id: uuid.UUID, now: datetime) -> Optional[ContactMessage]:
        """Sets read_at when unset; None when the message does not exist."""
        ...

    @abstractmethod
    async def delete(self, message_id: uuid.UUID) -> Optional[ContactMessage]:
        """The deleted message, or None when it does not exist."""
        ...
