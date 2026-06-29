# backend/app/chat/router.py
from fastapi import APIRouter
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from app.chat.service import ChatService

router = APIRouter(prefix="/api", tags=["chat"])

chat_service = ChatService()


class ChatRequest(BaseModel):
    session_id: str
    message: str


class SessionResponse(BaseModel):
    session_id: str


class FeedbackRequest(BaseModel):
    message_id: str
    rating: str  # "up" or "down"
    query: str = ""
    response: str = ""


@router.post("/session", response_model=SessionResponse)
async def create_session():
    sid = chat_service.create_session()
    return SessionResponse(session_id=sid)


@router.post("/chat")
async def chat(request: ChatRequest):
    async def event_generator():
        async for payload in chat_service.chat(request.session_id, request.message):
            yield {"data": payload}
        yield {"event": "done", "data": ""}

    return EventSourceResponse(event_generator())


@router.post("/feedback")
async def feedback(request: FeedbackRequest):
    chat_service.submit_feedback(
        request.message_id,
        request.rating,
        request.query,
        request.response,
    )
    return {"status": "ok"}
