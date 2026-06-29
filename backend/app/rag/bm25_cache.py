# backend/app/rag/bm25_cache.py
"""Disk-based cache for the BM25 corpus to avoid re-fetching from Pinecone on every startup."""

import json
from pathlib import Path

CACHE_DIR = Path(__file__).parent.parent.parent / ".cache"
CACHE_FILE = CACHE_DIR / "bm25_corpus.json"


def load_cached_corpus(expected_count: int) -> list[dict] | None:
    """Return cached corpus if it exists and the vector count matches, else None."""
    if not CACHE_FILE.exists():
        return None
    try:
        data = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        if data.get("vector_count") != expected_count:
            return None
        return data["documents"]
    except (json.JSONDecodeError, KeyError):
        return None


def save_corpus_cache(documents: list[dict], vector_count: int) -> None:
    """Persist corpus to disk alongside the current vector count for invalidation."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    payload = {"vector_count": vector_count, "documents": documents}
    CACHE_FILE.write_text(json.dumps(payload), encoding="utf-8")
