# api/app/application/services/contact_mail_service.py

"""Contact form messages forwarded to the super admins, when the operator switches it on."""

from typing import Optional

from app.application.services.email_service import EmailService
from app.application.services.email_templates import render_email
from app.application.services.super_admins import active_super_admins
from app.domain.organization.repository import OrganizationRepository, UserRepository


class ContactMailService:
    def __init__(self, email_service: EmailService, organizations: OrganizationRepository, users: UserRepository):
        self.email_service = email_service
        self.organizations = organizations
        self.users = users

    async def forward(
        self, name: str, email: str, company: Optional[str], subject: str, message: str
    ) -> int:
        """Mail the message to every active super admin, replying to the sender; returns how many were queued."""
        settings = await self.email_service.get_settings()
        if not settings.configured or not settings.contact_to_super_admins:
            return 0
        admins = await active_super_admins(self.organizations, self.users)
        sender = f"{name} <{email}>" + (f", {company}" if company else "")
        rendered = render_email(
            f"Contact form: {subject}",
            [f"From {sender}", message, "Reply to this email to answer them."],
        )
        for admin in admins:
            await self.email_service.queue(
                str(admin.email.email), rendered.subject[:255], rendered.text, rendered.html,
                kind="contact", user_id=admin.id, reply_to=email,
            )
        return len(admins)
