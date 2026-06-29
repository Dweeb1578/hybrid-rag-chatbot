# backend/app/chat/session.py
import time
import uuid
from dataclasses import dataclass, field

from app.config import settings


@dataclass
class Message:
    role: str  # "user" or "assistant"
    content: str


@dataclass
class Session:
    messages: list[Message] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    last_active: float = field(default_factory=time.time)


class SessionStore:
    def __init__(self, ttl_seconds: int | None = None) -> None:
        self.ttl = ttl_seconds if ttl_seconds is not None else settings.session_ttl_seconds
        self._sessions: dict[str, Session] = {}

    def create(self) -> str:
        sid = uuid.uuid4().hex[:12]
        self._sessions[sid] = Session()
        return sid

    def get(self, session_id: str) -> list[Message] | None:
        self._cleanup()
        session = self._sessions.get(session_id)
        if session is None:
            return None
        session.last_active = time.time()
        return list(session.messages)

    def add(self, session_id: str, message: Message) -> None:
        session = self._sessions.get(session_id)
        if session is None:
            return
        session.messages.append(message)
        session.last_active = time.time()

    def exchange_count(self, session_id: str) -> int:
        session = self._sessions.get(session_id)
        if session is None:
            return 0
        return sum(1 for m in session.messages if m.role == "assistant")

    def _cleanup(self) -> None:
        now = time.time()
        expired = [
            sid for sid, s in self._sessions.items()
            if now - s.last_active > self.ttl
        ]
        for sid in expired:
            del self._sessions[sid]
