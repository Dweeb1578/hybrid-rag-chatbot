# backend/app/chat/feedback.py
"""Feedback storage and chunk-level quality tracking via Redis."""

import json
import time

import redis

from app.config import settings

FEEDBACK_PREFIX = "zchat:fb:"
CHUNK_NEG_PREFIX = "zchat:chunk_neg:"
MSG_CACHE_PREFIX = "zchat:cache_msg:"

CHUNK_FLAG_THRESHOLD = 3  # chunks with >= this many thumbs-down get deprioritized


class FeedbackStore:
    def __init__(self) -> None:
        self.redis = redis.from_url(settings.redis_url, decode_responses=True)
        self.redis.ping()

    def store(
        self,
        message_id: str,
        query: str,
        response: str,
        chunk_ids: list[str],
        rating: str,
    ) -> None:
        """Store a feedback entry and update chunk flags if negative."""
        entry = {
            "query": query,
            "response": response,
            "chunk_ids": chunk_ids,
            "rating": rating,
            "timestamp": time.time(),
        }
        self.redis.setex(
            f"{FEEDBACK_PREFIX}{message_id}",
            86400 * 30,  # 30 days retention
            json.dumps(entry),
        )

        if rating == "down":
            for cid in chunk_ids:
                self.redis.incr(f"{CHUNK_NEG_PREFIX}{cid}")

    def get_flagged_chunk_ids(self, chunk_ids: list[str]) -> set[str]:
        """Return the subset of chunk_ids that have been flagged too many times."""
        if not chunk_ids:
            return set()
        flagged = set()
        pipe = self.redis.pipeline()
        for cid in chunk_ids:
            pipe.get(f"{CHUNK_NEG_PREFIX}{cid}")
        counts = pipe.execute()
        for cid, count in zip(chunk_ids, counts):
            if count is not None and int(count) >= CHUNK_FLAG_THRESHOLD:
                flagged.add(cid)
        return flagged

    def link_message_to_cache(self, message_id: str, cache_key: str) -> None:
        """Store a reverse lookup so we can evict/extend cache on feedback."""
        self.redis.setex(f"{MSG_CACHE_PREFIX}{message_id}", 86400, cache_key)

    def get_cache_key(self, message_id: str) -> str | None:
        return self.redis.get(f"{MSG_CACHE_PREFIX}{message_id}")
