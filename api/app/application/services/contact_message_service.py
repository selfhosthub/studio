# api/app/application/services/contact_message_service.py

"""Contact form messages: every one is kept, and mailed to the super admins when the Email page switches that on."""

import logging
import uuid
from datetime import UTC, datetime
from typing import List, Optional, Tuple

from app.application.services.contact_mail_service import ContactMailService
from app.domain.common.exceptions import EntityNotFoundError
from app.domain.contact.models import ContactMessage
from app.domain.contact.repository import ContactMessageRepository

logger = logging.getLogger(__name__)


class ContactMessageService:
    def __init__(self, repository: ContactMessageRepository, mail: ContactMailService):
        self.repository = repository
        self.mail = mail

    async def submit(
        self, name: str, email: str, company: Optional[str], subject: str, message: str
    ) -> ContactMessage:
        """Store the message, then forward it by email when that is switched on; a failed forward keeps the message."""
        saved = await self.repository.create(
            ContactMessage(name=name, email=email, company=company or None, subject=subject, message=message)
        )
        try:
            await self.mail.forward(name, email, company, subject, message)
        except Exception:
            logger.warning("Contact message %s saved but not forwarded by email", saved.id, exc_info=True)
        return saved

    async def list_page(self, skip: int, limit: int) -> Tuple[List[ContactMessage], int]:
        return await self.repository.list_page(skip, limit)

    async def unread_count(self) -> int:
        return await self.repository.count_unread()

    async def mark_read(self, message_id: uuid.UUID) -> ContactMessage:
        message = await self.repository.mark_read(message_id, datetime.now(UTC))
        if message is None:
            raise EntityNotFoundError("ContactMessage", message_id, code="CONTACT_MESSAGE_NOT_FOUND")
        return message

    async def delete(self, message_id: uuid.UUID) -> ContactMessage:
        message = await self.repository.delete(message_id)
        if message is None:
            raise EntityNotFoundError("ContactMessage", message_id, code="CONTACT_MESSAGE_NOT_FOUND")
        return message
