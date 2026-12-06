# api/app/domain/common/rate_limit.py

"""A request counter shared by every API process, for limits on public forms."""

from abc import ABC, abstractmethod


class RateLimiter(ABC):
    @abstractmethod
    async def hit(self, key: str, window_seconds: int) -> int:
        """Count one request for key in the current fixed window; returns the window's count so far."""
        ...
