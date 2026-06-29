# backend/tests/test_reranker.py
from app.rag.reranker import rerank
from app.rag.retriever import RetrievedChunk


def test_rerank_reorders_by_relevance():
    query = "How does billing automation work?"
    chunks = [
        RetrievedChunk(id="1", text="Our office is in New York City.", score=0.5, metadata={}),
        RetrievedChunk(id="2", text="Billing automation handles invoicing and payments automatically.", score=0.4, metadata={}),
        RetrievedChunk(id="3", text="Revenue recognition follows ASC 606 standards.", score=0.3, metadata={}),
    ]
    result = rerank(query, chunks, top_n=2)
    assert len(result) == 2
    assert result[0].id == "2"


def test_rerank_returns_top_n():
    query = "test"
    chunks = [
        RetrievedChunk(id=str(i), text=f"document {i}", score=0.5, metadata={})
        for i in range(10)
    ]
    result = rerank(query, chunks, top_n=3)
    assert len(result) == 3


def test_rerank_empty_chunks():
    result = rerank("test", [], top_n=5)
    assert result == []
