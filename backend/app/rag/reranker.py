# backend/app/rag/reranker.py
from sentence_transformers import CrossEncoder

from app.config import settings
from app.rag.retriever import RetrievedChunk

_model: CrossEncoder | None = None


def _get_model() -> CrossEncoder:
    global _model
    if _model is None:
        _model = CrossEncoder(settings.reranker_model)
    return _model


def rerank(
    query: str,
    chunks: list[RetrievedChunk],
    top_n: int = 5,
) -> list[RetrievedChunk]:
    if not chunks:
        return []

    model = _get_model()
    pairs = [[query, chunk.text] for chunk in chunks]
    scores = model.predict(pairs)

    scored_chunks = list(zip(chunks, scores))
    scored_chunks.sort(key=lambda x: x[1], reverse=True)

    return [
        RetrievedChunk(
            id=chunk.id,
            text=chunk.text,
            score=float(score),
            metadata=chunk.metadata,
        )
        for chunk, score in scored_chunks[:top_n]
    ]
