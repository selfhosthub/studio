# api/app/presentation/api/quotas.py

"""Quota overrides, usage resets and their history; super-admin only."""

import uuid
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, status

from app.application.services.audit_service import AuditService
from app.application.services.billing_account_service import BillingAccountService
from app.application.services.billing_admin_service import BillingAdminService
from app.domain.audit.models import AuditAction, ResourceType
from app.domain.billing.models import QuotaName
from app.domain.common.exceptions import EntityNotFoundError
from app.domain.organization.repository import OrganizationRepository
from app.presentation.api.billing_audit import audit_billing
from app.presentation.api.dependencies import (
    get_audit_service,
    get_billing_account_service_bypass,
    get_billing_admin_service,
    get_organization_repository,
    require_super_admin,
)
from app.presentation.api.models.billing import (
    OrganizationQuotaResponse,
    QuotaOverrideRecordResponse,
    QuotaOverrideRequest,
    QuotaUsageResponse,
    ReasonRequest,
    UsageResetResponse,
)

router = APIRouter(tags=["Quotas"])


def _actor(user: Dict[str, Any]) -> uuid.UUID:
    return uuid.UUID(str(user["id"]))


@router.get("/organizations/{organization_id}", response_model=List[QuotaUsageResponse])
async def get_organization_usage(
    organization_id: uuid.UUID,
    user: Dict[str, Any] = Depends(require_super_admin),
    account: BillingAccountService = Depends(get_billing_account_service_bypass),
) -> List[QuotaUsageResponse]:
    """Effective limits and current usage for any organization."""
    overview = await account.overview(organization_id)
    return [
        QuotaUsageResponse(
            quota=q.quota.value,
            limit=q.limit,
            used=q.used,
            grace_until=q.grace_until,
            overridden=q.overridden,
        )
        for q in overview.quotas
    ]


@router.put(
    "/organizations/{organization_id}/overrides",
    response_model=OrganizationQuotaResponse,
    status_code=status.HTTP_200_OK,
)
async def set_override(
    organization_id: uuid.UUID,
    body: QuotaOverrideRequest,
    user: Dict[str, Any] = Depends(require_super_admin),
    service: BillingAdminService = Depends(get_billing_admin_service),
    audit: AuditService = Depends(get_audit_service),
) -> OrganizationQuotaResponse:
    """A hand-set limit replaces the plan's; value null means unlimited."""
    row = await service.set_quota_override(
        organization_id, body.quota, body.value, _actor(user), body.reason
    )
    await audit_billing(
        audit, user, AuditAction.UPDATE, ResourceType.QUOTA,
        resource_name=body.quota.value, organization_id=organization_id,
        changes={body.quota.value: body.value}, reason=body.reason,
    )
    return OrganizationQuotaResponse.from_domain(row)


@router.delete(
    "/organizations/{organization_id}/overrides/{quota}",
    response_model=OrganizationQuotaResponse,
)
async def clear_override(
    organization_id: uuid.UUID,
    quota: QuotaName,
    body: ReasonRequest,
    user: Dict[str, Any] = Depends(require_super_admin),
    service: BillingAdminService = Depends(get_billing_admin_service),
    audit: AuditService = Depends(get_audit_service),
) -> OrganizationQuotaResponse:
    row = await service.clear_quota_override(organization_id, quota, _actor(user), body.reason)
    await audit_billing(
        audit, user, AuditAction.DELETE, ResourceType.QUOTA,
        resource_name=quota.value, organization_id=organization_id, reason=body.reason,
    )
    return OrganizationQuotaResponse.from_domain(row)


@router.post(
    "/organizations/{organization_id}/usage/reset", response_model=UsageResetResponse
)
async def reset_usage(
    organization_id: uuid.UUID,
    body: ReasonRequest,
    user: Dict[str, Any] = Depends(require_super_admin),
    service: BillingAdminService = Depends(get_billing_admin_service),
    account: BillingAccountService = Depends(get_billing_account_service_bypass),
    organization_repo: OrganizationRepository = Depends(get_organization_repository),
    audit: AuditService = Depends(get_audit_service),
) -> UsageResetResponse:
    """Forget this window's runs, for a dispute; recorded as an adjustment."""
    organization = await organization_repo.get_by_id(organization_id)
    if organization is None:
        raise EntityNotFoundError("Organization", organization_id, code="ORGANIZATION_NOT_FOUND")
    effective = await account.quota_service.effective_quotas(organization)
    removed = await service.reset_usage(
        organization_id, effective.anchor, _actor(user), body.reason
    )
    await audit_billing(
        audit, user, AuditAction.UPDATE, ResourceType.QUOTA,
        resource_name="Usage reset", organization_id=organization_id, removed=removed, reason=body.reason,
    )
    return UsageResetResponse(removed=removed)


@router.get(
    "/organizations/{organization_id}/history",
    response_model=List[QuotaOverrideRecordResponse],
)
async def list_override_history(
    organization_id: uuid.UUID,
    user: Dict[str, Any] = Depends(require_super_admin),
    service: BillingAdminService = Depends(get_billing_admin_service),
) -> List[QuotaOverrideRecordResponse]:
    return [
        QuotaOverrideRecordResponse.from_domain(r)
        for r in await service.list_override_records(organization_id)
    ]
