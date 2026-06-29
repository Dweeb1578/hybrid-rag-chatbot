# backend/app/links/linker.py
import json
import re
from pathlib import Path

from app.config import settings

_link_map: dict[str, str] | None = None


def load_link_map(path: str | None = None) -> dict[str, str]:
    global _link_map
    if _link_map is not None:
        return _link_map

    if path is None:
        path = str(Path(__file__).parent / "link_map.json")

    with open(path) as f:
        _link_map = json.load(f)
    return _link_map


_MIN_KEYWORD_LEN = 15


def _normalize(text: str) -> str:
    """Normalize unicode dashes/quotes to ASCII for matching."""
    return (
        text.replace("\u2011", "-")
        .replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u00a0", " ")
        .replace("\u202f", " ")
    )


def inject_hyperlinks(
    text: str,
    link_map: dict[str, str] | None = None,
    max_links: int | None = None,
) -> str:
    if link_map is None:
        link_map = load_link_map()
    if max_links is None:
        max_links = settings.max_hyperlinks_per_response

    # Only use keywords that are meaningful phrases (not "sales", "all on", etc.)
    sorted_keywords = sorted(
        (k for k in link_map if len(k) >= _MIN_KEYWORD_LEN),
        key=len,
        reverse=True,
    )

    normalized_text = _normalize(text)
    links_added = 0
    used_positions: list[tuple[int, int]] = []

    for keyword in sorted_keywords:
        if links_added >= max_links:
            break

        url = link_map[keyword]
        pattern = re.compile(r"\b" + re.escape(keyword) + r"\b", re.IGNORECASE)
        match = pattern.search(normalized_text)

        if match:
            start, end = match.start(), match.end()
            overlaps = any(
                start < existing_end and end > existing_start
                for existing_start, existing_end in used_positions
            )
            if overlaps:
                continue

            original_text = text[start:end]
            replacement = f"[{original_text}]({url})"
            text = text[:start] + replacement + text[end:]
            normalized_text = normalized_text[:start] + replacement + normalized_text[end:]

            replacement_end = start + len(replacement)
            offset = len(replacement) - len(original_text)

            used_positions = [
                (s + offset if s > start else s, e + offset if e > start else e)
                for s, e in used_positions
            ]
            used_positions.append((start, replacement_end))

            links_added += 1

    return text


def _normalize_url(url: str) -> str:
    """Strip trailing slashes and fragments for dedup comparison."""
    url = url.split("#")[0].split("?")[0]
    return url.rstrip("/")


def collect_sources(source_metadatas: list[dict], max_sources: int = 2) -> list[dict]:
    seen_urls: set[str] = set()
    sources: list[dict] = []

    for meta in source_metadatas:
        url = meta.get("source_url", "")
        title = meta.get("title", "")
        if not url:
            continue
        normalized = _normalize_url(url)
        if normalized in seen_urls:
            continue
        seen_urls.add(normalized)
        sources.append({"title": title or url, "url": url})
        if len(sources) >= max_sources:
            break

    return sources
