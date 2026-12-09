# api/app/presentation/api/public.py

"""Public (unauthenticated) endpoints: branding, team, site content, contact info."""

import logging
import mimetypes
import re
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.application.services.public_content_service import PublicContentService
from app.config.settings import settings
from app.infrastructure.maintenance import state as maintenance_state
from app.infrastructure.security.asset_signing import verify_asset, verify_file
from app.application.interfaces import EntityNotFoundError
from app.domain.instance.models import RUNNING_STATUSES
from app.domain.org_file.models import ResourceStatus
from app.domain.instance.repository import InstanceRepository
from app.application.services.org_file import OrgFileService
from app.application.services.billing_account_service import BillingAccountService
from app.application.services.account_email_service import AccountEmailService
from app.presentation.api.abuse_guard import AbuseGuard, get_abuse_guard
from app.presentation.api.branding_assets import ASSET_FILENAME, branding_dir
from app.application.services.contact_message_service import ContactMessageService
from app.presentation.api.dependencies import (
    get_account_email_service,
    get_instance_repository_bypass,
    get_org_file_service_bypass,
    get_contact_message_service,
    get_billing_account_service_bypass,
    get_public_content_service,
)
from app.presentation.api.models.billing import PublicPlanResponse, PublicPlansResponse

logger = logging.getLogger(__name__)

router = APIRouter()

# Upload writes exactly {16 hex}.jpg; anything else cannot be an avatar and is
# rejected before any filesystem access, so path traversal is structurally impossible.
_AVATAR_FILENAME = re.compile(r"^[0-9a-f]{16}\.jpg$")


@router.get("/avatars/{org_id}/{filename}")
async def get_avatar(org_id: UUID, filename: str) -> FileResponse:
    """Serve a re-encoded avatar JPEG. Unauthenticated, hardcoded to the avatars dir only."""
    if not _AVATAR_FILENAME.match(filename):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    if not settings.WORKSPACE_ROOT:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Storage not configured",
        )

    avatar_path = (
        Path(settings.WORKSPACE_ROOT)
        / "orgs"
        / str(org_id)
        / "uploads"
        / "avatars"
        / filename
    )
    if not avatar_path.is_file():  # codeql[py/path-injection]
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    return FileResponse(
        path=str(avatar_path),  # codeql[py/path-injection]
        media_type="image/jpeg",
        headers={
            "Content-Disposition": "inline",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "public, max-age=300",
        },
    )


# An uploaded SVG is shown as an image only: no scripts, no outside loads, no framing.
_SVG_POLICY = "default-src 'none'; img-src data:; style-src 'unsafe-inline'; sandbox"


@router.get("/branding-assets/{org_id}/{filename}")
async def get_branding_asset(org_id: UUID, filename: str) -> FileResponse:
    """Serve an uploaded logo or favicon. Unauthenticated, branding dir only."""
    if not ASSET_FILENAME.match(filename):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    asset_path = branding_dir(org_id) / filename
    if not asset_path.is_file():  # codeql[py/path-injection]
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    is_svg = filename.endswith(".svg")
    headers = {
        "Content-Disposition": "inline",
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "public, max-age=31536000, immutable",
    }
    if is_svg:
        headers["Content-Security-Policy"] = _SVG_POLICY
    return FileResponse(
        path=str(asset_path),  # codeql[py/path-injection]
        media_type="image/svg+xml" if is_svg else "image/png",
        headers=headers,
    )


_SIGNED_LINK_REFUSED = "Invalid or expired signature"


async def _require_live_run(
    org_id: UUID, run: UUID, instances: InstanceRepository
) -> None:
    """Refuse a signed link whose run is not this organization's or has finished."""
    instance = await instances.get_by_id(run)
    if (
        instance is None
        or instance.organization_id != org_id
        or instance.status not in RUNNING_STATUSES
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=_SIGNED_LINK_REFUSED
        )


@router.get("/assets/{org_id}/{rel_path:path}")
async def get_signed_asset(
    org_id: UUID,
    rel_path: str,
    exp: int = Query(...),
    run: UUID = Query(...),
    sig: str = Query(...),
    instances: InstanceRepository = Depends(get_instance_repository_bypass),
) -> FileResponse:
    """Serve a workspace asset for external provider fetches. HMAC-signed, expiring, org-scoped, live for its run only."""
    if ".." in rel_path or rel_path.startswith("/"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    if not verify_asset(str(org_id), rel_path, exp, str(run), sig):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=_SIGNED_LINK_REFUSED
        )
    await _require_live_run(org_id, run, instances)

    if not settings.WORKSPACE_ROOT:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Storage not configured",
        )

    org_root = (Path(settings.WORKSPACE_ROOT) / "orgs" / str(org_id)).resolve()  # codeql[py/path-injection]
    asset_path = (org_root / rel_path).resolve()  # codeql[py/path-injection]
    # Defense in depth: the resolved path must stay inside the org's directory.
    if not asset_path.is_relative_to(org_root) or not asset_path.is_file():  # codeql[py/path-injection]
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    media_type = mimetypes.guess_type(asset_path.name)[0] or "application/octet-stream"
    return FileResponse(
        path=str(asset_path),  # codeql[py/path-injection]
        media_type=media_type,
        headers={
            "Content-Disposition": "inline",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/files/{org_id}/{file_id}")
async def get_signed_file(
    org_id: UUID,
    file_id: UUID,
    exp: int = Query(...),
    run: UUID = Query(...),
    sig: str = Query(...),
    instances: InstanceRepository = Depends(get_instance_repository_bypass),
    files: OrgFileService = Depends(get_org_file_service_bypass),
) -> FileResponse:
    """Serve one of the organization's files by id for external provider fetches. HMAC-signed, expiring, org-scoped, live for its run only."""
    if not verify_file(str(org_id), str(file_id), exp, str(run), sig):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=_SIGNED_LINK_REFUSED
        )
    await _require_live_run(org_id, run, instances)

    try:
        file_path, mime_type = await files.get_resource_file_path(
            file_id, organization_id=org_id
        )
    except EntityNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    if not file_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    return FileResponse(
        path=str(file_path),
        media_type=mime_type or "application/octet-stream",
        headers={
            "Content-Disposition": "inline",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/media/{file_id}")
async def get_public_media(
    file_id: UUID,
    files: OrgFileService = Depends(get_org_file_service_bypass),
) -> FileResponse:
    """Serve a file the super admin made public. Unauthenticated; anything else is 404."""
    resource = await files.get_resource(file_id)
    if resource is None or not resource.is_public or resource.status == ResourceStatus.DELETED:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    try:
        file_path, mime_type = await files.get_resource_file_path(
            file_id, organization_id=resource.organization_id
        )
    except EntityNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    if not file_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    headers = {
        "Content-Disposition": "inline",
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "public, max-age=300",
    }
    if mime_type == "image/svg+xml":
        headers["Content-Security-Policy"] = _SVG_POLICY
    return FileResponse(
        path=str(file_path),
        media_type=mime_type or "application/octet-stream",
        headers=headers,
    )


class MaintenanceStatusResponse(BaseModel):
    maintenance_mode: bool  # site is down
    warning_mode: bool = False  # countdown warning active
    warning_until: Optional[str] = None  # ISO timestamp when maintenance starts
    reason: Optional[str] = None


@router.get("/maintenance", response_model=MaintenanceStatusResponse)
async def get_maintenance_status() -> MaintenanceStatusResponse:
    """Public - frontend polls on page load to show maintenance UI."""
    result = await maintenance_state.get_maintenance_status()
    return MaintenanceStatusResponse(
        maintenance_mode=result.maintenance_mode,
        warning_mode=result.warning_mode,
        warning_until=result.warning_until,
        reason=result.reason,
    )


class BrandingResponse(BaseModel):
    company_name: str
    short_name: str
    logo_url: Optional[str] = None
    favicon_url: Optional[str] = None
    home_logo_height: Optional[int] = None
    primary_color: str
    secondary_color: str
    accent_color: str
    tagline: Optional[str] = None

    hero_gradient_start: Optional[str] = None
    hero_gradient_end: Optional[str] = None
    header_background: Optional[str] = None
    header_text: Optional[str] = None
    section_background: Optional[str] = None

    organization_id: UUID
    organization_slug: str


@router.get("/branding", response_model=BrandingResponse)
async def get_public_branding(
    service: PublicContentService = Depends(get_public_content_service),
) -> BrandingResponse:
    """System-org branding for all public pages."""
    try:
        data = await service.get_branding()
        if not data:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="System organization not configured",
            )
        return BrandingResponse(**data)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching public branding: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch branding configuration",
        )


class PublicTeamMemberResponse(BaseModel):
    """A public team member."""

    id: UUID
    first_name: str
    last_name: str
    role: str
    bio: Optional[str] = None
    avatar_url: Optional[str] = None


@router.get("/team", response_model=List[PublicTeamMemberResponse])
async def get_public_team(
    service: PublicContentService = Depends(get_public_content_service),
) -> List[PublicTeamMemberResponse]:
    """Active users with is_public=True. Drives About page team section."""
    try:
        members = await service.get_public_team()
        return [PublicTeamMemberResponse(**m) for m in members]

    except Exception as e:
        logger.error(f"Error fetching public team: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch team members",
        )


class ContactInfoResponse(BaseModel):
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None


@router.get("/contact", response_model=ContactInfoResponse)
async def get_public_contact(
    service: PublicContentService = Depends(get_public_content_service),
) -> ContactInfoResponse:
    """Contact details from the 'contact' page content."""
    try:
        data = await service.get_contact_info()
        return ContactInfoResponse(**data)

    except Exception as e:
        logger.error(f"Error fetching contact info: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch contact information",
        )


class ContactFormRequest(BaseModel):
    name: str = Field(..., max_length=255)
    email: str = Field(..., max_length=255)
    company: Optional[str] = Field(default=None, max_length=255)
    subject: str = Field(..., max_length=255)
    message: str = Field(..., max_length=20000)
    turnstile_token: Optional[str] = None


class ContactFormResponse(BaseModel):
    success: bool
    message: str


@router.post("/contact", response_model=ContactFormResponse)
async def submit_contact_form(
    form: ContactFormRequest,
    request: Request,
    guard: AbuseGuard = Depends(get_abuse_guard),
    contact_messages: ContactMessageService = Depends(get_contact_message_service),
) -> ContactFormResponse:
    """Kept for the super admins, and mailed to them when the Email page switches that on. 429 past its rate limit; 400 when Turnstile is on and fails."""
    await guard.check(request, "contact", form.email, form.turnstile_token)
    try:
        logger.info("Contact form submission received")
        await contact_messages.submit(form.name, form.email, form.company, form.subject, form.message)
        return ContactFormResponse(
            success=True,
            message="Thank you for your message. We'll get back to you soon.",
        )

    except Exception as e:
        logger.error(f"Error processing contact form: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to submit contact form",
        )


class SiteContentResponse(BaseModel):
    page_id: str
    content: Dict[str, Any]


@router.get("/site-content/{page_id}", response_model=SiteContentResponse)
async def get_site_content(
    page_id: str,
    service: PublicContentService = Depends(get_public_content_service),
) -> SiteContentResponse:
    """page_id ∈ home, about, terms, privacy, contact."""
    try:
        data = await service.get_site_content(page_id)
        return SiteContentResponse(**data)

    except Exception as e:
        logger.error(f"Error fetching site content for {page_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch site content",
        )


class PublicPageSummary(BaseModel):
    slug: str
    title: str
    show_in_nav: bool = False


class PublicPageHero(BaseModel):
    visible: bool = True
    headline: Optional[str] = None
    subtext: Optional[str] = None
    cta_text: Optional[str] = None
    cta_link: Optional[str] = None


class PublicPageResponse(BaseModel):
    slug: str
    title: str
    description: Optional[str] = None
    hero: PublicPageHero = Field(default_factory=lambda: PublicPageHero.model_validate({}))
    body: str = ""
    width: str = "standard"


class PageSettingsResponse(BaseModel):
    pages: List[PublicPageSummary] = []
    button_color: Optional[str] = None
    button_text_color: Optional[str] = None
    home_slug: Optional[str] = None


@router.get("/page-settings", response_model=PageSettingsResponse)
async def get_page_settings(
    service: PublicContentService = Depends(get_public_content_service),
) -> PageSettingsResponse:
    """Published pages for the navbar, page button colors and the custom home page's address."""
    return PageSettingsResponse(**await service.get_page_settings())


@router.get("/pages/{slug}", response_model=PublicPageResponse)
async def get_public_page(
    slug: str,
    service: PublicContentService = Depends(get_public_content_service),
) -> PublicPageResponse:
    """A published custom page by its address."""
    page = await service.get_page(slug)
    if page is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page not found")
    return PublicPageResponse.model_validate(page)


class PageVisibilityResponse(BaseModel):
    """Which public pages are enabled."""

    about: bool = True
    compliance: bool = True
    contact: bool = True
    docs: bool = True
    privacy: bool = True
    support: bool = True
    terms: bool = True


@router.get("/page-visibility", response_model=PageVisibilityResponse)
async def get_page_visibility(
    service: PublicContentService = Depends(get_public_content_service),
) -> PageVisibilityResponse:
    """Frontend uses this to 404 disabled pages."""
    try:
        data = await service.get_page_visibility()
        return PageVisibilityResponse(**data)

    except Exception as e:
        logger.error(f"Error fetching page visibility: {e}")
        return PageVisibilityResponse()


class ComplianceSettingsResponse(BaseModel):
    """ROSCA/compliance settings."""

    rosca_enabled: bool = False
    trial_disclosure: str = (
        "After your {trial_days}-day free trial ends on {trial_end_date}, "
        "you will be automatically charged {price} every {interval} until you cancel."
    )
    recurring_disclosure: str = (
        "You will be charged {price} today and automatically every {interval} until you cancel."
    )
    one_time_disclosure: str = (
        "This is a one-time payment of {price}. No recurring charges."
    )
    cancellation_instructions: str = (
        "You can cancel anytime from your account Settings → Billing page. "
        "Your access continues until the end of your billing period."
    )
    consent_checkbox_text: str = (
        "I understand this is a recurring subscription and I will be charged "
        "{price} every {interval} until I cancel."
    )
    registration_disclosure: str = (
        "By creating an account with the {plan_name} plan, you agree to be charged "
        "{price}/{interval} after any applicable trial period. "
        "You can cancel anytime from your account settings."
    )


@router.get("/compliance-settings", response_model=ComplianceSettingsResponse)
async def get_compliance_settings(
    service: PublicContentService = Depends(get_public_content_service),
) -> ComplianceSettingsResponse:
    """Subscription disclosure text templates for registration/checkout."""
    try:
        compliance = await service.get_compliance_settings()
        if not compliance:
            return ComplianceSettingsResponse()

        return ComplianceSettingsResponse(
            rosca_enabled=compliance.get("rosca_enabled", False),
            trial_disclosure=compliance.get(
                "trial_disclosure",
                ComplianceSettingsResponse.model_fields["trial_disclosure"].default,
            ),
            recurring_disclosure=compliance.get(
                "recurring_disclosure",
                ComplianceSettingsResponse.model_fields["recurring_disclosure"].default,
            ),
            one_time_disclosure=compliance.get(
                "one_time_disclosure",
                ComplianceSettingsResponse.model_fields["one_time_disclosure"].default,
            ),
            cancellation_instructions=compliance.get(
                "cancellation_instructions",
                ComplianceSettingsResponse.model_fields[
                    "cancellation_instructions"
                ].default,
            ),
            consent_checkbox_text=compliance.get(
                "consent_checkbox_text",
                ComplianceSettingsResponse.model_fields[
                    "consent_checkbox_text"
                ].default,
            ),
            registration_disclosure=compliance.get(
                "registration_disclosure",
                ComplianceSettingsResponse.model_fields[
                    "registration_disclosure"
                ].default,
            ),
        )

    except Exception as e:
        logger.error(f"Error fetching compliance settings: {e}")
        return ComplianceSettingsResponse()


class DisclosureItemResponse(BaseModel):
    """A single public compliance disclosure block."""

    key: str
    title: str
    content: str


class DisclosuresResponse(BaseModel):
    disclosures: List[DisclosureItemResponse]


@router.get("/disclosures", response_model=DisclosuresResponse)
async def get_disclosures(
    service: PublicContentService = Depends(get_public_content_service),
) -> DisclosuresResponse:
    """Admin-toggled disclosures for the public /compliance page."""
    try:
        disclosures = await service.get_disclosures()
        return DisclosuresResponse(
            disclosures=[DisclosureItemResponse(**d) for d in disclosures]
        )

    except Exception as e:
        logger.error(f"Error fetching disclosures: {e}")
        return DisclosuresResponse(disclosures=[])


async def get_allow_registration(service: PublicContentService) -> bool:
    """Reads site settings. Defaults False; super-admin must enable."""
    return await service.get_allow_registration()


class RegistrationSettingsResponse(BaseModel):
    allow_registration: bool = False
    email_enabled: bool = False
    turnstile_site_key: Optional[str] = None


@router.get("/registration-settings", response_model=RegistrationSettingsResponse)
async def get_registration_settings(
    service: PublicContentService = Depends(get_public_content_service),
    account_mail: AccountEmailService = Depends(get_account_email_service),
) -> RegistrationSettingsResponse:
    """Reads same DB row admin writes via PUT /site-content/settings/registration; email_enabled shows the password reset link."""
    allow = await get_allow_registration(service)
    email_settings = await account_mail.email_service.get_settings()
    return RegistrationSettingsResponse(
        allow_registration=allow,
        email_enabled=email_settings.configured,
        turnstile_site_key=email_settings.turnstile_site_key if email_settings.turnstile_enabled else None,
    )


@router.get("/plans", response_model=PublicPlansResponse)
async def get_public_plans(
    service: BillingAccountService = Depends(get_billing_account_service_bypass),
) -> PublicPlansResponse:
    """Active plans, each with its own trial days, for the pricing and register pages."""
    settings = await service.settings_repository.get()
    enabled = bool(settings and settings.enabled)
    plans = await service.list_plans() if enabled else []
    return PublicPlansResponse(
        billing_enabled=enabled,
        banner_title=settings.pricing_banner_title if enabled and settings else None,
        banner_text=settings.pricing_banner_text if enabled and settings else None,
        usage_name=settings.usage_name if settings else None,
        usage_name_plural=settings.usage_name_plural if settings else None,
        plans=[PublicPlanResponse.from_domain(p) for p in plans],
    )
