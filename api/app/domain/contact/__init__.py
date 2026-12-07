# api/app/domain/contact/__init__.py

"""Messages sent through the public contact form."""
from .models import ContactMessage
from .repository import ContactMessageRepository

__all__ = [
    "ContactMessage",
    "ContactMessageRepository",
]
