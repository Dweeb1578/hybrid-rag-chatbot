from app.rag.embeddings import EmbeddingService


def test_embed_single_text_returns_list_of_floats():
    service = EmbeddingService()
    result = service.embed("hello world")
    assert isinstance(result, list)
    assert len(result) == 384  # MiniLM-L6-v2 dimension
    assert all(isinstance(x, float) for x in result)


def test_embed_batch_returns_correct_shape():
    service = EmbeddingService()
    texts = ["hello", "world", "test"]
    results = service.embed_batch(texts)
    assert len(results) == 3
    assert all(len(v) == 384 for v in results)


def test_embed_empty_string():
    service = EmbeddingService()
    result = service.embed("")
    assert isinstance(result, list)
    assert len(result) == 384
