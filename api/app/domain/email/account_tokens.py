# api/app/domain/email/account_tokens.py

"""Single-use links mailed to a user: password reset, email verification and invites. Only a hash is stored."""

import hashlib
import secrets
import uuid
from abc import ABC, abstractmethod
from datetime import UTC, datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from pydantic import Field

from app.domain.common.base_entity import AggregateRoot


class TokenPurpose(str, Enum):
    PASSWORD_RESET = "password_reset"
    EMAIL_VERIFICATION = "email_verification"
    INVITE = "invite"


# How long each link works
TOKEN_LIFETIMES = {
    TokenPurpose.PASSWORD_RESET: timedelta(hours=1),
    TokenPurpose.EMAIL_VERIFICATION: timedelta(hours=48),
    TokenPurpose.INVITE: timedelta(days=7),
}


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


class AccountToken(AggregateRoot):
    user_id: uuid.UUID
    purpose: TokenPurpose
    token_hash: str
    expires_at: datetime
    used_at: Optional[datetime] = None
    # Set when a newer link replaced this one or its email was abandoned
    cancelled_at: Optional[datetime] = None
    data: Dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def issue(
        cls, user_id: uuid.UUID, purpose: TokenPurpose, data: Optional[Dict[str, Any]] = None
    ) -> Tuple["AccountToken", str]:
        """A new token and the raw value to mail; the raw value is never stored."""
        raw = secrets.token_urlsafe(32)
        token = cls(
            user_id=user_id,
            purpose=purpose,
            token_hash=hash_token(raw),
            expires_at=datetime.now(UTC) + TOKEN_LIFETIMES[purpose],
            data=data or {},
        )
        return token, raw

    def usable(self, now: datetime) -> bool:
        return self.used_at is None and self.cancelled_at is None and self.expires_at > now


class AccountTokenRepository(ABC):
    @abstractmethod
    async def create(self, token: AccountToken) -> AccountToken: ...

    @abstractmethod
    async def get_by_hash(self, token_hash: str) -> Optional[AccountToken]: ...

    @abstractmethod
    async def mark_used(self, token_id: uuid.UUID, now: datetime) -> None: ...

    @abstractmethod
    async def revoke_open(self, user_id: uuid.UUID, purpose: TokenPurpose, now: datetime) -> None:
        """Cancel every unused token of a user and purpose, so those links stop working."""
        ...

    @abstractmethod
    async def any_redeemed(self, user_id: uuid.UUID, purpose: TokenPurpose) -> bool:
        """True when a link of this purpose was ever opened and used."""
        ...

    @abstractmethod
    async def unredeemed_users(self, purpose: TokenPurpose, issued_before: datetime) -> List[uuid.UUID]:
        """Users whose first link of this purpose is older than issued_before and none was ever used."""
        ...

    @abstractmethod
    async def delete_for_user(self, user_id: uuid.UUID) -> None: ...

    @abstractmethod
    async def open_users(self, user_ids: Sequence[uuid.UUID], purpose: TokenPurpose) -> Set[uuid.UUID]:
        """Which of these users hold an unused, uncancelled link of this purpose."""
        ...

    @abstractmethod
    async def latest(self, user_id: uuid.UUID, purpose: TokenPurpose) -> Optional[AccountToken]:
        """The newest token of a user and purpose, used or not."""
        ...
