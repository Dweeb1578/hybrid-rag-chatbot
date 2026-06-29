import asyncio
from dataclasses import dataclass

import httpx
from bs4 import BeautifulSoup


@dataclass
class ScrapedPage:
    url: str
    title: str
    text: str


STRIP_TAGS = ["nav", "footer", "header", "script", "style", "noscript", "svg", "img"]


async def scrape_url(url: str) -> ScrapedPage | None:
    try:
        async with httpx.AsyncClient(
            timeout=30.0,
            follow_redirects=True,
            headers={"User-Agent": "SupportBot/1.0"},
        ) as client:
            response = await client.get(url)
            if response.status_code != 200:
                print(f"[scraper] {url} returned {response.status_code}, skipping")
                return None
    except httpx.HTTPError as e:
        print(f"[scraper] Error fetching {url}: {e}")
        return None

    soup = BeautifulSoup(response.text, "lxml")

    for tag in STRIP_TAGS:
        for el in soup.find_all(tag):
            el.decompose()

    title = soup.title.string.strip() if soup.title and soup.title.string else url
    text = soup.get_text(separator=" ", strip=True)
    text = " ".join(text.split())

    if len(text) < 50:
        print(f"[scraper] {url} has very little text ({len(text)} chars), skipping")
        return None

    return ScrapedPage(url=url, title=title, text=text)


async def scrape_urls(urls: list[str], concurrency: int = 5) -> list[ScrapedPage]:
    semaphore = asyncio.Semaphore(concurrency)

    async def _scrape(url: str) -> ScrapedPage | None:
        async with semaphore:
            return await scrape_url(url)

    results = await asyncio.gather(*[_scrape(u) for u in urls])
    return [r for r in results if r is not None]
