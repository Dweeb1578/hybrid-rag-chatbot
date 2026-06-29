# backend/tests/test_linker.py
from app.links.linker import inject_hyperlinks, format_sources


def test_inject_hyperlinks_basic():
    link_map = {
        "billing automation": "https://example.com/product/billing",
        "revenue recognition": "https://example.com/product/revenue-recognition",
    }
    text = "Acme provides billing automation and revenue recognition for B2B companies."
    result = inject_hyperlinks(text, link_map)
    assert "[billing automation](https://example.com/product/billing)" in result
    assert "[revenue recognition](https://example.com/product/revenue-recognition)" in result


def test_inject_hyperlinks_max_limit():
    link_map = {
        "word1": "https://example.com/1",
        "word2": "https://example.com/2",
        "word3": "https://example.com/3",
        "word4": "https://example.com/4",
        "word5": "https://example.com/5",
    }
    text = "word1 word2 word3 word4 word5"
    result = inject_hyperlinks(text, link_map, max_links=3)
    assert result.count("](") == 3


def test_inject_hyperlinks_longer_phrases_first():
    link_map = {
        "revenue": "https://example.com/revenue",
        "revenue recognition": "https://example.com/product/revenue-recognition",
    }
    text = "We handle revenue recognition automatically."
    result = inject_hyperlinks(text, link_map, max_links=4)
    assert "[revenue recognition](https://example.com/product/revenue-recognition)" in result


def test_inject_hyperlinks_case_insensitive():
    link_map = {"billing automation": "https://example.com/product/billing"}
    text = "Billing Automation is our core product."
    result = inject_hyperlinks(text, link_map)
    assert "](https://example.com/product/billing)" in result


def test_inject_hyperlinks_no_matches():
    link_map = {"billing automation": "https://example.com/product/billing"}
    text = "The weather is nice today."
    result = inject_hyperlinks(text, link_map)
    assert result == text


def test_source_attribution():
    sources = [
        {"source_url": "https://example.com/product/billing", "title": "Billing"},
        {"source_url": "https://example.com/product/metering", "title": "Metering"},
        {"source_url": "", "title": "Untitled"},
    ]
    result = format_sources(sources)
    assert "Billing" in result
    assert "Metering" in result
    assert "Untitled" not in result
