from app.rag.retriever import reciprocal_rank_fusion, RetrievedChunk


def test_rrf_merges_two_ranked_lists():
    list_a = [
        RetrievedChunk(id="a", text="doc A", score=0.9, metadata={}),
        RetrievedChunk(id="b", text="doc B", score=0.8, metadata={}),
        RetrievedChunk(id="c", text="doc C", score=0.7, metadata={}),
    ]
    list_b = [
        RetrievedChunk(id="b", text="doc B", score=5.0, metadata={}),
        RetrievedChunk(id="d", text="doc D", score=4.0, metadata={}),
        RetrievedChunk(id="a", text="doc A", score=3.0, metadata={}),
    ]
    merged = reciprocal_rank_fusion([list_a, list_b], k=60)
    ids = [c.id for c in merged]
    # "b" appears in both lists at good ranks, should be near top
    assert "b" in ids[:2]
    # All unique docs should be present
    assert set(ids) == {"a", "b", "c", "d"}


def test_rrf_handles_empty_lists():
    merged = reciprocal_rank_fusion([[], []], k=60)
    assert merged == []


def test_rrf_single_list():
    list_a = [
        RetrievedChunk(id="x", text="doc X", score=1.0, metadata={}),
    ]
    merged = reciprocal_rank_fusion([list_a], k=60)
    assert len(merged) == 1
    assert merged[0].id == "x"
