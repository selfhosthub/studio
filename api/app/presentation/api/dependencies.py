# api/app/presentation/api/dependencies.py

"""FastAPI dependency injection wiring for all API endpoints."""

import functools
import logging
import re
from typing import Annotated, Any, AsyncGenerator, Optional
from uuid import UUID

from fastapi import Depends, HTTPException, Path, Request, WebSocket, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from typing_extensions import TypedDict

logger = logging.getLogger(__name__)

# Each half of a namespaced id must match this; rejects leading/trailing
# punctuation and anything outside [a-zA-Z0-9._-].
_NAMESPACED_HALF_RE = r"^[a-zA-Z0-9][a-zA-Z0-9._-]*[a-zA-Z0-9]$|^[a-zA-Z0-9]$"


def validate_safe_package_name(name: str) -> str:
    """Reject path-traversal patterns; accept legacy flat slugs and namespaced (`a/b`) form.

    Prevents path traversal attacks by rejecting `..`, `\\`, and null bytes. A
    single `/` is allowed as the namespace boundary; both halves must
    independently match the safe-character pattern.

    Defense-in-depth: even with two-segment routing constraining the path
    shape, a malformed namespace or slug segment still reaches the handler and
    is later joined into a filesystem path, so this stays load-bearing.
    """
    if not name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid package name: cannot be empty",
        )

    if ".." in name or "\\" in name or "\x00" in name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid package name: contains illegal characters",
        )

    parts = name.split("/")
    if len(parts) > 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid package name: at most one '/' allowed (namespace/slug)",
        )

    for part in parts:
        if not re.match(_NAMESPACED_HALF_RE, part):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid package name: must contain only alphanumeric characters, dashes, underscores, and dots",
            )

    return name


def namespaced_id(
    namespace: str = Path(..., description="Package namespace (e.g. `shs`)"),
    slug: str = Path(..., description="Package slug within the namespace"),
) -> str:
    """Reassemble and validate a two-segment namespaced id from the path.

    Routes expose namespaced ids as `/{namespace}/{slug}` - two distinct path
    segments matching the on-disk `<namespace>/<slug>.json` layout and the DB
    check constraint. This dependency joins them into the canonical
    `namespace/slug` string and runs `validate_safe_package_name`, so handlers
    receive one validated id instead of hand-rolling the reassembly.
    """
    return validate_safe_package_name(f"{namespace}/{slug}")


# Annotated alias so handlers can write `pkg_id: NamespacedId` instead of the
# full Depends(...) spelling.
NamespacedId = Annotated[str, Depends(namespaced_id)]

from app.application.interfaces.event_bus import EventBus
from app.application.services.audit_service import AuditService
from app.application.services.email_service import EmailService
from app.application.services.contact_mail_service import ContactMailService
from app.application.services.contact_message_service import ContactMessageService
from app.application.services.setup_checklist_service import SetupChecklistService
from app.application.services.notification_email_service import NotificationEmailService
from app.application.services.account_email_service import AccountEmailService
from app.application.services.package_management_service import PackageManagementService
from app.application.services.public_content_service import PublicContentService
from app.application.services.system_health_service import SystemHealthService
from app.application.services.instance_service import InstanceService
from app.application.services.org_file import (
    OrgFileService,
)
from app.application.services.notification_service import NotificationService
from app.application.services.site_content_service import SiteContentService
from app.application.services.organization import OrganizationService
from app.application.services.provider_service import (
    ProviderService as ProviderServiceClass,
)
from app.application.services.queue_service import QueueService
from app.application.services.webhook_service import WebhookService
from app.application.services.form_field_resolver import FormFieldResolver
from app.application.services.workflow_service import WorkflowService
from app.domain.common.value_objects import Role
from app.domain.instance.repository import InstanceRepository
from app.domain.org_file.repository import OrgFileRepository
from app.domain.notification.repository import NotificationRepository
from app.domain.documentation.repository import DocumentationRepository
from app.domain.site_content.repository import SiteContentRepository
from app.domain.organization.repository import (
    OrganizationRepository,
    UserRepository,
)
from app.domain.provider.repository import (
    ProviderCredentialRepository,
    ProviderRepository,
    ProviderServiceRepository,
)
from app.domain.queue.repository import (
    QueuedJobRepository,
    QueueRepository,
    WorkerRepository,
)
from app.domain.prompt.repository import PromptRepository
from app.domain.workflow.repository import WorkflowRepository
from app.infrastructure.auth.jwt import RoleChecker, get_current_user
from app.infrastructure.auth.password_service import PasswordService
from app.infrastructure.messaging.event_bus import InMemoryEventBus
from app.infrastructure.messaging.job_status_publisher import DirectJobStatusPublisher
from app.infrastructure.persistence.database import (
    get_db_session,
    get_db_session_service,
)
from app.infrastructure.persistence.rls_posture import set_org_posture
from app.infrastructure.repositories.instance_repository import (
    SQLAlchemyInstanceRepository,
)
from app.domain.audit.repository import (
    AuditEventRepository as AuditEventRepositoryABC,
)
from app.infrastructure.repositories.audit_repository import (
    SessionPerCallAuditEventRepository,
)
from app.infrastructure.repositories.org_file_repository import (
    SQLAlchemyOrgFileRepository,
)
from app.infrastructure.repositories.step_execution_repository import (
    SQLAlchemyStepExecutionRepository,
)
from app.domain.instance_step.step_execution_repository import StepExecutionRepository
from app.infrastructure.repositories.iteration_execution_repository import (
    SQLAlchemyIterationExecutionRepository,
)
from app.infrastructure.repositories.notification_repository import (
    SQLAlchemyNotificationRepository,
)
from app.infrastructure.repositories.site_content_repository import (
    SQLAlchemySiteContentRepository,
)
from app.infrastructure.repositories.documentation_repository import (
    SQLAlchemyDocumentationRepository,
)
from app.infrastructure.repositories.organization_repository import (
    SQLAlchemyOrganizationRepository,
    SQLAlchemyUserRepository,
)
from app.infrastructure.repositories.provider_repository import (
    SQLAlchemyProviderCredentialRepository,
    SQLAlchemyProviderRepository,
    SQLAlchemyProviderServiceRepository,
)
from app.infrastructure.repositories.queue_job_repository import (
    SQLAlchemyQueuedJobRepository,
)
from app.infrastructure.repositories.queue_repository import (
    SQLAlchemyQueueRepository,
)
from app.infrastructure.repositories.prompt_repository import (
    SQLAlchemyPromptRepository,
)
from app.infrastructure.repositories.worker_repository import (
    SQLAlchemyWorkerRepository,
)
from app.infrastructure.repositories.workflow_repository import (
    SQLAlchemyWorkflowRepository,
)
from app.infrastructure.repositories.billing_repository import (
    billing_access_service_for_session,
    billing_account_service_for_session,
    billing_admin_service_for_session,
    billing_sync_service_for_session,
    quota_service_for_session,
)
from app.infrastructure.billing import stripe_provider_from_settings
from app.application.services.billing_access_service import BillingAccessService
from app.application.services.billing_account_service import BillingAccountService
from app.application.services.billing_sync_service import BillingSyncService
from app.application.services.billing_admin_service import BillingAdminService
from app.application.services.quota_service import QuotaService
from app.domain.billing.models import AccessState
from app.domain.common.exceptions import BillingAccessLockedError
from app.config.settings import settings
from app.infrastructure.repositories.organization_secret_repository import (
    SQLAlchemyOrganizationSecretRepository,
)
from app.infrastructure.repositories.marketplace_catalog_repository import (
    SQLAlchemyMarketplaceCatalogRepository,
)
from app.domain.organization_secret.repository import OrganizationSecretRepository
from app.application.services.job_enqueue import JobEnqueueService
from app.domain.provider.models import PackageType
from app.infrastructure.persistence.models import PackageVersionModel
from app.infrastructure.services.package_version_service import PackageVersionService
from app.application.services.prompt_service import PromptService
from app.infrastructure.adapters.registry import AdapterRegistry


class CurrentUser(TypedDict):
    id: str
    username: Optional[str]
    email: Optional[str]
    role: Optional[str]
    # Always present: get_current_user resolves it from the DB (the user->org
    # JOIN is required, so an authenticated user always has an org).
    org_id: str
    org_slug: Optional[str]


_event_bus = InMemoryEventBus()

# Register event handlers
from app.application.event_handlers import register_event_handlers

register_event_handlers(_event_bus)

# WebSocket event handler registration is deferred to avoid a circular import
# chain that forms when the handler modules are loaded at import time.
# Call init_ws_event_handlers() after all modules are loaded.


def init_ws_event_handlers():
    """Must be called after all modules are loaded to avoid circular imports."""
    from app.presentation.websockets.handlers import (
        register_event_handlers as register_ws_event_handlers,
    )

    register_ws_event_handlers(_event_bus)


def get_event_bus() -> EventBus:
    return _event_bus


def get_adapter_registry() -> AdapterRegistry:
    """Initialized at startup; imported lazily to avoid circular import."""
    from main import adapter_registry

    return adapter_registry


def _get_status_publisher(
    conn: Request | WebSocket, session: Optional[AsyncSession] = None
) -> DirectJobStatusPublisher:
    """Create a status publisher wired to the result processor, on the given session when one is passed."""
    result_processor = getattr(conn.app.state, "result_processor", None)
    if result_processor is None:
        raise RuntimeError("result_processor not initialized on app.state")
    if session is not None:
        return DirectJobStatusPublisher(
            functools.partial(result_processor.process_result_in_session, session)
        )
    return DirectJobStatusPublisher(result_processor.process_result)


def get_notifier(request: Request):
    """Get the notifier singleton from app state."""
    notifier = getattr(request.app.state, "notifier", None)
    if notifier is None:
        raise RuntimeError("InstanceNotifier not initialized on app.state")
    return notifier


# =============================================================================
# RLS-aware Database Session Dependencies
# =============================================================================


async def get_db_session_rls(
    session: AsyncSession = Depends(get_db_session),
    user: dict[str, Any] = Depends(get_current_user),
) -> AsyncGenerator[AsyncSession, None]:
    """Org posture on the shared request session.

    Rides Depends(get_db_session), which FastAPI dedupes with the auth
    lookup's session - one pool connection per authenticated request. The
    posture is re-asserted per transaction (see rls_posture), so it survives
    repositories' internal commits.
    """
    org_id = user.get("org_id")
    if not org_id:
        logger.warning("No org_id in user context, RLS policies may block access")
        yield session
        return

    # Verify super_admin against the DB - JWT claims can be stale post-demotion.
    # Fail closed: any mismatch or error denies the privilege.
    is_super_admin = False
    if user.get("role") == "super_admin":
        user_id = user.get("id")
        if user_id:
            try:
                result = await session.execute(
                    text("SELECT role FROM users WHERE id = :uid"),
                    {"uid": user_id},
                )
                row = result.first()
                if row and row[0] == "super_admin":
                    is_super_admin = True
                else:
                    logger.warning(
                        f"JWT claims super_admin but DB role={row[0] if row else 'NOT_FOUND'} "
                        f"for user {user_id} - stale token or tampering"
                    )
            except Exception as e:
                logger.warning(
                    f"Failed to verify super_admin for user {user_id}, "
                    f"denying privilege (fail closed): {e}"
                )

    await set_org_posture(session, str(org_id), is_super_admin=is_super_admin)
    yield session


# =============================================================================
# Repository Dependencies (using RLS-aware sessions for authenticated endpoints)
# =============================================================================


async def get_organization_repository(
    session: AsyncSession = Depends(get_db_session),
) -> AsyncGenerator[OrganizationRepository, None]:
    """Organizations table is NOT RLS-protected; uses plain session."""
    yield SQLAlchemyOrganizationRepository(session)


async def get_user_repository(
    session: AsyncSession = Depends(get_db_session_rls),
) -> AsyncGenerator[UserRepository, None]:
    yield SQLAlchemyUserRepository(session)


async def get_user_repository_bypass(
    session: AsyncSession = Depends(get_db_session_service),
) -> AsyncGenerator[UserRepository, None]:
    """Without RLS. Only for auth (pre-authentication lookup) and super_admin cross-org access."""
    yield SQLAlchemyUserRepository(session)


async def get_user_repository_for_member_write(
    user: dict[str, Any] = Depends(get_current_user),
    rls_repo: UserRepository = Depends(get_user_repository),
    bypass_repo: UserRepository = Depends(get_user_repository_bypass),
) -> UserRepository:
    """Super-admin provisions members cross-org via the service-posture repo; org-admins stay RLS-scoped."""
    if user.get("role") == "super_admin":
        return bypass_repo
    return rls_repo


async def get_workflow_repository(
    session: AsyncSession = Depends(get_db_session_rls),
) -> AsyncGenerator[WorkflowRepository, None]:
    yield SQLAlchemyWorkflowRepository(session)


async def get_workflow_repository_bypass(
    session: AsyncSession = Depends(get_db_session_service),
) -> AsyncGenerator[WorkflowRepository, None]:
    """Without RLS. Only for super_admin cross-org access."""
    yield SQLAlchemyWorkflowRepository(session)


async def get_provider_repository(
    session: AsyncSession = Depends(get_db_session),
) -> AsyncGenerator[ProviderRepository, None]:
    yield SQLAlchemyProviderRepository(session)


async def get_provider_service_repository(
    session: AsyncSession = Depends(get_db_session),
) -> AsyncGenerator[ProviderServiceRepository, None]:
    yield SQLAlchemyProviderServiceRepository(session)


async def get_provider_credential_repository(
    session: AsyncSession = Depends(get_db_session_rls),
) -> AsyncGenerator[ProviderCredentialRepository, None]:
    yield SQLAlchemyProviderCredentialRepository(session)


async def get_instance_repository(
    session: AsyncSession = Depends(get_db_session_rls),
) -> AsyncGenerator[InstanceRepository, None]:
    yield SQLAlchemyInstanceRepository(session)


async def get_instance_repository_bypass(
    session: AsyncSession = Depends(get_db_session_service),
) -> AsyncGenerator[InstanceRepository, None]:
    """Service posture. For the signed public file links, which carry no user; the signature names the org."""
    yield SQLAlchemyInstanceRepository(session)


async def get_step_execution_repository(
    session: AsyncSession = Depends(get_db_session_rls),
) -> AsyncGenerator[StepExecutionRepository, None]:
    """step_executions is not directly RLS-protected; access is scoped via instance FK."""
    yield SQLAlchemyStepExecutionRepository(session)


async def get_notification_repository(
    session: AsyncSession = Depends(get_db_session_rls),
) -> AsyncGenerator[NotificationRepository, None]:
    yield SQLAlchemyNotificationRepository(session)


async def get_site_content_repository(
    session: AsyncSession = Depends(get_db_session),
) -> AsyncGenerator[SiteContentRepository, None]:
    """site_content is NOT RLS-protected (system-wide)."""
    yield SQLAlchemySiteContentRepository(session)


async def get_documentation_repository(
    session: AsyncSession = Depends(get_db_session),
) -> AsyncGenerator[DocumentationRepository, None]:
    """documentation is NOT RLS-protected (global content)."""
    yield SQLAlchemyDocumentationRepository(session)


async def get_queue_repository(
    session: AsyncSession = Depends(get_db_session_rls),
) -> AsyncGenerator[QueueRepository, None]:
    yield SQLAlchemyQueueRepository(session)


async def get_queue_repository_bypass(
    session: AsyncSession = Depends(get_db_session_service),
) -> AsyncGenerator[QueueRepository, None]:
    """Without RLS. Only for worker registration and heartbeat, which carry no user org context."""
    yield SQLAlchemyQueueRepository(session)


async def get_worker_repository(
    session: AsyncSession = Depends(get_db_session),
) -> AsyncGenerator[WorkerRepository, None]:
    """Workers table is NOT RLS-protected (shared infrastructure)."""
    yield SQLAlchemyWorkerRepository(session)


async def get_queued_job_repository(
    session: AsyncSession = Depends(get_db_session_rls),
) -> AsyncGenerator[QueuedJobRepository, None]:
    yield SQLAlchemyQueuedJobRepository(session)


async def get_queued_job_repository_bypass(
    session: AsyncSession = Depends(get_db_session_service),
) -> AsyncGenerator[QueuedJobRepository, None]:
    """Without RLS. Only for worker endpoints, which carry no user org context."""
    yield SQLAlchemyQueuedJobRepository(session)


async def get_org_file_repository(
    session: AsyncSession = Depends(get_db_session_rls),
) -> AsyncGenerator[OrgFileRepository, None]:
    yield SQLAlchemyOrgFileRepository(session)


async def get_organization_secret_repository(
    session: AsyncSession = Depends(get_db_session_rls),
) -> AsyncGenerator[OrganizationSecretRepository, None]:
    yield SQLAlchemyOrganizationSecretRepository(session)


async def get_organization_secret_repository_bypass(
    session: AsyncSession = Depends(get_db_session_service),
) -> AsyncGenerator[OrganizationSecretRepository, None]:
    """Without RLS. Only for marketplace entitlement token lookup (cross-org)."""
    yield SQLAlchemyOrganizationSecretRepository(session)


async def get_marketplace_catalog_repository(
    session: AsyncSession = Depends(get_db_session),
) -> AsyncGenerator[SQLAlchemyMarketplaceCatalogRepository, None]:
    """Marketplace catalogs are NOT RLS-protected (system-wide)."""
    yield SQLAlchemyMarketplaceCatalogRepository(session)


async def get_provider_credential_repository_bypass(
    session: AsyncSession = Depends(get_db_session_service),
) -> AsyncGenerator[ProviderCredentialRepository, None]:
    """Without RLS. Only for worker endpoints and OAuth callbacks (no user context yet)."""
    yield SQLAlchemyProviderCredentialRepository(session)


async def get_provider_repository_bypass(
    session: AsyncSession = Depends(get_db_session_service),
) -> AsyncGenerator[ProviderRepository, None]:
    """Without RLS. Only for worker credential endpoints and OAuth callbacks."""
    yield SQLAlchemyProviderRepository(session)


def get_password_service() -> PasswordService:
    return PasswordService()


async def get_quota_service(
    session: AsyncSession = Depends(get_db_session_rls),
    organization_repo: OrganizationRepository = Depends(get_organization_repository),
) -> QuotaService:
    """Plan quota checks on the request's org-posture session."""
    return quota_service_for_session(session, organization_repo)


async def get_quota_service_bypass(
    session: AsyncSession = Depends(get_db_session_service),
    organization_repo: OrganizationRepository = Depends(get_organization_repository),
) -> QuotaService:
    """Plan quota checks under service posture, for super-admin writes into another org."""
    return quota_service_for_session(session, organization_repo)


async def get_quota_service_for_member_write(
    user: dict[str, Any] = Depends(get_current_user),
    rls_service: QuotaService = Depends(get_quota_service),
    bypass_service: QuotaService = Depends(get_quota_service_bypass),
) -> QuotaService:
    """Super-admin member writes read the target org's plan under service posture; org-admins stay RLS-scoped."""
    if user.get("role") == "super_admin":
        return bypass_service
    return rls_service


async def get_organization_service(
    organization_repo: OrganizationRepository = Depends(get_organization_repository),
    user_repo: UserRepository = Depends(get_user_repository),
    event_bus: EventBus = Depends(get_event_bus),
    password_service: PasswordService = Depends(get_password_service),
    quota_service: QuotaService = Depends(get_quota_service),
) -> OrganizationService:
    return OrganizationService(
        organization_repository=organization_repo,
        user_repository=user_repo,
        event_bus=event_bus,
        password_service=password_service,
        quota_service=quota_service,
    )


async def get_billing_admin_service(
    session: AsyncSession = Depends(get_db_session_service),
    organization_repo: OrganizationRepository = Depends(get_organization_repository),
    event_bus: EventBus = Depends(get_event_bus),
) -> BillingAdminService:
    """Super-admin only: plans, grants and overrides span every org, so service posture."""
    return billing_admin_service_for_session(
        session,
        organization_repo,
        stripe_provider_from_settings(settings),
        settings.stripe_configured,
        event_bus,
    )


async def get_email_service(
    session: AsyncSession = Depends(get_db_session_service),
) -> EmailService:
    """Super-admin only: the deployment's SMTP settings and outbox, so service posture."""
    from app.infrastructure.email.factory import email_service_for_session

    return email_service_for_session(session)


async def get_setup_checklist_service(
    session: AsyncSession = Depends(get_db_session_service),
) -> SetupChecklistService:
    """Super-admin only: reads deployment-wide settings, so service posture."""
    from app.infrastructure.repositories.billing_repository import (
        SQLAlchemyBillingPlanRepository,
        SQLAlchemyBillingSettingsRepository,
    )
    from app.infrastructure.repositories.email_repository import (
        SQLAlchemyEmailSettingsRepository,
        SQLAlchemyOutboundEmailRepository,
    )

    return SetupChecklistService(
        site_content=SQLAlchemySiteContentRepository(session),
        email_settings=SQLAlchemyEmailSettingsRepository(session),
        outbox=SQLAlchemyOutboundEmailRepository(session),
        billing_settings=SQLAlchemyBillingSettingsRepository(session),
        billing_plans=SQLAlchemyBillingPlanRepository(session),
        frontend_url=settings.FRONTEND_URL,
        public_api_url=settings.external_api_base,
        stripe_configured=settings.stripe_configured,
    )


async def get_contact_mail_service(
    session: AsyncSession = Depends(get_db_session_service),
) -> ContactMailService:
    """The public contact form has no user, so service posture."""
    from app.infrastructure.email.factory import email_service_for_session

    return ContactMailService(
        email_service=email_service_for_session(session),
        organizations=SQLAlchemyOrganizationRepository(session),
        users=SQLAlchemyUserRepository(session),
    )


async def get_contact_message_service(
    session: AsyncSession = Depends(get_db_session_service),
    mail: ContactMailService = Depends(get_contact_mail_service),
) -> ContactMessageService:
    """The public form stores without a user and the inbox is super-admin only, so service posture."""
    from app.infrastructure.repositories.contact_message_repository import SQLAlchemyContactMessageRepository

    return ContactMessageService(repository=SQLAlchemyContactMessageRepository(session), mail=mail)


async def get_notification_email_service(
    session: AsyncSession = Depends(get_db_session_service),
) -> NotificationEmailService:
    """Notification email preferences and one-click unsubscribe; unsubscribe has no user context, so service posture."""
    from app.infrastructure.email.notification_factory import notification_email_service_for_session

    return notification_email_service_for_session(session)


async def get_account_email_service(
    session: AsyncSession = Depends(get_db_session_service),
) -> AccountEmailService:
    """Public and admin account mail: runs before sign-in, so service posture."""
    from app.infrastructure.email.factory import account_email_service_for_session

    return account_email_service_for_session(session)


async def get_billing_account_service(
    session: AsyncSession = Depends(get_db_session_rls),
    organization_repo: OrganizationRepository = Depends(get_organization_repository),
    event_bus: EventBus = Depends(get_event_bus),
) -> BillingAccountService:
    """An organization's own billing on the request's org-posture session."""
    return billing_account_service_for_session(
        session,
        organization_repo,
        stripe_provider_from_settings(settings),
        settings.FRONTEND_URL,
        event_bus,
    )


async def get_billing_account_service_bypass(
    session: AsyncSession = Depends(get_db_session_service),
    organization_repo: OrganizationRepository = Depends(get_organization_repository),
    event_bus: EventBus = Depends(get_event_bus),
) -> BillingAccountService:
    """Service posture: the super-admin quota routes and registration read any org's account."""
    return billing_account_service_for_session(
        session,
        organization_repo,
        stripe_provider_from_settings(settings),
        settings.FRONTEND_URL,
        event_bus,
    )


async def get_billing_sync_service(
    session: AsyncSession = Depends(get_db_session_rls),
    event_bus: EventBus = Depends(get_event_bus),
) -> Optional[BillingSyncService]:
    """An organization's refresh from the provider on the request's org-posture session; None until Stripe is configured."""
    provider = stripe_provider_from_settings(settings)
    if provider is None:
        return None
    return billing_sync_service_for_session(session, provider, event_bus)


async def get_billing_sync_service_bypass(
    session: AsyncSession = Depends(get_db_session_service),
    event_bus: EventBus = Depends(get_event_bus),
) -> Optional[BillingSyncService]:
    """Service posture: the super-admin refresh of any organization from the provider."""
    provider = stripe_provider_from_settings(settings)
    if provider is None:
        return None
    return billing_sync_service_for_session(session, provider, event_bus)


async def get_billing_access_service(
    session: AsyncSession = Depends(get_db_session_rls),
    organization_repo: OrganizationRepository = Depends(get_organization_repository),
) -> BillingAccessService:
    """The access matrix on the request's org-posture session."""
    return billing_access_service_for_session(session, organization_repo)


async def get_billing_access_service_bypass(
    session: AsyncSession = Depends(get_db_session_service),
    organization_repo: OrganizationRepository = Depends(get_organization_repository),
) -> BillingAccessService:
    """The access matrix under service posture, for sign-in before any org posture exists."""
    return billing_access_service_for_session(session, organization_repo)


async def enforce_billing_access(
    user: dict[str, Any] = Depends(get_current_user),
    service: BillingAccessService = Depends(get_billing_access_service),
) -> None:
    """Router dependency: an organization locked for want of a plan reaches only billing and auth."""
    if user.get("role") == "super_admin":
        return
    decision = await service.decide(UUID(str(user["org_id"])))
    if decision.state is AccessState.LOCKED:
        raise BillingAccessLockedError()


async def get_organization_member_service(
    organization_repo: OrganizationRepository = Depends(get_organization_repository),
    user_repo: UserRepository = Depends(get_user_repository_for_member_write),
    event_bus: EventBus = Depends(get_event_bus),
    password_service: PasswordService = Depends(get_password_service),
    quota_service: QuotaService = Depends(get_quota_service_for_member_write),
) -> OrganizationService:
    """Member-create service: super-admin writes cross-org under service posture."""
    return OrganizationService(
        organization_repository=organization_repo,
        user_repository=user_repo,
        event_bus=event_bus,
        password_service=password_service,
        quota_service=quota_service,
    )


async def get_workflow_service(
    workflow_repo: WorkflowRepository = Depends(get_workflow_repository),
    event_bus: EventBus = Depends(get_event_bus),
    provider_repo: ProviderRepository = Depends(get_provider_repository),
    secret_repo: OrganizationSecretRepository = Depends(
        get_organization_secret_repository
    ),
    quota_service: QuotaService = Depends(get_quota_service),
) -> WorkflowService:
    return WorkflowService(
        workflow_repository=workflow_repo,
        event_bus=event_bus,
        provider_repository=provider_repo,
        organization_secret_repository=secret_repo,
        quota_service=quota_service,
    )


async def get_provider_service(
    provider_repo: ProviderRepository = Depends(get_provider_repository),
    credential_repo: ProviderCredentialRepository = Depends(
        get_provider_credential_repository
    ),
    event_bus: EventBus = Depends(get_event_bus),
    provider_service_repo: ProviderServiceRepository = Depends(
        get_provider_service_repository
    ),
    quota_service: QuotaService = Depends(get_quota_service),
) -> ProviderServiceClass:
    return ProviderServiceClass(
        provider_repo=provider_repo,
        credential_repo=credential_repo,
        event_bus=event_bus,
        provider_service_repo=provider_service_repo,
        quota_service=quota_service,
    )


async def get_instance_service(
    request: Request,
    instance_repo: InstanceRepository = Depends(get_instance_repository),
    step_execution_repo: StepExecutionRepository = Depends(
        get_step_execution_repository
    ),
    workflow_repo: WorkflowRepository = Depends(get_workflow_repository),
    organization_repo: OrganizationRepository = Depends(get_organization_repository),
    provider_repo: ProviderRepository = Depends(get_provider_repository),
    provider_service_repo: ProviderServiceRepository = Depends(
        get_provider_service_repository
    ),
    credential_repo: ProviderCredentialRepository = Depends(
        get_provider_credential_repository
    ),
    resource_repo: OrgFileRepository = Depends(get_org_file_repository),
    event_bus: EventBus = Depends(get_event_bus),
    session: AsyncSession = Depends(get_db_session),
    quota_service: QuotaService = Depends(get_quota_service),
) -> InstanceService:
    # Uses same session for consistency within request
    workflow_repo_for_enqueue = SQLAlchemyWorkflowRepository(session)
    queued_job_repo = SQLAlchemyQueuedJobRepository(session)
    iteration_execution_repo = SQLAlchemyIterationExecutionRepository(session)
    prompt_repo = SQLAlchemyPromptRepository(session)
    prompt_service = PromptService(repository=prompt_repo)
    status_publisher = _get_status_publisher(request, session)
    job_enqueue_service = JobEnqueueService(
        workflow_repository=workflow_repo_for_enqueue,
        credential_repository=credential_repo,
        provider_repository=provider_repo,
        provider_service_repository=provider_service_repo,
        organization_repository=organization_repo,
        queued_job_repository=queued_job_repo,
        prompt_service=prompt_service,
        status_publisher=status_publisher,
        iteration_execution_repository=iteration_execution_repo,
        step_execution_repository=step_execution_repo,
        notification_repository=SQLAlchemyNotificationRepository(session),
        user_repository=SQLAlchemyUserRepository(session),
    )

    return InstanceService(
        instance_repository=instance_repo,
        step_execution_repository=step_execution_repo,
        workflow_repository=workflow_repo,
        organization_repository=organization_repo,
        event_bus=event_bus,
        provider_repository=provider_repo,
        credential_repository=credential_repo,
        job_enqueue_service=job_enqueue_service,
        resource_repository=resource_repo,
        queued_job_repository=queued_job_repo,
        iteration_execution_repository=iteration_execution_repo,
        notifier=getattr(request.app.state, "notifier", None),
        quota_service=quota_service,
    )


async def get_instance_service_bypass(
    request: Request,
    session: AsyncSession = Depends(get_db_session_service),
    event_bus: EventBus = Depends(get_event_bus),
) -> InstanceService:
    """Service posture (RLS bypass). Only for public webhook endpoints; security enforced by token lookup."""
    # Create all repositories without RLS
    instance_repo = SQLAlchemyInstanceRepository(session)
    step_execution_repo = SQLAlchemyStepExecutionRepository(session)
    workflow_repo = SQLAlchemyWorkflowRepository(session)
    organization_repo = SQLAlchemyOrganizationRepository(session)
    provider_repo = SQLAlchemyProviderRepository(session)
    provider_service_repo = SQLAlchemyProviderServiceRepository(session)
    credential_repo = SQLAlchemyProviderCredentialRepository(session)
    queued_job_repo = SQLAlchemyQueuedJobRepository(session)
    step_execution_repo = SQLAlchemyStepExecutionRepository(session)

    pt_repo = SQLAlchemyPromptRepository(session)
    pt_service = PromptService(repository=pt_repo)
    iteration_execution_repo = SQLAlchemyIterationExecutionRepository(session)
    status_publisher = _get_status_publisher(request)
    job_enqueue_service = JobEnqueueService(
        workflow_repository=workflow_repo,
        credential_repository=credential_repo,
        provider_repository=provider_repo,
        provider_service_repository=provider_service_repo,
        organization_repository=organization_repo,
        queued_job_repository=queued_job_repo,
        prompt_service=pt_service,
        status_publisher=status_publisher,
        iteration_execution_repository=iteration_execution_repo,
        step_execution_repository=step_execution_repo,
        notification_repository=SQLAlchemyNotificationRepository(session),
        user_repository=SQLAlchemyUserRepository(session),
    )

    return InstanceService(
        instance_repository=instance_repo,
        step_execution_repository=step_execution_repo,
        workflow_repository=workflow_repo,
        organization_repository=organization_repo,
        event_bus=event_bus,
        provider_repository=provider_repo,
        credential_repository=credential_repo,
        job_enqueue_service=job_enqueue_service,
        queued_job_repository=queued_job_repo,
        iteration_execution_repository=iteration_execution_repo,
        notifier=getattr(request.app.state, "notifier", None),
        quota_service=quota_service_for_session(session, organization_repo),
    )


async def get_notification_service(
    notification_repo: NotificationRepository = Depends(get_notification_repository),
    event_bus: EventBus = Depends(get_event_bus),
) -> NotificationService:
    return NotificationService(notification_repo, event_bus)


async def get_site_content_service(
    repo: SiteContentRepository = Depends(get_site_content_repository),
) -> SiteContentService:
    return SiteContentService(repo=repo)


async def get_org_file_service(
    resource_repo: OrgFileRepository = Depends(get_org_file_repository),
    instance_repo: InstanceRepository = Depends(get_instance_repository),
    workflow_repo: WorkflowRepository = Depends(get_workflow_repository),
    event_bus: EventBus = Depends(get_event_bus),
    step_execution_repo: StepExecutionRepository = Depends(
        get_step_execution_repository
    ),
    quota_service: QuotaService = Depends(get_quota_service),
) -> OrgFileService:
    return OrgFileService(
        resource_repository=resource_repo,
        instance_repository=instance_repo,
        workflow_repository=workflow_repo,
        event_bus=event_bus,
        step_execution_repository=step_execution_repo,
        quota_service=quota_service,
    )


async def get_org_file_service_bypass(
    session: AsyncSession = Depends(get_db_session_service),
    event_bus: EventBus = Depends(get_event_bus),
) -> OrgFileService:
    """Service posture. For worker endpoints and the super-admin stats and storage routes, which read across orgs."""
    resource_repo = SQLAlchemyOrgFileRepository(session)
    instance_repo = SQLAlchemyInstanceRepository(session)
    workflow_repo = SQLAlchemyWorkflowRepository(session)
    step_execution_repo = SQLAlchemyStepExecutionRepository(session)

    return OrgFileService(
        resource_repository=resource_repo,
        instance_repository=instance_repo,
        workflow_repository=workflow_repo,
        event_bus=event_bus,
        step_execution_repository=step_execution_repo,
    )


async def get_queue_service(
    queue_repo: QueueRepository = Depends(get_queue_repository),
    worker_repo: WorkerRepository = Depends(get_worker_repository),
    step_execution_repo: QueuedJobRepository = Depends(get_queued_job_repository),
    event_bus: EventBus = Depends(get_event_bus),
) -> QueueService:
    return QueueService(
        queue_repository=queue_repo,
        worker_repository=worker_repo,
        step_execution_repository=step_execution_repo,
        event_bus=event_bus,
    )


async def get_queue_service_bypass(
    queue_repo: QueueRepository = Depends(get_queue_repository_bypass),
    worker_repo: WorkerRepository = Depends(get_worker_repository),
    step_execution_repo: QueuedJobRepository = Depends(
        get_queued_job_repository_bypass
    ),
    event_bus: EventBus = Depends(get_event_bus),
) -> QueueService:
    """Without RLS. Only for worker registration and heartbeat, which carry no user org context."""
    return QueueService(
        queue_repository=queue_repo,
        worker_repository=worker_repo,
        step_execution_repository=step_execution_repo,
        event_bus=event_bus,
    )


async def get_audit_repository() -> "AuditEventRepositoryABC":
    """Audit writes run on their own short-lived session, never the request's.

    They must commit independently of the request transaction (log-then-raise
    on denial paths) and audit_repository.create()'s commit would otherwise
    commit a shared request session mid-flight. Service posture: audit_events
    is RLS-enabled and these sessions carry no org context.
    """
    from app.infrastructure.persistence.database import db

    return SessionPerCallAuditEventRepository(db.get_service_session_factory())


async def get_audit_service(
    repository: "AuditEventRepositoryABC" = Depends(get_audit_repository),
) -> AuditService:
    return AuditService(repository)


async def get_public_content_service(
    org_repo: OrganizationRepository = Depends(get_organization_repository),
    user_repo: UserRepository = Depends(get_user_repository_bypass),
    site_content_repo: SiteContentRepository = Depends(get_site_content_repository),
) -> PublicContentService:
    """For unauthenticated endpoints; uses bypass repo since no user context exists yet."""
    return PublicContentService(
        organization_repo=org_repo,
        user_repo=user_repo,
        site_content_repo=site_content_repo,
    )


async def get_system_health_service(
    session: AsyncSession = Depends(get_db_session_service),
) -> SystemHealthService:
    """Service posture. Every route on this service is super-admin only and reads across orgs."""
    return SystemHealthService(session=session)


async def get_package_management_service(
    session: AsyncSession = Depends(get_db_session_service),
) -> PackageManagementService:
    """Service posture. Package management writes provider_credentials across every org."""
    return PackageManagementService(session=session)


async def get_active_provider_package_versions(
    session: AsyncSession = Depends(get_db_session),
) -> list[PackageVersionModel]:
    return await PackageVersionService.list_active(session, PackageType.PROVIDER)


async def get_webhook_service_public(
    request: Request,
    session: AsyncSession = Depends(get_db_session_service),
    event_bus: EventBus = Depends(get_event_bus),
    instance_service: InstanceService = Depends(get_instance_service_bypass),
) -> WebhookService:
    """Service posture (RLS bypass). Only for public webhook endpoints; security enforced by token lookup."""
    workflow_repository = SQLAlchemyWorkflowRepository(session)
    # Provider-completion callbacks route a result through the same processor a
    # worker submission uses; reuse the instance-service's enqueue collaborator
    # so the seeded retrieve job shares this request's session.
    result_processor = getattr(request.app.state, "result_processor", None)

    return WebhookService(
        workflow_repository=workflow_repository,
        instance_service=instance_service,
        event_bus=event_bus,
        provider_repository=SQLAlchemyProviderRepository(session),
        provider_service_repository=SQLAlchemyProviderServiceRepository(session),
        provider_credential_repository=SQLAlchemyProviderCredentialRepository(session),
        instance_repository=SQLAlchemyInstanceRepository(session),
        step_execution_repository=SQLAlchemyStepExecutionRepository(session),
        iteration_execution_repository=SQLAlchemyIterationExecutionRepository(session),
        job_enqueue_service=instance_service.job_enqueue_service,
        process_result_fn=(
            result_processor.process_result if result_processor else None
        ),
        form_field_resolver=FormFieldResolver(
            provider_service_repository=SQLAlchemyProviderServiceRepository(session),
            prompt_repository=SQLAlchemyPromptRepository(session),
        ),
        organization_secret_repository=SQLAlchemyOrganizationSecretRepository(session),
    )


async def _log_access_denied_org_audit(
    user: CurrentUser,
    requested_org_id: str,
    audit_repository: Optional["AuditEventRepositoryABC"],
) -> None:
    """Log organization access denied to audit DB."""
    try:
        from app.domain.audit.models import (
            AuditAction,
            AuditActorType,
            AuditCategory,
            AuditSeverity,
            AuditStatus,
            ResourceType,
        )
        from uuid import UUID

        user_id_str = user.get("id") or user.get("sub") or ""
        user_org_id = user.get("org_id")

        repository = audit_repository or await get_audit_repository()
        await AuditService(repository).log_event(
            actor_id=UUID(str(user_id_str)) if user_id_str else None,
            actor_type=AuditActorType(user.get("role") or "user"),
            action=AuditAction.ACCESS_DENIED,
            resource_type=ResourceType.ORGANIZATION,
            organization_id=UUID(user_org_id) if user_org_id else None,
            severity=AuditSeverity.WARNING,
            category=AuditCategory.SECURITY,
            status=AuditStatus.FAILED,
            error_message=f"Org '{user_org_id}' cannot access org '{requested_org_id}'",
            metadata={
                "denial_type": "organization",
                "user_org_id": str(user_org_id) if user_org_id else None,
                "requested_org_id": requested_org_id,
            },
        )
    except Exception:
        import logging

        logging.getLogger(__name__).warning(
            "Failed to log access denied org audit event"
        )


async def validate_organization_access(
    organization_id: str,
    user: CurrentUser,
    audit_repository: Optional["AuditEventRepositoryABC"] = None,
) -> None:
    """Hard org boundary - even super_admin cannot access another org's operational data."""
    from fastapi import HTTPException, status

    user_org_id = user.get("org_id")

    if user_org_id != organization_id:
        await _log_access_denied_org_audit(user, organization_id, audit_repository)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this organization",
        )


async def validate_organization_access_or_super_admin(
    organization_id: str,
    user: CurrentUser,
    audit_repository: Optional["AuditEventRepositoryABC"] = None,
) -> None:
    """Like validate_organization_access but super_admin may pass through for read-only support access."""
    from fastapi import HTTPException, status

    user_org_id = user.get("org_id")
    user_role = user.get("role", "")

    if user_role == Role.SUPER_ADMIN:
        return

    if user_org_id != organization_id:
        await _log_access_denied_org_audit(user, organization_id, audit_repository)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this organization",
        )


async def verify_org_access(
    organization_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    audit_repository: "AuditEventRepositoryABC" = Depends(get_audit_repository),
) -> UUID:
    """Dependency for org_id path param. Super_admin passes; others restricted to own org."""
    await validate_organization_access_or_super_admin(
        str(organization_id), user, audit_repository
    )
    return organization_id


async def verify_org_access_strict(
    organization_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    audit_repository: "AuditEventRepositoryABC" = Depends(get_audit_repository),
) -> UUID:
    """Strict variant - even super_admin cannot cross org boundaries."""
    await validate_organization_access(str(organization_id), user, audit_repository)
    return organization_id


# =============================================================================
# WebSocket Dependencies (No OAuth2PasswordBearer - handles auth manually)
# =============================================================================


async def get_instance_service_for_ws(
    websocket: WebSocket,
    session: AsyncSession = Depends(get_db_session_service),
    event_bus: EventBus = Depends(get_event_bus),
) -> InstanceService:
    """
    WebSocket variant. Takes WebSocket not Request - FastAPI does not inject Request for WS endpoints.
    Auth is handled by the WS handler; all authorization checks are the handler's responsibility.
    Same session dep as the handler so FastAPI dedupes to ONE connection per socket.
    """
    # Create all repositories without RLS (WebSocket auth is handled separately)
    instance_repo = SQLAlchemyInstanceRepository(session)
    step_execution_repo = SQLAlchemyStepExecutionRepository(session)
    workflow_repo = SQLAlchemyWorkflowRepository(session)
    organization_repo = SQLAlchemyOrganizationRepository(session)
    provider_repo = SQLAlchemyProviderRepository(session)
    provider_service_repo = SQLAlchemyProviderServiceRepository(session)
    credential_repo = SQLAlchemyProviderCredentialRepository(session)
    queued_job_repo = SQLAlchemyQueuedJobRepository(session)
    step_execution_repo = SQLAlchemyStepExecutionRepository(session)

    pt_repo2 = SQLAlchemyPromptRepository(session)
    pt_service2 = PromptService(repository=pt_repo2)
    iteration_execution_repo = SQLAlchemyIterationExecutionRepository(session)
    status_publisher = _get_status_publisher(websocket)
    job_enqueue_service = JobEnqueueService(
        workflow_repository=workflow_repo,
        credential_repository=credential_repo,
        provider_repository=provider_repo,
        provider_service_repository=provider_service_repo,
        organization_repository=organization_repo,
        queued_job_repository=queued_job_repo,
        prompt_service=pt_service2,
        status_publisher=status_publisher,
        iteration_execution_repository=iteration_execution_repo,
        step_execution_repository=step_execution_repo,
        notification_repository=SQLAlchemyNotificationRepository(session),
        user_repository=SQLAlchemyUserRepository(session),
    )

    return InstanceService(
        instance_repository=instance_repo,
        step_execution_repository=step_execution_repo,
        workflow_repository=workflow_repo,
        organization_repository=organization_repo,
        event_bus=event_bus,
        provider_repository=provider_repo,
        credential_repository=credential_repo,
        job_enqueue_service=job_enqueue_service,
        iteration_execution_repository=iteration_execution_repo,
        notifier=getattr(websocket.app.state, "notifier", None),
        quota_service=quota_service_for_session(session, organization_repo),
    )


async def get_organization_service_for_ws(
    session: AsyncSession = Depends(get_db_session_service),
    event_bus: EventBus = Depends(get_event_bus),
) -> OrganizationService:
    """WebSocket variant; shares the handler's session so FastAPI dedupes to one connection per socket."""
    # Create repositories without RLS
    organization_repo = SQLAlchemyOrganizationRepository(session)
    user_repo = SQLAlchemyUserRepository(session)

    return OrganizationService(
        organization_repository=organization_repo,
        user_repository=user_repo,
        event_bus=event_bus,
        password_service=PasswordService(),
    )


# =============================================================================
# Prompt Dependencies
# =============================================================================


async def get_prompt_repository(
    session: AsyncSession = Depends(get_db_session_rls),
) -> AsyncGenerator[PromptRepository, None]:
    yield SQLAlchemyPromptRepository(session)


async def get_prompt_service(
    repo: PromptRepository = Depends(get_prompt_repository),
) -> PromptService:
    return PromptService(repository=repo)


# Role-based access control dependencies with explicit type annotations
require_super_admin: RoleChecker = RoleChecker(allowed_roles=[Role.SUPER_ADMIN])
require_admin: RoleChecker = RoleChecker(allowed_roles=[Role.ADMIN, Role.SUPER_ADMIN])
require_user: RoleChecker = RoleChecker(
    allowed_roles=[Role.USER, Role.ADMIN, Role.SUPER_ADMIN]
)


def require_tenant(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    """Block super_admin from tenant-scoped operations (e.g. running instances).

    Super admins manage the platform - they don't own tenant data. Attach this
    dependency to any endpoint where super_admin execution would violate tenant
    isolation.
    """
    from fastapi import HTTPException, status

    if user.get("role") == "super_admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform admins cannot perform tenant operations",
        )
    return user
