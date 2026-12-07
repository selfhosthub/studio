# api/app/application/services/account_email_service.py

"""Account mail: password reset, email verification, invites and welcome. Every entry point is silent when mail is off."""

import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Dict, Optional, Tuple

from app.application.interfaces.password_service import PasswordServiceInterface
from app.application.services.email_service import EmailService
from app.application.services.email_templates import render_email
from app.domain.common.exceptions import BusinessRuleViolation
from app.domain.email.account_tokens import (
    AccountToken,
    AccountTokenRepository,
    TokenPurpose,
    hash_token,
)
from app.domain.common.value_objects import Email, OrganizationStatus
from app.domain.organization.models import User
from app.domain.organization.repository import OrganizationRepository, UserRepository

logger = logging.getLogger(__name__)

# A second link for the same purpose is not mailed sooner than this
RESEND_COOLDOWN = timedelta(seconds=60)

MIN_PASSWORD_LENGTH = 8

# An unconfirmed sign-up's address is freed once its confirmation link has expired
CONFIRM_WINDOW = timedelta(hours=48)

LINK_PATHS = {
    TokenPurpose.PASSWORD_RESET: "/reset-password",
    TokenPurpose.EMAIL_VERIFICATION: "/verify-email",
    TokenPurpose.INVITE: "/accept-invite",
}

INVALID_LINK = "This link is invalid or has expired. Ask for a new one."


class AccountEmailService:
    def __init__(
        self,
        email_service: EmailService,
        token_repository: AccountTokenRepository,
        user_repository: UserRepository,
        password_service: PasswordServiceInterface,
        frontend_url: str,
        organization_repository: Optional[OrganizationRepository] = None,
    ):
        self.email_service = email_service
        self.token_repository = token_repository
        self.user_repository = user_repository
        self.password_service = password_service
        self.frontend_url = frontend_url.rstrip("/")
        self.organization_repository = organization_repository

    async def mail_enabled(self) -> bool:
        return await self.email_service.is_configured()

    async def _site_name(self) -> str:
        return (await self.email_service.get_settings()).from_name or "Studio"

    async def _org_name(self, user: User) -> Optional[str]:
        if self.organization_repository is None:
            return None
        organization = await self.organization_repository.get_by_id(user.organization_id)
        return organization.name if organization else None

    def _link(self, purpose: TokenPurpose, raw: str) -> str:
        return f"{self.frontend_url}{LINK_PATHS[purpose]}?token={raw}"

    async def _cooling_down(self, user_id: uuid.UUID, purpose: TokenPurpose) -> bool:
        last = await self.token_repository.latest(user_id, purpose)
        return bool(last and last.created_at and datetime.now(UTC) - last.created_at < RESEND_COOLDOWN)

    async def _issue(
        self, user: User, purpose: TokenPurpose, data: Optional[Dict[str, Any]] = None
    ) -> str:
        """Revoke the user's older links of this purpose and store a new one; returns its URL."""
        await self.token_repository.revoke_open(user.id, purpose, datetime.now(UTC))
        token, raw = AccountToken.issue(user.id, purpose, data)
        await self.token_repository.create(token)
        return self._link(purpose, raw)

    async def _send(self, user: User, kind: str, subject: str, paragraphs: list[str], action=None) -> None:
        site = await self._site_name()
        rendered = render_email(subject, paragraphs, action=action, footer=f"Sent by {site}.")
        await self.email_service.queue(
            str(user.email.email), rendered.subject, rendered.text, rendered.html, kind=kind, user_id=user.id
        )

    async def _redeem(self, raw: str, purpose: TokenPurpose) -> Tuple[AccountToken, User]:
        """A usable token of this purpose and its user, marked used; anything else is one generic error."""
        token = await self.token_repository.get_by_hash(hash_token(raw or ""))
        now = datetime.now(UTC)
        if token is None or token.purpose is not purpose or not token.usable(now):
            raise BusinessRuleViolation(INVALID_LINK, code="INVALID_LINK")
        user = await self.user_repository.get_by_id(token.user_id)
        if user is None:
            raise BusinessRuleViolation(INVALID_LINK, code="INVALID_LINK")
        await self.token_repository.mark_used(token.id, now)
        return token, user

    @staticmethod
    def _check_password(password: str) -> None:
        if len(password or "") < MIN_PASSWORD_LENGTH:
            raise BusinessRuleViolation(
                f"Use at least {MIN_PASSWORD_LENGTH} characters.", code="WEAK_PASSWORD"
            )

    # -- password reset --

    async def request_password_reset(self, email: str) -> None:
        """Mail a reset link when the address has an account; says nothing either way."""
        if not await self.mail_enabled():
            return
        user = await self.user_repository.get_by_email(email)
        if user is None or await self._cooling_down(user.id, TokenPurpose.PASSWORD_RESET):
            return
        link = await self._issue(user, TokenPurpose.PASSWORD_RESET)
        await self._send(
            user,
            "password_reset",
            "Reset your password",
            [
                "Someone asked to reset the password for your account. If it was you, choose a new password with the button below. The link works for one hour.",
                "If you did not ask, ignore this email. Your password stays the same.",
            ],
            action=("Choose a new password", link),
        )

    async def reset_password(self, raw: str, new_password: str) -> User:
        """Set a new password from a reset link; signs out every session, and confirms the address."""
        self._check_password(new_password)
        _, user = await self._redeem(raw, TokenPurpose.PASSWORD_RESET)
        user.change_password(self.password_service.hash_password(new_password))
        if not user.is_active and await self.pending_verification(user.id):
            user.activate()
            await self.token_repository.revoke_open(user.id, TokenPurpose.EMAIL_VERIFICATION, datetime.now(UTC))
        return await self.user_repository.update(user)

    # -- email verification --

    async def pending_verification(self, user_id: uuid.UUID) -> bool:
        """True for a sign-up that was sent a confirmation link and never used one."""
        latest = await self.token_repository.latest(user_id, TokenPurpose.EMAIL_VERIFICATION)
        if latest is None:
            return False
        return not await self.token_repository.any_redeemed(user_id, TokenPurpose.EMAIL_VERIFICATION)

    async def start_verification(self, user: User, data: Optional[Dict[str, Any]] = None) -> None:
        link = await self._issue(user, TokenPurpose.EMAIL_VERIFICATION, data)
        site = await self._site_name()
        await self._send(
            user,
            "email_verification",
            "Confirm your email address",
            [
                f"Welcome to {site}. Confirm your email address to finish creating your account. The link works for 48 hours.",
                "If you did not sign up, ignore this email and no account is created.",
            ],
            action=("Confirm my email", link),
        )

    async def verify_email(self, raw: str) -> Tuple[User, Dict[str, Any]]:
        """Confirm the address and activate the account; returns it with what the sign-up asked for."""
        token, user = await self._redeem(raw, TokenPurpose.EMAIL_VERIFICATION)
        if not user.is_active:
            user.activate()
            user = await self.user_repository.update(user)
        return user, token.data

    async def resend_verification(self, email: str) -> None:
        """Mail a fresh link to an account still waiting for one; says nothing either way."""
        if not await self.mail_enabled():
            return
        user = await self.user_repository.get_by_email(email)
        if user is None or user.is_active or not await self.pending_verification(user.id):
            return
        if await self._cooling_down(user.id, TokenPurpose.EMAIL_VERIFICATION):
            return
        latest = await self.token_repository.latest(user.id, TokenPurpose.EMAIL_VERIFICATION)
        await self.start_verification(user, latest.data if latest else None)

    async def notify_existing_registration(self, user: User) -> None:
        """Someone signed up with an address that has an account: tell its owner, not the visitor."""
        if await self._cooling_down(user.id, TokenPurpose.PASSWORD_RESET):
            return
        link = await self._issue(user, TokenPurpose.PASSWORD_RESET)
        await self._send(
            user,
            "existing_account",
            "You already have an account",
            [
                "Someone tried to sign up with this email address, but it already has an account. If it was you, sign in, or choose a new password with the button below. The link works for one hour.",
                "If it was not you, ignore this email. Nothing has changed.",
            ],
            action=("Choose a new password", link),
        )

    # -- invites and welcome --

    async def invite(self, user: User, invited_by: Optional[str], invited_by_id: Optional[uuid.UUID] = None) -> None:
        link = await self._issue(
            user, TokenPurpose.INVITE, {"invited_by_id": str(invited_by_id)} if invited_by_id else None
        )
        site = await self._site_name()
        org = await self._org_name(user)
        who = f"{invited_by} invited you" if invited_by else "You are invited"
        where = f"{org} on {site}" if org else site
        await self._send(
            user,
            "invite",
            f"You are invited to {site}",
            [
                f"{who} to join {where}. Choose a password to finish setting up your account. The link works for 7 days.",
                f"Your username is {user.username}.",
            ],
            action=("Set my password", link),
        )

    async def accept_invite(self, raw: str, new_password: str) -> User:
        self._check_password(new_password)
        _, user = await self._redeem(raw, TokenPurpose.INVITE)
        user.change_password(self.password_service.hash_password(new_password))
        return await self.user_repository.update(user)

    async def release_unconfirmed(self, now: Optional[datetime] = None) -> int:
        """Free the address of every sign-up not confirmed within its link's life; returns how many."""
        now = now or datetime.now(UTC)
        released = 0
        stale = await self.token_repository.unredeemed_users(TokenPurpose.EMAIL_VERIFICATION, now - CONFIRM_WINDOW)
        for user_id in stale:
            user = await self.user_repository.get_by_id(user_id)
            if user is None or user.is_active:
                continue
            user.email = Email(email=f"released-{user.id.hex}@invalid.example")
            user.username = f"released_{user.id.hex[:12]}"
            await self.user_repository.update(user)
            await self.token_repository.delete_for_user(user.id)
            await self._suspend_empty_org(user.organization_id)
            released += 1
        return released

    async def _suspend_empty_org(self, organization_id: uuid.UUID) -> None:
        repo = self.organization_repository
        if repo is None or await repo.count_active_users(organization_id):
            return
        organization = await repo.get_by_id(organization_id)
        if organization is not None and organization.status is not OrganizationStatus.SUSPENDED:
            organization.suspend("Sign-up never confirmed")
            await repo.update(organization)

    async def welcome(self, user: User, invited_by: Optional[str]) -> None:
        site = await self._site_name()
        org = await self._org_name(user)
        who = f"{invited_by} created" if invited_by else "An administrator created"
        where = f"in {org} on {site}" if org else f"on {site}"
        await self._send(
            user,
            "welcome",
            f"Welcome to {site}",
            [
                f"{who} an account for you {where}. Sign in with your username, {user.username}, and the password they gave you.",
                "Change your password after you sign in, under Settings, then Account.",
            ],
            action=("Sign in", f"{self.frontend_url}/login"),
        )
