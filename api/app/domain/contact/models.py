# api/app/domain/contact/models.py

"""A message sent through the public contact form, kept for the super admins."""

from datetime import datetime
from typing import Optional

from app.domain.common.base_entity import Entity


class ContactMessage(Entity):
    name: str
    email: str
    company: Optional[str] = None
    subject: str
    message: str
    read_at: Optional[datetime] = None

    @property
    def is_read(self) -> bool:
        return self.read_at is not None
