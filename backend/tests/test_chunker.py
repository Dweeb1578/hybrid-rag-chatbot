# backend/tests/test_chunker.py
from app.ingestion.chunker import chunk_text, Chunk


def test_chunk_text_basic():
    text = "word " * 200  # 200 words
    chunks = chunk_text(text, chunk_size=500, chunk_overlap=50)
    assert len(chunks) >= 1
    for c in chunks:
        assert isinstance(c, Chunk)
        assert len(c.text) > 0


def test_chunk_preserves_metadata():
    text = "This is a test document about billing automation."
    metadata = {"source_url": "https://example.com", "doc_type": "website", "title": "Home"}
    chunks = chunk_text(text, chunk_size=500, chunk_overlap=50, metadata=metadata)
    assert len(chunks) >= 1
    assert chunks[0].metadata["source_url"] == "https://example.com"
    assert chunks[0].metadata["doc_type"] == "website"
    assert chunks[0].metadata["title"] == "Home"


def test_chunk_overlap():
    sentences = [f"Sentence number {i} is here." for i in range(50)]
    text = " ".join(sentences)
    chunks = chunk_text(text, chunk_size=200, chunk_overlap=50)
    if len(chunks) >= 2:
        end_of_first = chunks[0].text[-50:]
        assert end_of_first in chunks[1].text or chunks[1].text[:50] in chunks[0].text


def test_short_text_single_chunk():
    text = "Short text."
    chunks = chunk_text(text, chunk_size=500, chunk_overlap=50)
    assert len(chunks) == 1
    assert chunks[0].text == "Short text."


def test_chunk_has_id():
    text = "Some document text for chunking."
    chunks = chunk_text(text, chunk_size=500, chunk_overlap=50, metadata={"source_url": "https://example.com"})
    assert all(c.id is not None and len(c.id) > 0 for c in chunks)
