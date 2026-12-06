# api/app/application/services/organization_admin_notifier.py

"""In-app bell notifications to every admin of an organization."""

import uuid

from app.application.interfaces import EventBus
from app.config.settings import settings
from app.domain.common.events import NotificationCreatedEvent
from app.domain.common.value_objects import Role
from app.domain.notification.models import ChannelType, Notification, NotificationPriority
from app.domain.notification.repository import NotificationRepository
from app.domain.organization.repository import UserRepository


class OrganizationAdminNotifier:
    def __init__(
        self,
        notification_repository: NotificationRepository,
        user_repository: UserRepository,
        event_bus: EventBus,
    ):
        self.notification_repository = notification_repository
        self.user_repository = user_repository
        self.event_bus = event_bus

    async def __call__(self, organization_id: uuid.UUID, title: str, message: str) -> None:
        """One notification per active admin, each pushed to that admin's open sessions."""
        users = await self.user_repository.find_active_users_in_organization(
            organization_id=organization_id, skip=0, limit=settings.DEFAULT_FETCH_LIMIT
        )
        for user in users:
            if user.role not in (Role.ADMIN, Role.SUPER_ADMIN):
                continue
            notification = Notification.create(
                recipient_id=user.id,
                organization_id=organization_id,
                created_by=user.id,
                channel_type=ChannelType.IN_APP,
                message=message,
                title=title,
                priority=NotificationPriority.HIGH,
                tags=["billing"],
            )
            notification.clear_events()
            notification = await self.notification_repository.create(notification)
            await self.event_bus.publish(
                NotificationCreatedEvent(
                    aggregate_id=notification.id,
                    notification_id=notification.id,
                    organization_id=organization_id,
                    user_id=user.id,
                )
            )
