import uuid

import redis

_RELEASE_SCRIPT = """
if redis.call('get', KEYS[1]) == ARGV[1] then
  return redis.call('del', KEYS[1])
else
  return 0
end
"""


class AnalysisCache:
    """Cache kết quả phân tích và khoá single-flight theo mã."""

    def __init__(self, redis_url: str, lock_ttl_seconds: int = 1800, client=None):
        # `client` lets tests inject fakeredis; production builds from URL.
        self._redis = (
            client
            if client is not None
            else redis.Redis.from_url(redis_url, decode_responses=True)
        )
        self._lock_ttl = lock_ttl_seconds

    def get(self, symbol: str):
        return self._redis.get(f"analysis:{symbol}")

    def set(self, symbol: str, report_id: str, ttl_seconds: int = 1500) -> None:
        self._redis.set(f"analysis:{symbol}", report_id, ex=ttl_seconds)

    def acquire_lock(self, symbol: str) -> str | None:
        """Return a lock token when acquired, None when another job holds it."""
        token = uuid.uuid4().hex
        acquired = self._redis.set(
            f"analysis-lock:{symbol}", token, nx=True, ex=self._lock_ttl
        )
        return token if acquired else None

    def release_lock(self, symbol: str, token: str | None) -> None:
        if not token:
            return
        self._redis.eval(_RELEASE_SCRIPT, 1, f"analysis-lock:{symbol}", token)

    def is_locked(self, symbol: str) -> bool:
        return self._redis.exists(f"analysis-lock:{symbol}") == 1


    def ping(self) -> bool:
        try:
            return bool(self._redis.ping())
        except Exception:
            return False
