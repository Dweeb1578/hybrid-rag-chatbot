# backend/tests/test_session.py
import time
from app.chat.session import SessionStore, Message


def test_create_and_get_session():
    store = SessionStore(ttl_seconds=60)
    sid = store.create()
    history = store.get(sid)
    assert history == []


def test_add_messages_to_session():
    store = SessionStore(ttl_seconds=60)
    sid = store.create()
    store.add(sid, Message(role="user", content="Hello"))
    store.add(sid, Message(role="assistant", content="Hi there!"))
    history = store.get(sid)
    assert len(history) == 2
    assert history[0].role == "user"
    assert history[1].role == "assistant"


def test_get_nonexistent_session_returns_none():
    store = SessionStore(ttl_seconds=60)
    history = store.get("nonexistent-id")
    assert history is None


def test_session_expiry():
    store = SessionStore(ttl_seconds=1)
    sid = store.create()
    store.add(sid, Message(role="user", content="test"))
    time.sleep(1.1)
    store._cleanup()
    history = store.get(sid)
    assert history is None


def test_exchange_count():
    store = SessionStore(ttl_seconds=60)
    sid = store.create()
    store.add(sid, Message(role="user", content="Q1"))
    store.add(sid, Message(role="assistant", content="A1"))
    store.add(sid, Message(role="user", content="Q2"))
    store.add(sid, Message(role="assistant", content="A2"))
    assert store.exchange_count(sid) == 2
