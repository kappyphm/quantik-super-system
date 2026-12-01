import redis


class AnalysisCache:
    """Cache kết quả phân tích và khoá single-flight theo mã."""

    def __init__(self, redis_url: str):
        self._redis = redis.Redis.from_url(redis_url, decode_responses=True)

    def get(self, symbol: str):
        return self._redis.get(f"analysis:{symbol}")

    def acquire_lock(self, symbol: str) -> bool:
        return bool(self._redis.set(f"analysis-lock:{symbol}", "1", nx=True, ex=1800))
