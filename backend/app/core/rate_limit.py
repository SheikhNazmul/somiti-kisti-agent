"""A small in-process rate limiter, shared by every endpoint that
needs one (chat today, the login endpoints next).

Counts live in memory on purpose: the service runs as a single
instance, so a shared store would be dead weight. If the service is
ever scaled to several instances, these counts must move to a shared
store such as Redis or the limits will multiply by the instance
count.
"""

import time

from app.core.errors import TooManyRequestsError

_REGISTRY: list["RateLimiter"] = []


def client_ip(request) -> str:
    """The caller's IP. The site is reached through proxies (the
    frontend hosts forward to this service), so request.client is the
    proxy — the first X-Forwarded-For value is the real caller."""
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def clear_all_limiters() -> None:
    """Forget every counted hit. Tests call this between cases."""
    for limiter in _REGISTRY:
        limiter.clear()


class RateLimiter:
    """At most `limit` hits per key in any rolling window."""

    def __init__(self, limit: int, window_seconds: float, message: str):
        self.limit = limit
        self.window = window_seconds
        self.message = message
        self._hits: dict[str, list[float]] = {}
        self._since_cleanup = 0
        _REGISTRY.append(self)

    def hit(self, key: str) -> None:
        now = time.monotonic()
        recent = [t for t in self._hits.get(key, []) if now - t < self.window]
        if len(recent) >= self.limit:
            self._hits[key] = recent
            raise TooManyRequestsError(self.message)
        recent.append(now)
        self._hits[key] = recent
        self._cleanup(now)

    def reset(self, key: str) -> None:
        """Forget one key's hits (a successful login clears its key)."""
        self._hits.pop(key, None)

    def clear(self) -> None:
        self._hits.clear()

    def _cleanup(self, now: float) -> None:
        # Drop keys whose hits have all expired, once in a while, so a
        # long-running process does not grow the dict forever.
        self._since_cleanup += 1
        if self._since_cleanup < 100:
            return
        self._since_cleanup = 0
        stale = [
            key
            for key, stamps in self._hits.items()
            if not stamps or now - stamps[-1] >= self.window
        ]
        for key in stale:
            del self._hits[key]
