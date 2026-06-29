# backend/tests/test_router.py
from unittest.mock import patch
from fastapi.testclient import TestClient


def _make_app():
    from fastapi import FastAPI
    from app.chat.router import router
    app = FastAPI()
    app.include_router(router)
    return app


def test_create_session():
    with patch("app.chat.router.chat_service") as mock_service:
        mock_service.create_session.return_value = "abc123"
        app = _make_app()
        client = TestClient(app)
        resp = client.post("/api/session")
        assert resp.status_code == 200
        data = resp.json()
        assert data["session_id"] == "abc123"


def test_chat_requires_message():
    with patch("app.chat.router.chat_service"):
        app = _make_app()
        client = TestClient(app)
        resp = client.post("/api/chat", json={"session_id": "abc"})
        assert resp.status_code == 422
