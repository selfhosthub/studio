# api/app/domain/billing/events.py

"""Billing domain events."""

from app.domain.common.events import DomainEvent


class SubscriptionEvent(DomainEvent):
    aggregate_type: str = "subscription"


class SubscriptionCreatedEvent(SubscriptionEvent):
    event_type: str = "subscription.created"


class SubscriptionStatusChangedEvent(SubscriptionEvent):
    event_type: str = "subscription.status_changed"
    old_status: str
    new_status: str


class PaymentSucceededEvent(SubscriptionEvent):
    event_type: str = "billing.payment_succeeded"


class PaymentFailedEvent(SubscriptionEvent):
    event_type: str = "billing.payment_failed"
