# api/app/infrastructure/repositories/rate_limit_repository.py

"""Fixed-window request counters in Postgres, so every API process shares one count."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.common.rate_limit import RateLimiter
from app.infrastructure.persistence.models import RateLimitCounterModel

# Windows older than this are deleted when any new window opens
KEEP = timedelta(days=1)


class PostgresRateLimiter(RateLimiter):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def hit(self, key: str, window_seconds: int) -> int:
        now = datetime.now(UTC)
        start = datetime.fromtimestamp(int(now.timestamp()) // window_seconds * window_seconds, UTC)
        stmt = (
            pg_insert(RateLimitCounterModel)
            .values(key=key[:255], window_start=start, count=1)
            .on_conflict_do_update(
                index_elements=[RateLimitCounterModel.key, RateLimitCounterModel.window_start],
                set_={"count": RateLimitCounterModel.count + 1},
            )
            .returning(RateLimitCounterModel.count)
        )
        count = int((await self.session.execute(stmt)).scalar_one())
        if count == 1:
            await self.session.execute(
                delete(RateLimitCounterModel).where(RateLimitCounterModel.window_start < now - KEEP)
            )
        await self.session.commit()
        return count
