# api/app/presentation/api/auth.py

"""Authentication API endpoints."""

from typing import Any, Dict, Optional
import uuid
import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr

from app.domain.organization.repository import (
    OrganizationRepository,
    UserRepository,
)
from app.domain.organization.models import User, Role
from app.infrastructure.auth.jwt import (
    create_access_token,
    create_refresh_token,
    verify_refresh_token,
)
from app.infrastructure.auth.password import (
    verify_password,
    hash_password,
    is_one_time_hash,
)
from app.application.services.audit_service import AuditService
from app.application.services.organization.org_creation import (
    create_organization_with_generated_slug,
)
from app.domain.audit.models import (
    AuditAction,
    AuditActorType,
    AuditCategory,
    AuditSeverity,
    AuditStatus,
    ResourceType,
)
from app.application.services.public_content_service import PublicContentService
from app.application.services.billing_access_service import BillingAccessService
from app.application.services.billing_account_service import BillingAccountService
from app.domain.billing.models import AccessState
from app.domain.common.exceptions import BillingAccessLockedError
from app.application.services.account_email_service import AccountEmailService
from app.presentation.api.abuse_guard import AbuseGuard, get_abuse_guard
from app.domain.common.exceptions import AuthorizationError
from app.presentation.api.dependencies import (
    get_account_email_service,
    get_audit_service,
    get_billing_access_service_bypass,
    get_billing_account_service_bypass,
    get_organization_repository,
    get_public_content_service,
    get_user_repository_bypass,
)
from app.infrastructure.auth.jwt import get_current_user
from app.presentation.api.public import get_allow_registration

logger = logging.getLogger(__name__)

router = APIRouter()

# Stands in for a failed sign-in's typed name when it names no user.
UNKNOWN_LOGIN_USERNAME = "[unknown user]"


class RegisterRequest(BaseModel):
    first_name: str
    last_name: str
    email: EmailStr
    password: str
    plan_slug: Optional[str] = None
    annual: bool = False
    turnstile_token: Optional[str] = None


class RefreshRequest(BaseModel):
    refresh_token: str


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    request: RegisterRequest,
    http_request: Request,
    public_content_service: PublicContentService = Depends(get_public_content_service),
    user_repository: UserRepository = Depends(get_user_repository_bypass),
    organization_repository: OrganizationRepository = Depends(
        get_organization_repository
    ),
    audit_service: AuditService = Depends(get_audit_service),
    billing: BillingAccountService = Depends(get_billing_account_service_bypass),
    account_mail: AccountEmailService = Depends(get_account_email_service),
    guard: AbuseGuard = Depends(get_abuse_guard),
) -> Dict[str, str]:
    """Public. Creates org + admin user + returns JWT. 403 if registration disabled; 429 past its rate limit; 400 when Turnstile is on and fails.

    With a paid plan_slug and billing on, the response carries checkout_url for the new org.
    With email on, the account waits for its address to be confirmed and the response is
    {"verification_required": "true"}, the same whether or not the address already had an account.
    """
    if not await get_allow_registration(public_content_service):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Registration is currently disabled",
        )
    await guard.check(http_request, "register", str(request.email), request.turnstile_token)

    mail_on = await account_mail.mail_enabled()
    existing_user = await user_repository.get_by_email(request.email)
    if existing_user and mail_on:
        await account_mail.notify_existing_registration(existing_user)
        return dict(VERIFICATION_REQUIRED)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )

    org_name = f"{request.first_name} {request.last_name}'s Organization"
    organization, _ = await create_organization_with_generated_slug(
        organization_repository, name=org_name
    )

    hashed_password = hash_password(request.password)

    # Username from email local-part, sanitized to alnum/-/_, then min length 3
    username_base = request.email.split("@")[0]
    username = "".join(
        c if c.isalnum() or c in ["-", "_"] else "" for c in username_base
    )
    if len(username) < 3:
        username = f"user_{str(uuid.uuid4())[:8]}"

    user = User.create(
        username=username,
        email=request.email,
        hashed_password=hashed_password,
        organization_id=organization.id,
        role=Role.ADMIN,
        first_name=request.first_name,
        last_name=request.last_name,
    )

    if not mail_on:
        user.activate()

    user = await user_repository.create(user)

    try:
        await audit_service.log_event(
            actor_id=user.id,
            actor_type=AuditActorType(user.role.value),
            action=AuditAction.CREATE,
            resource_type=ResourceType.USER,
            resource_id=user.id,
            resource_name=user.email.email,
            organization_id=organization.id,
            severity=AuditSeverity.INFO,
            category=AuditCategory.SECURITY,
            metadata={
                "registration": True,
                "org_name": org_name,
            },
        )
    except Exception:
        pass

    if mail_on:
        await account_mail.start_verification(
            user, {"plan_slug": request.plan_slug, "annual": request.annual}
        )
        return dict(VERIFICATION_REQUIRED)

    response = _session_tokens(user)
    checkout_url = await _checkout_for_plan(
        billing, organization.id, request.plan_slug, request.annual, request.email
    )
    if checkout_url:
        response["checkout_url"] = checkout_url
    return response


# The register answer while email is on: identical for a new and an existing address
VERIFICATION_REQUIRED = {"verification_required": "true"}


def _session_tokens(user: User) -> Dict[str, str]:
    """Minimal token: a signed session pointer. role/display claims are resolved
    from the DB in get_current_user, never trusted from the token."""
    token_data: Dict[str, Any] = {"sub": str(user.id)}
    return {
        "access_token": create_access_token(token_data),
        "refresh_token": create_refresh_token(str(user.id)),
        "token_type": "bearer",
    }


async def _checkout_for_plan(
    billing: BillingAccountService,
    organization_id: uuid.UUID,
    plan_slug: Optional[str],
    annual: bool,
    email: str,
) -> Optional[str]:
    """A checkout URL when the registration named a paid plan and billing is on; else None."""
    if not plan_slug:
        return None
    settings = await billing.settings_repository.get()
    if settings is None or not settings.enabled:
        return None
    plan = await billing.plan_repository.get_by_slug(plan_slug)
    if plan is None or not plan.is_active or plan.price_cents <= 0:
        return None
    annual = annual and plan.offers_annual and bool(plan.provider_annual_price_id)
    return await billing.start_checkout(organization_id, plan.id, email, annual=annual)


class EmailOnlyRequest(BaseModel):
    email: EmailStr
    turnstile_token: Optional[str] = None


class TokenPasswordRequest(BaseModel):
    token: str
    password: str


class TokenRequest(BaseModel):
    token: str


# Answer to forgot-password and resend-verification, whether or not the address has an account
CHECK_YOUR_EMAIL = {"message": "If that address has an account, we sent it an email."}


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
async def forgot_password(
    body: EmailOnlyRequest,
    request: Request,
    account_mail: AccountEmailService = Depends(get_account_email_service),
    guard: AbuseGuard = Depends(get_abuse_guard),
) -> Dict[str, str]:
    """Public. Mails a reset link when the address has an account and email is on; the answer never says which."""
    await guard.check(request, "forgot_password", str(body.email), body.turnstile_token)
    await account_mail.request_password_reset(str(body.email))
    return dict(CHECK_YOUR_EMAIL)


@router.post("/reset-password")
async def reset_password(
    body: TokenPasswordRequest,
    account_mail: AccountEmailService = Depends(get_account_email_service),
    audit_service: AuditService = Depends(get_audit_service),
) -> Dict[str, str]:
    """Public. Sets a new password from a reset link and signs out every session."""
    user = await account_mail.reset_password(body.token, body.password)
    await _audit_account(audit_service, user, AuditAction.UPDATE, {"password_reset": True})
    return {"message": "Your password is changed. Sign in with it now."}


@router.post("/resend-verification", status_code=status.HTTP_202_ACCEPTED)
async def resend_verification(
    body: EmailOnlyRequest,
    request: Request,
    account_mail: AccountEmailService = Depends(get_account_email_service),
    guard: AbuseGuard = Depends(get_abuse_guard),
) -> Dict[str, str]:
    """Public. Mails a fresh confirmation link to an account still waiting; the answer never says which."""
    await guard.check(request, "resend_verification", str(body.email))
    await account_mail.resend_verification(str(body.email))
    return dict(CHECK_YOUR_EMAIL)


@router.post("/verify-email")
async def verify_email(
    body: TokenRequest,
    account_mail: AccountEmailService = Depends(get_account_email_service),
    billing: BillingAccountService = Depends(get_billing_account_service_bypass),
    audit_service: AuditService = Depends(get_audit_service),
) -> Dict[str, str]:
    """Public. Confirms the address, activates the account and signs it in; carries checkout_url when sign-up chose a paid plan."""
    user, data = await account_mail.verify_email(body.token)
    await _audit_account(audit_service, user, AuditAction.UPDATE, {"email_verified": True})
    response = _session_tokens(user)
    if user.organization_id:
        checkout_url = await _checkout_for_plan(
            billing, user.organization_id, data.get("plan_slug"), bool(data.get("annual")), user.email.email
        )
        if checkout_url:
            response["checkout_url"] = checkout_url
    return response


@router.post("/accept-invite")
async def accept_invite(
    body: TokenPasswordRequest,
    account_mail: AccountEmailService = Depends(get_account_email_service),
    audit_service: AuditService = Depends(get_audit_service),
) -> Dict[str, str]:
    """Public. Sets the invited user's password and signs them in."""
    user = await account_mail.accept_invite(body.token, body.password)
    await _audit_account(audit_service, user, AuditAction.UPDATE, {"invite_accepted": True})
    return _session_tokens(user)


async def _audit_account(
    audit_service: AuditService, user: User, action: AuditAction, metadata: Dict[str, Any]
) -> None:
    try:
        await audit_service.log_event(
            actor_id=user.id,
            actor_type=AuditActorType(user.role.value),
            action=action,
            resource_type=ResourceType.USER,
            resource_id=user.id,
            resource_name=user.email.email,
            organization_id=user.organization_id,
            severity=AuditSeverity.INFO,
            category=AuditCategory.SECURITY,
            metadata=metadata,
        )
    except Exception:
        pass


async def _refuse_member_of_locked_org(user: User, access_service: BillingAccessService) -> None:
    """Only admins reach a locked org, to choose a plan; members have nothing to do there."""
    if user.role is not Role.USER or user.organization_id is None:
        return
    decision = await access_service.decide(user.organization_id)
    if decision.state is AccessState.LOCKED:
        raise BillingAccessLockedError(
            "Your organization needs a plan. Ask an organization admin to choose one."
        )


@router.post("/token")
async def login_for_access_token(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    user_repository: UserRepository = Depends(get_user_repository_bypass),
    organization_repository: OrganizationRepository = Depends(
        get_organization_repository
    ),
    audit_service: AuditService = Depends(get_audit_service),
    access_service: BillingAccessService = Depends(get_billing_access_service_bypass),
    account_mail: AccountEmailService = Depends(get_account_email_service),
) -> Dict[str, Any]:
    """OAuth2 password grant. 401 invalid credentials, disabled user, inactive org; 403 for a member of an org locked for want of a plan, or an address not yet confirmed."""
    user = await user_repository.get_by_username(form_data.username)

    if not user:
        user = await user_repository.get_by_email(form_data.username)

    if not user or not verify_password(form_data.password, user.hashed_password):
        attempted_username = form_data.username[:255] if user else UNKNOWN_LOGIN_USERNAME
        try:
            await audit_service.log_event(
                actor_id=None,
                actor_type=AuditActorType.ANONYMOUS,
                action=AuditAction.LOGIN_FAILED,
                resource_type=ResourceType.USER,
                resource_name=attempted_username,
                severity=AuditSeverity.WARNING,
                category=AuditCategory.SECURITY,
                status=AuditStatus.FAILED,
                error_message="Invalid credentials",
                metadata={
                    "attempted_username": attempted_username,
                    "ip_address": request.client.host if request.client else None,
                    "user_agent": request.headers.get("user-agent"),
                },
            )
        except Exception:
            pass
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active and await account_mail.pending_verification(user.id):
        raise AuthorizationError(
            "Confirm your email address first. Check your inbox for the link, or ask for a new one.",
            code="EMAIL_NOT_VERIFIED",
        )

    if not user.is_active:
        try:
            await audit_service.log_event(
                actor_id=user.id,
                actor_type=AuditActorType(user.role.value),
                action=AuditAction.LOGIN_FAILED,
                resource_type=ResourceType.USER,
                resource_id=user.id,
                resource_name=user.email.email,
                organization_id=user.organization_id,
                severity=AuditSeverity.WARNING,
                category=AuditCategory.SECURITY,
                status=AuditStatus.FAILED,
                error_message="User account disabled",
                metadata={
                    "ip_address": request.client.host if request.client else None,
                    "user_agent": request.headers.get("user-agent"),
                },
            )
        except Exception:
            pass
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is disabled",
            headers={"WWW-Authenticate": "Bearer"},
        )

    org_id = user.organization_id

    org_slug = None
    if org_id:
        organization = await organization_repository.get_by_id(org_id)
        org_slug = organization.slug if organization else None

        if organization is None or not organization.is_active:
            try:
                await audit_service.log_event(
                    actor_id=user.id,
                    actor_type=AuditActorType(user.role.value),
                    action=AuditAction.LOGIN_FAILED,
                    resource_type=ResourceType.USER,
                    resource_id=user.id,
                    resource_name=user.email.email,
                    organization_id=org_id,
                    severity=AuditSeverity.WARNING,
                    category=AuditCategory.SECURITY,
                    status=AuditStatus.FAILED,
                    error_message="Organization is not active",
                    metadata={
                        "ip_address": request.client.host if request.client else None,
                        "user_agent": request.headers.get("user-agent"),
                    },
                )
            except Exception:
                pass
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect username or password",
                headers={"WWW-Authenticate": "Bearer"},
            )

    await _refuse_member_of_locked_org(user, access_service)

    user.record_login()
    await user_repository.update(user)

    try:
        await audit_service.log_event(
            actor_id=user.id,
            actor_type=AuditActorType(user.role.value),
            action=AuditAction.LOGIN,
            resource_type=ResourceType.USER,
            resource_id=user.id,
            resource_name=user.email.email,
            organization_id=org_id,
            severity=AuditSeverity.INFO,
            category=AuditCategory.SECURITY,
            metadata={
                "username": user.username,
                "org_slug": org_slug,
                "ip_address": request.client.host if request.client else None,
                "user_agent": request.headers.get("user-agent"),
            },
        )
    except Exception:
        pass

    # Minimal token: a signed session pointer. role/display claims are resolved
    # from the DB in get_current_user, never trusted from the token.
    token_data: Dict[str, Any] = {"sub": str(user.id)}

    access_token: str = create_access_token(token_data)
    refresh_token: str = create_refresh_token(str(user.id))
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        # True when the hash carries the one-time marker set by an admin reset.
        "must_change_password": is_one_time_hash(user.hashed_password),
    }


@router.post("/refresh")
async def refresh_access_token(
    http_request: Request,
    request: RefreshRequest,
    user_repository: UserRepository = Depends(get_user_repository_bypass),
    organization_repository: OrganizationRepository = Depends(
        get_organization_repository
    ),
    audit_service: AuditService = Depends(get_audit_service),
    access_service: BillingAccessService = Depends(get_billing_access_service_bypass),
) -> Dict[str, str]:
    """Rotates refresh token. 401 on invalid token, missing user, or disabled user; 403 for a member of a locked org."""
    payload = verify_refresh_token(request.refresh_token)
    user_id = payload.get("sub")

    user = await user_repository.get_by_id(uuid.UUID(user_id))
    if not user:
        try:
            await audit_service.log_event(
                actor_id=None,
                actor_type=AuditActorType.ANONYMOUS,
                action=AuditAction.TOKEN_REFRESH,
                resource_type=ResourceType.USER,
                severity=AuditSeverity.WARNING,
                category=AuditCategory.SECURITY,
                status=AuditStatus.FAILED,
                error_message="User not found",
                metadata={
                    "attempted_user_id": user_id,
                    "ip_address": (
                        http_request.client.host if http_request.client else None
                    ),
                },
            )
        except Exception:
            pass
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        try:
            await audit_service.log_event(
                actor_id=user.id,
                actor_type=AuditActorType(user.role.value),
                action=AuditAction.TOKEN_REFRESH,
                resource_type=ResourceType.USER,
                resource_id=user.id,
                resource_name=user.email.email,
                organization_id=user.organization_id,
                severity=AuditSeverity.WARNING,
                category=AuditCategory.SECURITY,
                status=AuditStatus.FAILED,
                error_message="User account disabled",
                metadata={
                    "ip_address": (
                        http_request.client.host if http_request.client else None
                    ),
                },
            )
        except Exception:
            pass
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is disabled",
            headers={"WWW-Authenticate": "Bearer"},
        )

    await _refuse_member_of_locked_org(user, access_service)

    org_id = user.organization_id
    org_slug = None
    if org_id:
        organization = await organization_repository.get_by_id(org_id)
        org_slug = organization.slug if organization else None

    # Minimal token: a signed session pointer. role/display claims are resolved
    # from the DB in get_current_user, never trusted from the token.
    token_data: Dict[str, Any] = {"sub": str(user.id)}

    access_token: str = create_access_token(token_data)
    new_refresh_token: str = create_refresh_token(str(user.id))

    try:
        await audit_service.log_event(
            actor_id=user.id,
            actor_type=AuditActorType(user.role.value),
            action=AuditAction.TOKEN_REFRESH,
            resource_type=ResourceType.USER,
            resource_id=user.id,
            organization_id=org_id,
            severity=AuditSeverity.INFO,
            category=AuditCategory.SECURITY,
            metadata={
                "org_slug": org_slug,
                "ip_address": http_request.client.host if http_request.client else None,
            },
        )
    except Exception:
        pass

    return {
        "access_token": access_token,
        "refresh_token": new_refresh_token,
        "token_type": "bearer",
    }


@router.post("/logout")
async def logout(
    request: Request,
    user: Dict[str, Any] = Depends(get_current_user),
    audit_service: AuditService = Depends(get_audit_service),
    user_repository: UserRepository = Depends(get_user_repository_bypass),
) -> Dict[str, str]:
    """Sets logged_out_at; JWTs with iat<logged_out_at are then rejected. Refresh tokens reject immediately; access tokens bounded by TTL."""
    user_id = user.get("id", user.get("sub", ""))
    org_id = user.get("org_id")

    try:
        user_uuid = uuid.UUID(str(user_id))
        domain_user = await user_repository.get_by_id(user_uuid)
        if domain_user is not None:
            domain_user.log_out()
            await user_repository.update(domain_user)
    except Exception as e:
        # Don't block audit/response on a stamp failure - but log: this is
        # security-relevant state we expected to update.
        logger.error(f"logout: failed to set logged_out_at for user {user_id}: {e}")

    try:
        await audit_service.log_event(
            actor_id=uuid.UUID(str(user_id)),
            actor_type=AuditActorType(user.get("role", "user")),
            action=AuditAction.LOGOUT,
            resource_type=ResourceType.USER,
            resource_id=uuid.UUID(str(user_id)),
            organization_id=uuid.UUID(org_id) if org_id else None,
            severity=AuditSeverity.INFO,
            category=AuditCategory.SECURITY,
            metadata={
                "username": user.get("username"),
                "org_slug": user.get("org_slug"),
                "ip_address": request.client.host if request.client else None,
            },
        )
    except Exception:
        pass

    return {"message": "Successfully logged out"}
