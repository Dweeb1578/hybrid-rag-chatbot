import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from app.ingestion.scraper import scrape_url, ScrapedPage


@pytest.mark.asyncio
async def test_scrape_url_extracts_text():
    html = """
    <html>
    <head><title>Test Page</title></head>
    <body>
        <nav>Navigation stuff</nav>
        <main>
            <h1>Billing Automation</h1>
            <p>Acme automates billing for B2B companies.</p>
        </main>
        <footer>Footer stuff</footer>
    </body>
    </html>
    """
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.text = html

    with patch("app.ingestion.scraper.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client_cls.return_value = mock_client

        result = await scrape_url("https://example.com/test")

    assert isinstance(result, ScrapedPage)
    assert "Billing Automation" in result.text
    assert "Acme automates billing" in result.text
    assert result.title == "Test Page"
    assert result.url == "https://example.com/test"
    assert "Navigation stuff" not in result.text
    assert "Footer stuff" not in result.text


@pytest.mark.asyncio
async def test_scrape_url_handles_error():
    mock_response = MagicMock()
    mock_response.status_code = 404
    mock_response.text = "Not Found"

    with patch("app.ingestion.scraper.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client_cls.return_value = mock_client

        result = await scrape_url("https://example.com/missing")

    assert result is None
