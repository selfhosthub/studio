# api/app/infrastructure/repositories/account_token_repository.py

"""SQLAlchemy adapter for mailed account links."""

import uuid
from datetime import datetime
from typing import List, Optional, Sequence, Set

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.email.account_tokens import AccountToken, AccountTokenRepository, TokenPurpose
from app.infrastructure.persistence.models import AccountTokenModel


class SQLAlchemyAccountTokenRepository(AccountTokenRepository):
    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _to_domain(m: AccountTokenModel) -> AccountToken:
        return AccountToken(
            id=m.id,
            user_id=m.user_id,
            purpose=TokenPurpose(m.purpose),
            token_hash=m.token_hash,
            data=dict(m.data or {}),
            expires_at=m.expires_at,
            used_at=m.used_at,
            cancelled_at=m.cancelled_at,
            created_at=m.created_at,
        )

    async def create(self, token: AccountToken) -> AccountToken:
        model = AccountTokenModel(
            id=token.id,
            user_id=token.user_id,
            purpose=token.purpose.value,
            token_hash=token.token_hash,
            data=dict(token.data),
            expires_at=token.expires_at,
            used_at=token.used_at,
        )
        self.session.add(model)
        await self.session.commit()
        await self.session.refresh(model)
        return self._to_domain(model)

    async def get_by_hash(self, token_hash: str) -> Optional[AccountToken]:
        result = await self.session.execute(
            select(AccountTokenModel).where(AccountTokenModel.token_hash == token_hash)
        )
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model else None

    async def mark_used(self, token_id: uuid.UUID, now: datetime) -> None:
        await self.session.execute(
            update(AccountTokenModel).where(AccountTokenModel.id == token_id).values(used_at=now)
        )
        await self.session.commit()

    async def revoke_open(self, user_id: uuid.UUID, purpose: TokenPurpose, now: datetime) -> None:
        await self.session.execute(
            update(AccountTokenModel)
            .where(AccountTokenModel.user_id == user_id)
            .where(AccountTokenModel.purpose == purpose.value)
            .where(AccountTokenModel.used_at.is_(None))
            .where(AccountTokenModel.cancelled_at.is_(None))
            .values(cancelled_at=now)
        )
        await self.session.commit()

    async def any_redeemed(self, user_id: uuid.UUID, purpose: TokenPurpose) -> bool:
        result = await self.session.execute(
            select(func.count())
            .select_from(AccountTokenModel)
            .where(AccountTokenModel.user_id == user_id)
            .where(AccountTokenModel.purpose == purpose.value)
            .where(AccountTokenModel.used_at.is_not(None))
        )
        return bool(result.scalar())

    async def unredeemed_users(self, purpose: TokenPurpose, issued_before: datetime) -> List[uuid.UUID]:
        result = await self.session.execute(
            select(AccountTokenModel.user_id)
            .where(AccountTokenModel.purpose == purpose.value)
            .group_by(AccountTokenModel.user_id)
            .having(func.min(AccountTokenModel.created_at) < issued_before)
            .having(func.count(AccountTokenModel.used_at) == 0)
        )
        return list(result.scalars().all())

    async def delete_for_user(self, user_id: uuid.UUID) -> None:
        await self.session.execute(delete(AccountTokenModel).where(AccountTokenModel.user_id == user_id))
        await self.session.commit()

    async def open_users(self, user_ids: Sequence[uuid.UUID], purpose: TokenPurpose) -> Set[uuid.UUID]:
        if not user_ids:
            return set()
        result = await self.session.execute(
            select(AccountTokenModel.user_id)
            .where(AccountTokenModel.user_id.in_(list(user_ids)))
            .where(AccountTokenModel.purpose == purpose.value)
            .where(AccountTokenModel.used_at.is_(None))
            .where(AccountTokenModel.cancelled_at.is_(None))
            .distinct()
        )
        return set(result.scalars().all())

    async def latest(self, user_id: uuid.UUID, purpose: TokenPurpose) -> Optional[AccountToken]:
        result = await self.session.execute(
            select(AccountTokenModel)
            .where(AccountTokenModel.user_id == user_id)
            .where(AccountTokenModel.purpose == purpose.value)
            .order_by(AccountTokenModel.created_at.desc())
            .limit(1)
        )
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model else None
