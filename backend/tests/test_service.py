# backend/tests/test_service.py
from app.chat.service import ChatService
from app.rag.retriever import RetrievedChunk
from app.chat.session import Message


def test_format_context():
    service = ChatService.__new__(ChatService)
    chunks = [
        RetrievedChunk(id="1", text="Acme automates billing.", score=0.9, metadata={"source_url": "https://example.com"}),
        RetrievedChunk(id="2", text="Revenue recognition is automated.", score=0.8, metadata={"source_url": "https://example.com/product"}),
    ]
    context = service._format_context(chunks)
    assert "Acme automates billing" in context
    assert "Revenue recognition" in context


def test_format_history():
    service = ChatService.__new__(ChatService)
    messages = [
        Message(role="user", content="What is Acme?"),
        Message(role="assistant", content="Acme is an O2C platform."),
    ]
    history = service._format_history(messages)
    assert "User: What is Acme?" in history
    assert "Assistant: Acme is an O2C platform." in history


def test_format_history_empty():
    service = ChatService.__new__(ChatService)
    history = service._format_history([])
    assert history == "No prior conversation."
