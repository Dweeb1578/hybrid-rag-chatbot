# backend/app/rag/cache.py
import json
import hashlib

import numpy as np
import redis

from app.config import settings
from app.rag.embeddings import EmbeddingService


class SemanticCache:
    def __init__(self) -> None:
        self.redis = redis.from_url(settings.redis_url, decode_responses=False)
        self.redis.ping()  # fail fast if Redis is down
        self.embedder = EmbeddingService()
        self.threshold = settings.cache_similarity_threshold
        self.ttl = settings.cache_ttl_seconds
        self.prefix = "zchat:cache:"

    def _cosine_similarity(self, a: list[float], b: list[float]) -> float:
        a_arr = np.array(a)
        b_arr = np.array(b)
        return float(np.dot(a_arr, b_arr) / (np.linalg.norm(a_arr) * np.linalg.norm(b_arr) + 1e-8))

    def get(self, query: str) -> dict | None:
        """Return cached entry dict or None.

        Returns: {"response": str, "sources": list, "chunk_ids": list, "message_id": str}
        """
        query_embedding = self.embedder.embed(query)
        keys = self.redis.keys(f"{self.prefix}*")

        best_score = -1.0
        best_entry = None

        for key in keys:
            raw = self.redis.get(key)
            if raw is None:
                continue
            entry = json.loads(raw)
            cached_embedding = entry["embedding"]
            similarity = self._cosine_similarity(query_embedding, cached_embedding)
            if similarity > best_score:
                best_score = similarity
                best_entry = entry

        if best_score >= self.threshold and best_entry is not None:
            return {
                "response": best_entry["response"],
                "sources": best_entry.get("sources", []),
                "chunk_ids": best_entry.get("chunk_ids", []),
                "message_id": best_entry.get("message_id", ""),
            }
        return None

    def put(
        self,
        query: str,
        response: str,
        sources: list[dict] | None = None,
        chunk_ids: list[str] | None = None,
        message_id: str = "",
    ) -> str:
        """Cache a response. Returns the cache key."""
        embedding = self.embedder.embed(query)
        key = f"{self.prefix}{hashlib.md5(query.encode()).hexdigest()}"
        entry = json.dumps({
            "embedding": embedding,
            "response": response,
            "query": query,
            "sources": sources or [],
            "chunk_ids": chunk_ids or [],
            "message_id": message_id,
        })
        self.redis.setex(key, self.ttl, entry)
        return key

    def evict(self, cache_key: str) -> None:
        """Remove a specific cache entry."""
        self.redis.delete(cache_key)

    def extend_ttl(self, cache_key: str, extra_seconds: int | None = None) -> None:
        """Extend TTL of a cached entry (reward good responses)."""
        extra = extra_seconds or self.ttl
        self.redis.expire(cache_key, extra)

    def clear(self) -> None:
        keys = self.redis.keys(f"{self.prefix}*")
        if keys:
            self.redis.delete(*keys)
