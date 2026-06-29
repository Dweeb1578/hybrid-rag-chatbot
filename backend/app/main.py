# backend/app/main.py
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.config import settings


@asynccontextmanager
async def lifespan(app_instance: FastAPI):
    # Startup: load BM25 corpus (from disk cache or Pinecone)
    try:
        from pinecone import Pinecone
        from app.rag.retriever import load_bm25_corpus, set_pinecone_index
        from app.rag.bm25_cache import load_cached_corpus, save_corpus_cache

        pc = Pinecone(api_key=settings.pinecone_api_key)
        desc = pc.describe_index(name=settings.pinecone_index_name)
        index = pc.Index(host=desc.host)
        set_pinecone_index(index)

        stats = index.describe_index_stats()
        total = stats.total_vector_count
        if total > 0:
            # Try disk cache first
            cached = load_cached_corpus(total)
            if cached is not None:
                load_bm25_corpus(cached)
                print(f"[startup] BM25 index loaded from cache ({len(cached)} documents)")
            else:
                print(f"[startup] Cache miss — fetching {total} documents from Pinecone...")
                all_docs = []
                for ids_batch in index.list(namespace="default"):
                    fetched = index.fetch(ids=list(ids_batch), namespace="default")
                    for vec_id, vec_data in fetched.vectors.items():
                        meta = vec_data.metadata or {}
                        all_docs.append({
                            "id": vec_id,
                            "text": meta.get("text", ""),
                            "metadata": meta,
                        })
                load_bm25_corpus(all_docs)
                save_corpus_cache(all_docs, total)
                print(f"[startup] BM25 index loaded and cached ({len(all_docs)} documents)")
        else:
            print("[startup] Pinecone index is empty - run ingestion first")
    except Exception as e:
        print(f"[startup] Could not load BM25 index: {e}")

    yield


app = FastAPI(title="Acme Chatbot", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from app.chat.router import router as chat_router  # noqa: E402
app.include_router(chat_router)

# Serve widget static files
WIDGET_DIR = Path(__file__).parent.parent.parent / "widget"

if WIDGET_DIR.exists():
    app.mount("/widget", StaticFiles(directory=str(WIDGET_DIR)), name="widget")

    @app.get("/")
    async def serve_index():
        return FileResponse(str(WIDGET_DIR / "index.html"))


@app.get("/health")
async def health():
    return {"status": "ok"}
