# api/app/presentation/api/email.py

"""Super-admin email: SMTP settings, a test send, and the recent outbox."""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, EmailStr, Field

from app.application.services.audit_service import AuditService
from app.application.services.email_service import EmailService
from app.application.services.notification_email_service import NotificationEmailService
from app.domain.email.preferences import EmailKind, EmailMode, EmailPreferences
from app.domain.audit.models import AuditAction, ResourceType
from app.domain.email.models import EmailSettings, EmailStatus, OutboundEmail, SmtpSecurity
from app.presentation.api.billing_audit import audit_billing
from app.presentation.api.dependencies import (
    get_audit_service,
    get_current_user,
    get_email_service,
    get_notification_email_service,
    require_super_admin,
)

router = APIRouter()


class EmailSettingsResponse(BaseModel):
    enabled: bool
    configured: bool
    smtp_host: Optional[str]
    smtp_port: int
    smtp_security: SmtpSecurity
    smtp_username: Optional[str]
    password_set: bool
    from_name: Optional[str]
    from_address: Optional[str]
    reply_to: Optional[str]
    digest_weekday: int
    digest_hour: int
    turnstile_site_key: Optional[str]
    turnstile_secret_set: bool
    contact_to_super_admins: bool

    @classmethod
    def from_domain(cls, s: EmailSettings) -> "EmailSettingsResponse":
        return cls(
            enabled=s.enabled,
            configured=s.configured,
            smtp_host=s.smtp_host,
            smtp_port=s.smtp_port,
            smtp_security=s.smtp_security,
            smtp_username=s.smtp_username,
            password_set=s.password_set,
            from_name=s.from_name,
            from_address=s.from_address,
            reply_to=s.reply_to,
            digest_weekday=s.digest_weekday,
            digest_hour=s.digest_hour,
            turnstile_site_key=s.turnstile_site_key,
            turnstile_secret_set=bool(s.turnstile_secret_encrypted),
            contact_to_super_admins=s.contact_to_super_admins,
        )


class EmailSettingsUpdate(BaseModel):
    enabled: Optional[bool] = None
    smtp_host: Optional[str] = Field(None, max_length=255)
    smtp_port: Optional[int] = Field(None, ge=1, le=65535)
    smtp_security: Optional[SmtpSecurity] = None
    smtp_username: Optional[str] = Field(None, max_length=255)
    smtp_password: Optional[str] = Field(None, max_length=1024)
    from_name: Optional[str] = Field(None, max_length=120)
    from_address: Optional[EmailStr] = None
    reply_to: Optional[str] = Field(None, max_length=255)
    digest_weekday: Optional[int] = Field(None, ge=0, le=6)
    digest_hour: Optional[int] = Field(None, ge=0, le=23)
    turnstile_site_key: Optional[str] = Field(None, max_length=255)
    turnstile_secret: Optional[str] = Field(None, max_length=255)
    contact_to_super_admins: Optional[bool] = None


class TestEmailRequest(BaseModel):
    to: EmailStr


class OutboundEmailResponse(BaseModel):
    id: uuid.UUID
    to_address: str
    subject: str
    kind: str
    status: EmailStatus
    attempts: int
    last_error: Optional[str]
    created_at: Optional[datetime]
    sent_at: Optional[datetime]

    @classmethod
    def from_domain(cls, e: OutboundEmail) -> "OutboundEmailResponse":
        return cls(
            id=e.id,
            to_address=e.to_address,
            subject=e.subject,
            kind=e.kind,
            status=e.status,
            attempts=e.attempts,
            last_error=e.last_error,
            created_at=e.created_at,
            sent_at=e.sent_at,
        )


def _actor(user: Dict[str, Any]) -> uuid.UUID:
    return uuid.UUID(str(user["id"]))


@router.get("/settings", response_model=EmailSettingsResponse)
async def get_email_settings(
    user: Dict[str, Any] = Depends(require_super_admin),
    service: EmailService = Depends(get_email_service),
) -> EmailSettingsResponse:
    return EmailSettingsResponse.from_domain(await service.get_settings())


@router.patch("/settings", response_model=EmailSettingsResponse)
async def update_email_settings(
    body: EmailSettingsUpdate,
    user: Dict[str, Any] = Depends(require_super_admin),
    service: EmailService = Depends(get_email_service),
    audit: AuditService = Depends(get_audit_service),
) -> EmailSettingsResponse:
    """A missing password keeps the saved one; an empty one clears it."""
    fields = body.model_dump(exclude_unset=True, exclude={"smtp_password", "turnstile_secret"})
    saved = await service.update_settings(
        _actor(user), smtp_password=body.smtp_password, turnstile_secret=body.turnstile_secret, **fields
    )
    changes = dict(fields)
    if body.smtp_password is not None:
        changes["smtp_password"] = {"changed": True}
    if body.turnstile_secret is not None:
        changes["turnstile_secret"] = {"changed": True}
    await audit_billing(
        audit, user, AuditAction.UPDATE, ResourceType.EMAIL_SETTINGS,
        resource_name="Email settings", changes=changes,
    )
    return EmailSettingsResponse.from_domain(saved)


@router.post("/test", response_model=OutboundEmailResponse)
async def send_test_email(
    body: TestEmailRequest,
    user: Dict[str, Any] = Depends(require_super_admin),
    service: EmailService = Depends(get_email_service),
) -> OutboundEmailResponse:
    return OutboundEmailResponse.from_domain(await service.send_test(str(body.to), _actor(user)))


@router.get("/outbox", response_model=List[OutboundEmailResponse])
async def list_outbox(
    limit: int = Query(50, ge=1, le=200),
    failing: bool = Query(False),
    user: Dict[str, Any] = Depends(require_super_admin),
    service: EmailService = Depends(get_email_service),
) -> List[OutboundEmailResponse]:
    """The newest messages; failing=true keeps only those retrying or given up on."""
    return [OutboundEmailResponse.from_domain(e) for e in await service.list_recent(limit, failing)]


class KindPreference(BaseModel):
    kind: EmailKind
    mode: EmailMode


class EmailPreferencesResponse(BaseModel):
    email_enabled: bool
    unsubscribed: bool
    kinds: List[KindPreference]

    @classmethod
    def build(cls, prefs: EmailPreferences, email_enabled: bool) -> "EmailPreferencesResponse":
        return cls(
            email_enabled=email_enabled,
            unsubscribed=prefs.unsubscribed,
            kinds=[KindPreference(kind=k, mode=m) for k, m in prefs.effective_modes().items()],
        )


class EmailPreferencesUpdate(BaseModel):
    unsubscribed: Optional[bool] = None
    kinds: List[KindPreference] = Field(default_factory=list)


@router.get("/preferences", response_model=EmailPreferencesResponse)
async def get_email_preferences(
    user: Dict[str, Any] = Depends(get_current_user),
    notices: NotificationEmailService = Depends(get_notification_email_service),
) -> EmailPreferencesResponse:
    """The signed-in user's notification email choices, with the defaults filled in."""
    prefs = await notices.get_preferences(_actor(user))
    return EmailPreferencesResponse.build(prefs, await notices.email_service.is_configured())


@router.put("/preferences", response_model=EmailPreferencesResponse)
async def update_email_preferences(
    body: EmailPreferencesUpdate,
    user: Dict[str, Any] = Depends(get_current_user),
    notices: NotificationEmailService = Depends(get_notification_email_service),
) -> EmailPreferencesResponse:
    prefs = await notices.update_preferences(
        _actor(user), {p.kind: p.mode for p in body.kinds}, body.unsubscribed
    )
    return EmailPreferencesResponse.build(prefs, await notices.email_service.is_configured())


@router.post("/unsubscribe")
async def unsubscribe(
    token: str = Query(..., max_length=200),
    notices: NotificationEmailService = Depends(get_notification_email_service),
) -> Dict[str, str]:
    """Public. One-click unsubscribe from a notification email (RFC 8058) or the unsubscribe page."""
    if not await notices.unsubscribe(token):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This unsubscribe link is not valid.")
    return {"message": "You will get no more notification email. Account email, such as password resets, still arrives."}
