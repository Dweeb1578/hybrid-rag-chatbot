from dataclasses import dataclass

from pinecone import Pinecone
from rank_bm25 import BM25Okapi

from app.config import settings
from app.rag.embeddings import EmbeddingService


@dataclass
class RetrievedChunk:
    id: str
    text: str
    score: float
    metadata: dict


_bm25_corpus: list[dict] | None = None
_bm25_index: BM25Okapi | None = None
_pinecone_index = None


def load_bm25_corpus(documents: list[dict]) -> None:
    """Load documents into BM25 index. Each doc: {"id": str, "text": str, "metadata": dict}"""
    global _bm25_corpus, _bm25_index
    _bm25_corpus = documents
    tokenized = [doc["text"].lower().split() for doc in documents]
    _bm25_index = BM25Okapi(tokenized)


def search_bm25(query: str, top_k: int = 10) -> list[RetrievedChunk]:
    if _bm25_index is None or _bm25_corpus is None:
        return []
    tokenized_query = query.lower().split()
    scores = _bm25_index.get_scores(tokenized_query)
    top_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]

    results = []
    for idx in top_indices:
        if scores[idx] > 0:
            doc = _bm25_corpus[idx]
            results.append(
                RetrievedChunk(
                    id=doc["id"],
                    text=doc["text"],
                    score=float(scores[idx]),
                    metadata=doc.get("metadata", {}),
                )
            )
    return results


def set_pinecone_index(index) -> None:
    global _pinecone_index
    _pinecone_index = index


def _get_pinecone_index():
    global _pinecone_index
    if _pinecone_index is None:
        pc = Pinecone(api_key=settings.pinecone_api_key)
        desc = pc.describe_index(name=settings.pinecone_index_name)
        _pinecone_index = pc.Index(host=desc.host)
    return _pinecone_index


def search_pinecone(
    query_embedding: list[float],
    top_k: int = 10,
    filter_metadata: dict | None = None,
) -> list[RetrievedChunk]:
    index = _get_pinecone_index()

    query_params = {
        "vector": query_embedding,
        "top_k": top_k,
        "include_metadata": True,
        "namespace": "default",
    }
    if filter_metadata:
        query_params["filter"] = filter_metadata

    results = index.query(**query_params)

    return [
        RetrievedChunk(
            id=match.id,
            text=match.metadata.get("text", ""),
            score=match.score,
            metadata=match.metadata,
        )
        for match in results.matches
    ]


def reciprocal_rank_fusion(
    ranked_lists: list[list[RetrievedChunk]], k: int = 60
) -> list[RetrievedChunk]:
    scores: dict[str, float] = {}
    chunk_map: dict[str, RetrievedChunk] = {}

    for ranked_list in ranked_lists:
        for rank, chunk in enumerate(ranked_list):
            rrf_score = 1.0 / (k + rank + 1)
            scores[chunk.id] = scores.get(chunk.id, 0.0) + rrf_score
            if chunk.id not in chunk_map:
                chunk_map[chunk.id] = chunk

    sorted_ids = sorted(scores, key=lambda cid: scores[cid], reverse=True)

    return [
        RetrievedChunk(
            id=cid,
            text=chunk_map[cid].text,
            score=scores[cid],
            metadata=chunk_map[cid].metadata,
        )
        for cid in sorted_ids
    ]


def hybrid_retrieve(
    query: str,
    embedder: EmbeddingService,
    top_k: int = 10,
    filter_metadata: dict | None = None,
) -> list[RetrievedChunk]:
    query_embedding = embedder.embed(query)
    semantic_results = search_pinecone(query_embedding, top_k=top_k, filter_metadata=filter_metadata)
    bm25_results = search_bm25(query, top_k=top_k)
    merged = reciprocal_rank_fusion([semantic_results, bm25_results])
    return merged
