# backend/tests/test_cache.py
import json
from unittest.mock import MagicMock, patch
from app.rag.cache import SemanticCache


def _make_cache() -> SemanticCache:
    """Create a cache with a mock Redis client."""
    with patch("app.rag.cache.redis.from_url") as mock_redis:
        mock_client = MagicMock()
        mock_client.keys.return_value = []
        mock_redis.return_value = mock_client
        cache = SemanticCache()
        cache.redis = mock_client
    return cache


def test_cache_miss_returns_none():
    cache = _make_cache()
    cache.redis.keys.return_value = []
    result = cache.get("what is Acme?")
    assert result is None


def test_cache_stores_and_retrieves():
    cache = _make_cache()
    stored: dict = {}

    def mock_setex(key, ttl, value):
        stored[key] = value

    def mock_keys(pattern):
        return list(stored.keys())

    def mock_get(key):
        return stored.get(key)

    cache.redis.setex = mock_setex
    cache.redis.keys = mock_keys
    cache.redis.get = mock_get

    cache.put("what is Acme?", "Acme is an O2C platform.")

    result = cache.get("what is Acme?")
    assert result is not None
    assert "O2C platform" in result


def test_cache_clear():
    cache = _make_cache()
    cache.redis.keys.return_value = [b"cache:abc123"]
    cache.clear()
    cache.redis.delete.assert_called()
