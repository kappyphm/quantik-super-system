import fakeredis

from app.cache import AnalysisCache


def make_cache() -> AnalysisCache:
    return AnalysisCache(
        "redis://unused", client=fakeredis.FakeRedis(decode_responses=True)
    )


def test_cache_get_set():
    cache = make_cache()
    assert cache.get("FPT") is None
    cache.set("FPT", "report-1")
    assert cache.get("FPT") == "report-1"


def test_single_flight_lock():
    cache = make_cache()
    token = cache.acquire_lock("FPT")
    assert token is not None
    assert cache.is_locked("FPT") is True
    # A second flight for the same symbol is refused.
    assert cache.acquire_lock("FPT") is None
    # Releasing with a foreign token must not drop the holder's lock.
    cache.release_lock("FPT", "foreign-token")
    assert cache.is_locked("FPT") is True
    cache.release_lock("FPT", token)
    assert cache.is_locked("FPT") is False
    assert cache.acquire_lock("FPT") is not None
