# api/app/application/services/abandoned_mail_service.py

"""What happens when an email is given up on: its link stops working and the right people hear about it in the bell."""

import uuid
from datetime import UTC, datetime
from typing import Dict, List

from app.application.services.bell_notifier import BellNotifier
from app.application.services.super_admins import active_super_admins
from app.domain.email.account_tokens import AccountTokenRepository, TokenPurpose
from app.domain.email.models import OutboundEmail
from app.domain.organization.repository import OrganizationRepository, UserRepository

# The link an email carries, cancelled when the email is abandoned
KIND_PURPOSES: Dict[str, TokenPurpose] = {
    "password_reset": TokenPurpose.PASSWORD_RESET,
    "existing_account": TokenPurpose.PASSWORD_RESET,
    "email_verification": TokenPurpose.EMAIL_VERIFICATION,
    "invite": TokenPurpose.INVITE,
}

KIND_LABELS: Dict[str, str] = {
    "password_reset": "Password reset",
    "existing_account": "Existing account notice",
    "email_verification": "Email confirmation",
    "invite": "Invite",
    "welcome": "Welcome email",
    "digest": "Weekly summary",
    "contact": "Contact form message",
}


def label_for(kind: str) -> str:
    return KIND_LABELS.get(kind, "Notification" if kind.startswith("notify_") else "Email")


class AbandonedMailService:
    def __init__(
        self,
        tokens: AccountTokenRepository,
        users: UserRepository,
        organizations: OrganizationRepository,
        bell: BellNotifier,
    ):
        self.tokens = tokens
        self.users = users
        self.organizations = organizations
        self.bell = bell

    async def handle(self, abandoned: List[OutboundEmail]) -> None:
        if not abandoned:
            return
        now = datetime.now(UTC)
        for email in abandoned:
            purpose = KIND_PURPOSES.get(email.kind)
            if purpose is not None and email.user_id is not None:
                await self.tokens.revoke_open(email.user_id, purpose, now)
            if email.kind == "invite" and email.user_id is not None:
                await self._tell_inviter(email)
        await self._tell_super_admins(abandoned)

    async def _tell_inviter(self, email: OutboundEmail) -> None:
        assert email.user_id is not None
        latest = await self.tokens.latest(email.user_id, TokenPurpose.INVITE)
        raw = (latest.data if latest else {}).get("invited_by_id")
        if not raw:
            return
        inviter = await self.users.get_by_id(uuid.UUID(raw))
        if inviter is None or not inviter.is_active:
            return
        await self.bell.notify(
            inviter.id, inviter.organization_id, "Invite not delivered",
            f"The invite to {email.to_address} could not be sent. Open Users and choose Resend invite.",
            tags=["email"], metadata={"resource_type": "user", "resource_id": str(email.user_id)},
        )

    async def _tell_super_admins(self, abandoned: List[OutboundEmail]) -> None:
        """One bell per super admin per run, however many emails were given up on."""
        if len(abandoned) == 1:
            email = abandoned[0]
            title = "Email not delivered"
            message = (
                f"{label_for(email.kind)} to {email.to_address} failed after {email.attempts} tries: "
                f"{(email.last_error or 'no error given').rstrip('.')}. See Settings, Email, Recent email."
            )
        else:
            title = f"{len(abandoned)} emails not delivered"
            message = (
                f"{len(abandoned)} emails failed after every try. The last error: "
                f"{(abandoned[-1].last_error or 'none given').rstrip('.')}. See Settings, Email, Recent email."
            )
        for admin in await active_super_admins(self.organizations, self.users):
            await self.bell.notify(
                admin.id, admin.organization_id, title, message,
                tags=["email"], metadata={"resource_type": "email"},
            )
