# api/app/application/services/bell_notifier.py

"""Writes one bell notification and pushes it to the recipient's open sessions."""

import uuid
from typing import Any, Dict, List, Optional

from app.application.interfaces import EventBus
from app.domain.common.events import NotificationCreatedEvent
from app.domain.notification.models import ChannelType, Notification, NotificationPriority
from app.domain.notification.repository import NotificationRepository


class BellNotifier:
    def __init__(self, notification_repository: NotificationRepository, event_bus: Optional[EventBus] = None):
        self.notification_repository = notification_repository
        self.event_bus = event_bus

    async def notify(
        self,
        recipient_id: uuid.UUID,
        organization_id: uuid.UUID,
        title: str,
        message: str,
        tags: List[str],
        metadata: Optional[Dict[str, Any]] = None,
        priority: NotificationPriority = NotificationPriority.HIGH,
    ) -> None:
        notification = Notification.create(
            recipient_id=recipient_id,
            organization_id=organization_id,
            created_by=recipient_id,
            channel_type=ChannelType.IN_APP,
            message=message,
            title=title,
            priority=priority,
            tags=tags,
            client_metadata=metadata or {},
        )
        notification.clear_events()
        notification = await self.notification_repository.create(notification)
        if self.event_bus is not None:
            await self.event_bus.publish(
                NotificationCreatedEvent(
                    aggregate_id=notification.id,
                    notification_id=notification.id,
                    organization_id=organization_id,
                    user_id=recipient_id,
                )
            )
