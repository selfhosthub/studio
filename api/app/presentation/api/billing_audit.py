# api/app/presentation/api/billing_audit.py

"""Audit rows for a super admin's billing actions."""

import uuid
from typing import Any, Dict, Optional

from fastapi.encoders import jsonable_encoder

from app.application.services.audit_service import AuditService
from app.domain.audit.models import (
    AuditAction,
    AuditActorType,
    AuditCategory,
    AuditSeverity,
    ResourceType,
)

# Actions that take something away from an organization show as warnings
_WARNING_ACTIONS = {AuditAction.DELETE, AuditAction.CANCEL}


async def audit_billing(
    audit: AuditService,
    user: Dict[str, Any],
    action: AuditAction,
    resource_type: ResourceType,
    *,
    resource_id: Optional[uuid.UUID] = None,
    resource_name: Optional[str] = None,
    organization_id: Optional[uuid.UUID] = None,
    changes: Optional[Dict[str, Any]] = None,
    **details: Any,
) -> None:
    """Write one audit row; details with a None value are left out."""
    await audit.log_event(
        actor_id=uuid.UUID(str(user["id"])),
        actor_type=AuditActorType.SUPER_ADMIN,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        resource_name=resource_name,
        organization_id=organization_id,
        severity=AuditSeverity.WARNING if action in _WARNING_ACTIONS else AuditSeverity.INFO,
        category=AuditCategory.CONFIGURATION,
        changes=jsonable_encoder(changes) if changes else None,
        metadata=jsonable_encoder({k: v for k, v in details.items() if v is not None}),
    )
