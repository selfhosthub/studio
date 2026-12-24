# api/app/presentation/api/worker_enrollment_admin.py

"""Super-admin management of worker enrollment requests and credentials."""

import logging
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.config.queues import allowed_queues
from app.infrastructure.security.worker_enrollment_store import (
    decide_enrollment_request,
    declared_service_queues,
    get_enrollment,
    list_enrollment_requests,
    list_enrollments,
    revoke_enrollment,
    set_enrollment_queues,
)
from app.presentation.api.dependencies import (
    CurrentUser,
    get_current_user,
    require_super_admin,
)
from app.presentation.api.models.worker import (
    EnrollmentQueuesUpdateRequest,
    EnrollmentRequestApproveRequest,
    EnrollmentRequestResponse,
    QueueOptionsResponse,
    WorkerEnrollmentResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get(
    "/workers/queue-options",
    response_model=QueueOptionsResponse,
    summary="List queues a worker credential may name",
    description="The allowed queues, and those the installed services declare. Super-admin only.",
)
async def get_queue_options(
    user: CurrentUser = Depends(get_current_user),
    _: None = Depends(require_super_admin),
) -> QueueOptionsResponse:
    allowed = allowed_queues()
    declared = await declared_service_queues()
    return QueueOptionsResponse(
        queues=sorted(allowed),
        installed=[q for q in declared if q in allowed],
    )


@router.get(
    "/workers/enrollments",
    response_model=List[WorkerEnrollmentResponse],
    summary="List worker enrollments",
    description="Every worker credential, live and revoked. Super-admin only.",
)
async def get_enrollments(
    user: CurrentUser = Depends(get_current_user),
    _: None = Depends(require_super_admin),
) -> List[WorkerEnrollmentResponse]:
    return [WorkerEnrollmentResponse(**row) for row in await list_enrollments()]


@router.delete(
    "/workers/enrollments/{enrollment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke a worker enrollment",
    description="""
    Revoke one worker's credential. Every worker registered with it is
    deregistered at once, so its JWT stops working, and it cannot register
    again. Super-admin only.
    """,
)
async def revoke(
    enrollment_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    _: None = Depends(require_super_admin),
) -> None:
    """404 if the enrollment does not exist or was already revoked."""
    if not await revoke_enrollment(enrollment_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enrollment not found or already revoked.",
        )
    logger.info(f"Worker enrollment revoked: {enrollment_id}")


@router.get(
    "/workers/enrollment-requests",
    response_model=List[EnrollmentRequestResponse],
    summary="List worker enrollment requests",
    description="Shared-secret workers from outside the deployment, pending first. Super-admin only.",
)
async def get_enrollment_requests(
    user: CurrentUser = Depends(get_current_user),
    _: None = Depends(require_super_admin),
) -> List[EnrollmentRequestResponse]:
    return [EnrollmentRequestResponse(**row) for row in await list_enrollment_requests()]


@router.post(
    "/workers/enrollment-requests/{request_id}/approve",
    response_model=EnrollmentRequestResponse,
    summary="Approve a worker enrollment request",
    description="""
    Grant a pending worker its own credential, scoped to the given queues or to
    the queues it asked for. The worker collects the credential on its next
    poll. Super-admin only.
    """,
)
async def approve_enrollment_request(
    request_id: UUID,
    request: Optional[EnrollmentRequestApproveRequest] = None,
    user: CurrentUser = Depends(get_current_user),
    _: None = Depends(require_super_admin),
) -> EnrollmentRequestResponse:
    """400 if a granted queue is outside the operator's allowed set; 404 if the request is not pending."""
    queues = request.queues if request else None
    if queues is not None:
        allowed = allowed_queues()
        pending = next(
            (r for r in await list_enrollment_requests() if r["id"] == request_id), None
        )
        announced = set(pending["requested_queues"] or pending["queues"]) if pending else set()
        not_announced = [q for q in queues if pending and q not in announced]
        if not_announced:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Queue(s) this worker did not announce: {', '.join(sorted(not_announced))}. "
                "The operator sets what a worker announces.",
            )
        refused = [q for q in queues if q not in allowed]
        if refused:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Queue(s) not in the allowed set: {', '.join(sorted(refused))}. "
                "The operator can widen it via SHS_ALLOWED_QUEUES.",
            )
    decided = await decide_enrollment_request(
        request_id, approve=True, queues=queues, decided_by=UUID(user["id"])
    )
    if decided is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enrollment request not found or already decided.",
        )
    logger.info(
        f"Worker enrollment request approved: {request_id} (queues={sorted(decided['queues'])})"
    )
    return EnrollmentRequestResponse(**decided)


@router.post(
    "/workers/enrollment-requests/{request_id}/reject",
    response_model=EnrollmentRequestResponse,
    summary="Reject a worker enrollment request",
    description="Refuse a pending worker. Super-admin only.",
)
async def reject_enrollment_request(
    request_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    _: None = Depends(require_super_admin),
) -> EnrollmentRequestResponse:
    """404 if the request is not pending."""
    decided = await decide_enrollment_request(
        request_id, approve=False, queues=None, decided_by=UUID(user["id"])
    )
    if decided is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enrollment request not found or already decided.",
        )
    logger.info(f"Worker enrollment request rejected: {request_id}")
    return EnrollmentRequestResponse(**decided)


@router.put(
    "/workers/enrollments/{enrollment_id}/queues",
    response_model=WorkerEnrollmentResponse,
    summary="Change the queues a worker credential grants",
    description="""
    Grant an approved worker a different set of the queues it announced. The
    worker picks up the change on its next heartbeat. Super-admin only.
    """,
)
async def update_enrollment_queues(
    enrollment_id: UUID,
    request: EnrollmentQueuesUpdateRequest,
    user: CurrentUser = Depends(get_current_user),
    _: None = Depends(require_super_admin),
) -> WorkerEnrollmentResponse:
    """400 if a queue was not announced by the worker or is outside the allowed set; 404 if missing or revoked."""
    current = await get_enrollment(enrollment_id)
    if current is None or current["revoked_at"] is not None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enrollment not found or revoked.",
        )
    announced = set(current["requested_queues"] or current["queues"])
    allowed = allowed_queues()
    refused = [q for q in request.queues if q not in announced or q not in allowed]
    if refused:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Queue(s) this worker did not announce: {', '.join(sorted(refused))}. "
            "The operator sets what a worker announces.",
        )
    updated = await set_enrollment_queues(enrollment_id, sorted(set(request.queues)))
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enrollment not found or revoked.",
        )
    logger.info(f"Worker enrollment queues changed: {enrollment_id} -> {updated['queues']}")
    return WorkerEnrollmentResponse(**(await get_enrollment(enrollment_id) or {}))
