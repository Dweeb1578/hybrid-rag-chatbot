# backend/tests/test_prompts.py
from app.chat.prompts import build_system_prompt, should_show_cta, build_cta_message


def test_system_prompt_contains_guardrails():
    prompt = build_system_prompt()
    assert "Zen" in prompt
    assert "billing" in prompt.lower() or "finance" in prompt.lower()
    assert "sensitive" in prompt.lower() or "internal" in prompt.lower()


def test_cta_triggered_by_keyword():
    assert should_show_cta("Can I see a demo?", exchange_count=1) is True
    assert should_show_cta("What is your pricing?", exchange_count=1) is True
    assert should_show_cta("How do I get started?", exchange_count=1) is True


def test_cta_triggered_by_exchange_count():
    assert should_show_cta("Tell me about metering", exchange_count=3) is True


def test_cta_not_triggered_early():
    assert should_show_cta("What is Acme?", exchange_count=1) is False


def test_cta_message_contains_link():
    msg = build_cta_message()
    assert "Book" in msg or "book" in msg
    assert "http" in msg or "[" in msg
