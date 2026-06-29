# backend/app/ingestion/sitemap_links.py
import asyncio
import json
import re
from pathlib import Path

import httpx
from bs4 import BeautifulSoup


async def fetch_sitemap_urls(sitemap_url: str) -> list[str]:
    async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
        resp = await client.get(sitemap_url)
        resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "lxml-xml")
    urls = [loc.text.strip() for loc in soup.find_all("loc")]
    return urls


async def extract_keywords_from_page(url: str) -> list[str]:
    try:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                return []
    except httpx.HTTPError:
        return []

    soup = BeautifulSoup(resp.text, "lxml")
    keywords: list[str] = []

    if soup.title and soup.title.string:
        title = soup.title.string.strip()
        cleaned = re.sub(r'\s*[\|:\u2013\u2014-]\s*Acme.*$', '', title, flags=re.IGNORECASE)
        cleaned = re.sub(r'^Acme\s*[\|:\u2013\u2014-]\s*', '', cleaned, flags=re.IGNORECASE)
        if cleaned and len(cleaned) > 2:
            keywords.append(cleaned.strip().lower())

    for tag in soup.find_all(["h1", "h2"]):
        text = tag.get_text(strip=True).lower()
        if text and 3 < len(text) < 60:
            keywords.append(text)

    meta = soup.find("meta", attrs={"name": "description"})
    if meta and meta.get("content"):
        desc = meta["content"].strip().lower()
        words = desc.split()
        for i in range(len(words)):
            for n in range(2, 5):
                if i + n <= len(words):
                    phrase = " ".join(words[i:i + n])
                    if len(phrase) > 5:
                        keywords.append(phrase)

    return list(set(keywords))


async def generate_link_map(
    sitemap_url: str = "https://example.com/sitemap.xml",
    output_path: str | None = None,
) -> dict[str, str]:
    print(f"[sitemap] Fetching sitemap from {sitemap_url}")
    urls = await fetch_sitemap_urls(sitemap_url)
    print(f"[sitemap] Found {len(urls)} URLs")

    link_map: dict[str, str] = {}

    for url in urls:
        print(f"[sitemap] Processing {url}")
        keywords = await extract_keywords_from_page(url)
        for kw in keywords:
            if kw not in link_map:
                link_map[kw] = url

    link_map = dict(sorted(link_map.items(), key=lambda x: -len(x[0])))

    if output_path is None:
        output_path = str(
            Path(__file__).parent.parent / "links" / "link_map.json"
        )

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(link_map, f, indent=2)

    print(f"[sitemap] Generated {len(link_map)} keyword mappings -> {output_path}")
    return link_map


if __name__ == "__main__":
    asyncio.run(generate_link_map())
