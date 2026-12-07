# api/app/presentation/api/contact_messages.py

"""Super-admin inbox of contact form messages."""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel

from app.application.services.audit_service import AuditService
from app.application.services.contact_message_service import ContactMessageService
from app.domain.audit.models import AuditAction, ResourceType
from app.domain.contact.models import ContactMessage
from app.presentation.api.billing_audit import audit_billing
from app.presentation.api.dependencies import (
    get_audit_service,
    get_contact_message_service,
    require_super_admin,
)

router = APIRouter()


class ContactMessageResponse(BaseModel):
    id: uuid.UUID
    name: str
    email: str
    company: Optional[str]
    subject: str
    message: str
    read_at: Optional[datetime]
    created_at: Optional[datetime]

    @classmethod
    def from_domain(cls, m: ContactMessage) -> "ContactMessageResponse":
        return cls(
            id=m.id,
            name=m.name,
            email=m.email,
            company=m.company,
            subject=m.subject,
            message=m.message,
            read_at=m.read_at,
            created_at=m.created_at,
        )


class ContactMessageListResponse(BaseModel):
    items: List[ContactMessageResponse]
    total: int
    skip: int
    limit: int


class UnreadCountResponse(BaseModel):
    unread: int


@router.get("", response_model=ContactMessageListResponse)
async def list_contact_messages(
    skip: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=200),
    user: Dict[str, Any] = Depends(require_super_admin),
    service: ContactMessageService = Depends(get_contact_message_service),
) -> ContactMessageListResponse:
    """One page of messages, newest first."""
    rows, total = await service.list_page(skip, limit)
    return ContactMessageListResponse(
        items=[ContactMessageResponse.from_domain(m) for m in rows], total=total, skip=skip, limit=limit
    )


@router.get("/unread-count", response_model=UnreadCountResponse)
async def unread_contact_messages(
    user: Dict[str, Any] = Depends(require_super_admin),
    service: ContactMessageService = Depends(get_contact_message_service),
) -> UnreadCountResponse:
    return UnreadCountResponse(unread=await service.unread_count())


@router.post("/{message_id}/read", response_model=ContactMessageResponse)
async def mark_contact_message_read(
    message_id: uuid.UUID,
    user: Dict[str, Any] = Depends(require_super_admin),
    service: ContactMessageService = Depends(get_contact_message_service),
) -> ContactMessageResponse:
    """Marks the message read; a message already read keeps its first read time."""
    return ContactMessageResponse.from_domain(await service.mark_read(message_id))


@router.delete("/{message_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_contact_message(
    message_id: uuid.UUID,
    user: Dict[str, Any] = Depends(require_super_admin),
    service: ContactMessageService = Depends(get_contact_message_service),
    audit: AuditService = Depends(get_audit_service),
) -> None:
    deleted = await service.delete(message_id)
    await audit_billing(
        audit, user, AuditAction.DELETE, ResourceType.CONTACT_MESSAGE,
        resource_id=message_id, resource_name=deleted.subject[:255],
    )
