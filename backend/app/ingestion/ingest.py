# backend/app/ingestion/ingest.py
import asyncio
import json
import sys
from pathlib import Path

from pinecone import (
    Pinecone,
    ServerlessSpec,
)

from app.config import settings
from app.rag.embeddings import EmbeddingService
from app.ingestion.scraper import scrape_urls, ScrapedPage
from app.ingestion.chunker import chunk_text, Chunk


def get_pinecone_index():
    pc = Pinecone(api_key=settings.pinecone_api_key)

    existing = [idx.name for idx in pc.list_indexes()]
    if settings.pinecone_index_name not in existing:
        print(f"[ingest] Creating index '{settings.pinecone_index_name}'")
        pc.create_index(
            name=settings.pinecone_index_name,
            dimension=384,
            spec=ServerlessSpec(
                cloud="aws",
                region="us-east-1",
            ),
        )
    else:
        print(f"[ingest] Index '{settings.pinecone_index_name}' already exists")

    desc = pc.describe_index(name=settings.pinecone_index_name)
    return pc.Index(host=desc.host)


def ingest_chunks(chunks: list[Chunk], embedder: EmbeddingService, index) -> int:
    batch_size = 100
    total = 0

    for i in range(0, len(chunks), batch_size):
        batch = chunks[i : i + batch_size]
        texts = [c.text for c in batch]
        vectors = embedder.embed_batch(texts)

        upsert_data = []
        for chunk, vec in zip(batch, vectors):
            meta = {**chunk.metadata, "text": chunk.text}
            upsert_data.append((chunk.id, vec, meta))

        index.upsert(vectors=upsert_data, namespace="default")
        total += len(batch)
        print(f"[ingest] Upserted {total}/{len(chunks)} chunks")

    return total


async def run_ingestion(urls_file: str | None = None, urls: list[str] | None = None):
    if urls is None and urls_file:
        with open(urls_file) as f:
            urls = [line.strip() for line in f if line.strip() and not line.startswith("#")]

    if not urls:
        print("[ingest] No URLs provided. Pass a file with --urls or a list.")
        return

    print(f"[ingest] Scraping {len(urls)} URLs...")
    pages: list[ScrapedPage] = await scrape_urls(urls)
    print(f"[ingest] Scraped {len(pages)} pages successfully")

    all_chunks: list[Chunk] = []
    for page in pages:
        doc_type = _classify_doc_type(page.url)
        chunks = chunk_text(
            page.text,
            chunk_size=500,
            chunk_overlap=50,
            metadata={
                "source_url": page.url,
                "title": page.title,
                "doc_type": doc_type,
            },
        )
        all_chunks.extend(chunks)

    print(f"[ingest] Created {len(all_chunks)} chunks from {len(pages)} pages")

    embedder = EmbeddingService()
    index = get_pinecone_index()
    total = ingest_chunks(all_chunks, embedder, index)
    print(f"[ingest] Done. {total} chunks upserted to Pinecone.")


def ingest_faq_file(faq_path: str):
    """Ingest a JSON FAQ file. Expected format: [{"question": "...", "answer": "..."}]"""
    with open(faq_path) as f:
        faqs = json.load(f)

    chunks: list[Chunk] = []
    for faq in faqs:
        text = f"Q: {faq['question']}\nA: {faq['answer']}"
        chunks.append(
            Chunk(
                text=text,
                metadata={
                    "source_url": faq.get("url", ""),
                    "title": faq["question"],
                    "doc_type": "faq",
                },
            )
        )

    embedder = EmbeddingService()
    index = get_pinecone_index()
    total = ingest_chunks(chunks, embedder, index)
    print(f"[ingest] Done. {total} FAQ chunks upserted.")


def _classify_doc_type(url: str) -> str:
    url_lower = url.lower()
    if "case-stud" in url_lower or "customer" in url_lower:
        return "case_study"
    if "compare" in url_lower or "vs" in url_lower or "alternative" in url_lower:
        return "competitor"
    if "help" in url_lower or "docs" in url_lower or "support" in url_lower:
        return "help_doc"
    if "faq" in url_lower:
        return "faq"
    return "website"


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python -m app.ingestion.ingest urls.txt        # Scrape & ingest URLs")
        print("  python -m app.ingestion.ingest --faq faq.json  # Ingest FAQ file")
        sys.exit(1)

    if sys.argv[1] == "--faq":
        ingest_faq_file(sys.argv[2])
    else:
        asyncio.run(run_ingestion(urls_file=sys.argv[1]))
