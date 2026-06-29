# backend/app/chat/service.py
import json
import re
import uuid
from collections.abc import AsyncGenerator

from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage

from app.config import settings
from app.rag.embeddings import EmbeddingService
from app.rag.retriever import hybrid_retrieve, RetrievedChunk
from app.rag.reranker import rerank
from app.rag.cache import SemanticCache
from app.chat.session import SessionStore, Message
from app.chat.prompts import build_system_prompt, should_show_cta, build_cta_message
from app.chat.feedback import FeedbackStore
from app.links.linker import collect_sources


class ChatService:
    def __init__(self) -> None:
        self.embedder = EmbeddingService()
        self.session_store = SessionStore()
        self.llm = ChatGroq(
            api_key=settings.groq_api_key,
            model=settings.groq_model,
            temperature=0.3,
            max_tokens=settings.max_response_tokens,
        )
        try:
            self.cache = SemanticCache()
        except Exception:
            self.cache = None
            print("[chat] Redis unavailable - cache disabled")

        try:
            self.feedback = FeedbackStore()
        except Exception:
            self.feedback = None
            print("[chat] Redis unavailable - feedback disabled")

    def create_session(self) -> str:
        return self.session_store.create()

    async def chat(self, session_id: str, user_message: str) -> AsyncGenerator[str, None]:
        history = self.session_store.get(session_id)
        if history is None:
            session_id = self.create_session()
            history = []

        self.session_store.add(session_id, Message(role="user", content=user_message))

        # Check cache
        if self.cache:
            cached = self.cache.get(user_message)
            if cached is not None:
                msg_id = cached.get("message_id", uuid.uuid4().hex[:12])
                self.session_store.add(
                    session_id, Message(role="assistant", content=cached["response"])
                )
                yield json.dumps({
                    "type": "message",
                    "content": cached["response"],
                    "message_id": msg_id,
                })
                if cached.get("sources"):
                    yield json.dumps({"type": "sources", "items": cached["sources"]})
                return

        # Retrieve context
        retrieved = hybrid_retrieve(
            query=user_message,
            embedder=self.embedder,
            top_k=settings.retrieval_top_k,
        )

        # Check confidence
        if not retrieved or retrieved[0].score < settings.retrieval_confidence_threshold:
            fallback = "I don't have specific information on that. Would you like to speak with our team?"
            cta = build_cta_message()
            full_response = fallback + cta
            self.session_store.add(session_id, Message(role="assistant", content=full_response))
            yield json.dumps({"type": "message", "content": full_response, "message_id": ""})
            return

        # Re-rank
        reranked = rerank(user_message, retrieved, top_n=settings.rerank_top_n)

        # Filter out chunks that have been flagged by negative feedback
        if self.feedback:
            chunk_ids = [c.id for c in reranked]
            flagged = self.feedback.get_flagged_chunk_ids(chunk_ids)
            if flagged:
                reranked = [c for c in reranked if c.id not in flagged]

        if not reranked:
            fallback = "I don't have specific information on that. Would you like to speak with our team?"
            self.session_store.add(session_id, Message(role="assistant", content=fallback))
            yield json.dumps({"type": "message", "content": fallback, "message_id": ""})
            return

        # Build prompt
        context = self._format_context(reranked)
        history_str = self._format_history(history)
        system_prompt = build_system_prompt().format(context=context, history=history_str)

        # Collect full LLM response (don't stream raw tokens to the client)
        full_response = ""
        async for chunk in self.llm.astream([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_message),
        ]):
            token = chunk.content
            if token:
                full_response += token

        # Strip any markdown links the LLM generated — keep the link text, drop the URL
        full_response = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', full_response)
        # Strip bare URLs
        full_response = re.sub(r'https?://\S+', '', full_response)
        # Clean up leftover artifacts (double spaces, empty parens)
        full_response = re.sub(r'\(\s*\)', '', full_response)
        full_response = re.sub(r'  +', ' ', full_response)

        # Generate message ID for feedback tracking
        message_id = uuid.uuid4().hex[:12]
        chunk_ids = [c.id for c in reranked]
        sources = collect_sources([c.metadata for c in reranked])

        # Send the clean, fully-formed response (frontend handles typewriter animation)
        yield json.dumps({
            "type": "message",
            "content": full_response,
            "message_id": message_id,
        })

        # Send sources as structured data
        if sources:
            yield json.dumps({"type": "sources", "items": sources})

        # CTA check
        exchange_count = self.session_store.exchange_count(session_id)
        if should_show_cta(user_message, exchange_count):
            cta = build_cta_message()
            yield json.dumps({"type": "cta", "content": cta})
            full_response += cta

        # Store assistant response and cache
        self.session_store.add(session_id, Message(role="assistant", content=full_response))

        if self.cache:
            cache_key = self.cache.put(
                user_message,
                full_response,
                sources=sources,
                chunk_ids=chunk_ids,
                message_id=message_id,
            )
            if self.feedback:
                self.feedback.link_message_to_cache(message_id, cache_key)

    def submit_feedback(self, message_id: str, rating: str, query: str, response: str) -> None:
        """Process feedback: update cache and flag chunks."""
        if not self.feedback:
            return

        # Look up chunk_ids from the cache entry
        cache_key = self.feedback.get_cache_key(message_id)
        chunk_ids: list[str] = []
        if cache_key and self.cache:
            raw = self.cache.redis.get(cache_key)
            if raw:
                entry = json.loads(raw)
                chunk_ids = entry.get("chunk_ids", [])

        # Store feedback
        self.feedback.store(message_id, query, response, chunk_ids, rating)

        # Cache actions
        if cache_key and self.cache:
            if rating == "up":
                self.cache.extend_ttl(cache_key, extra_seconds=7200)  # 2hr extension
            elif rating == "down":
                self.cache.evict(cache_key)

    def _format_context(self, chunks: list[RetrievedChunk]) -> str:
        parts = []
        for i, chunk in enumerate(chunks, 1):
            # Strip URLs from context so the LLM can't parrot them back
            text = re.sub(r'https?://\S+', '', chunk.text)
            text = re.sub(r'  +', ' ', text).strip()
            parts.append(f"[{i}]\n{text}")
        return "\n\n".join(parts)

    def _format_history(self, messages: list[Message]) -> str:
        if not messages:
            return "No prior conversation."
        parts = []
        for msg in messages[-6:]:
            role = "User" if msg.role == "user" else "Assistant"
            parts.append(f"{role}: {msg.content}")
        return "\n".join(parts)
