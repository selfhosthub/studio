# api/app/infrastructure/repositories/contact_message_repository.py

"""SQLAlchemy adapter for the stored contact form messages."""

import uuid
from datetime import datetime
from typing import List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.contact.models import ContactMessage
from app.domain.contact.repository import ContactMessageRepository
from app.infrastructure.persistence.models import ContactMessageModel


class SQLAlchemyContactMessageRepository(ContactMessageRepository):
    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _to_domain(m: ContactMessageModel) -> ContactMessage:
        return ContactMessage(
            id=m.id,
            name=m.name,
            email=m.email,
            company=m.company,
            subject=m.subject,
            message=m.message,
            read_at=m.read_at,
            created_at=m.created_at,
            updated_at=m.updated_at,
        )

    async def create(self, message: ContactMessage) -> ContactMessage:
        model = ContactMessageModel(
            id=message.id,
            name=message.name,
            email=message.email,
            company=message.company,
            subject=message.subject,
            message=message.message,
            read_at=message.read_at,
        )
        self.session.add(model)
        await self.session.commit()
        await self.session.refresh(model)
        return self._to_domain(model)

    async def list_page(self, skip: int, limit: int) -> Tuple[List[ContactMessage], int]:
        total = await self.session.scalar(select(func.count()).select_from(ContactMessageModel))
        result = await self.session.execute(
            select(ContactMessageModel)
            .order_by(ContactMessageModel.created_at.desc(), ContactMessageModel.id.desc())
            .offset(skip)
            .limit(limit)
        )
        return [self._to_domain(m) for m in result.scalars().all()], int(total or 0)

    async def count_unread(self) -> int:
        count = await self.session.scalar(
            select(func.count()).select_from(ContactMessageModel).where(ContactMessageModel.read_at.is_(None))
        )
        return int(count or 0)

    async def mark_read(self, message_id: uuid.UUID, now: datetime) -> Optional[ContactMessage]:
        model = await self.session.get(ContactMessageModel, message_id)
        if model is None:
            return None
        if model.read_at is None:
            model.read_at = now
            await self.session.commit()
            await self.session.refresh(model)
        return self._to_domain(model)

    async def delete(self, message_id: uuid.UUID) -> Optional[ContactMessage]:
        model = await self.session.get(ContactMessageModel, message_id)
        if model is None:
            return None
        deleted = self._to_domain(model)
        await self.session.delete(model)
        await self.session.commit()
        return deleted
