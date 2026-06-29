# Hybrid RAG Support Chatbot

A production-style support chatbot for a SaaS website: it answers product
questions from your own docs using **hybrid retrieval** (BM25 sparse + dense
embeddings, fused and reranked), streams responses, and ships as a one-line
embeddable widget.

> The code is generic — point it at any site by setting your own source URLs and
> system prompt. The included defaults use placeholder branding ("Acme").

## Architecture

```
widget (JS)  ──▶  FastAPI  ──▶  hybrid retriever ──▶  reranker ──▶  LLM (streamed)
                     │              │   │
                     │              │   └─ dense: Cohere embeddings → Pinecone
                     │              └───── sparse: BM25 over the doc corpus
                     └─ Redis cache (hot queries) + session memory
```

- **Ingestion** (`app/ingestion`) — sitemap discovery → scrape → clean → chunk → embed.
- **Retrieval** (`app/rag`) — BM25 (`bm25_cache`) + dense (`embeddings` → Pinecone `retriever`), fused and passed through a Cohere `reranker`; `cache` memoises hot queries in Redis.
- **Chat** (`app/chat`) — FastAPI router, streaming service, session memory, feedback capture.
- **Linker** (`app/links`) — maps answers back to the most relevant source page.
- **Widget** (`widget/`) — drop-in `index.html` / `widget.js` / `widget.css`.

## Setup

```bash
cd backend
python -m venv venv && . venv/Scripts/activate   # Windows; bin/activate on mac/linux
pip install -r requirements.txt
cp .env.example .env        # then fill in your keys
uvicorn app.main:app --reload
```

Environment (see `.env.example`): `GROQ_API_KEY`, `PINECONE_API_KEY`,
`PINECONE_INDEX_NAME`, `REDIS_URL`, `HUBSPOT_MEETING_LINK`.

### Ingest your content

Provide your own list of source URLs (or a sitemap) and run the ingestion entry
point in `app/ingestion/ingest.py` to build the vector + BM25 indexes.

## Tests

```bash
cd backend && pytest
```

Covers chunking, embeddings, retriever, reranker, cache, linker, router, service,
and session modules.
