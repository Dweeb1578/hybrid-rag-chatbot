from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    groq_api_key: str = "placeholder"
    groq_model: str = "openai/gpt-oss-120b"
    pinecone_api_key: str = "placeholder"
    pinecone_index_name: str = "support-chatbot"
    redis_url: str = "redis://localhost:6379/0"
    hubspot_meeting_link: str = "https://meetings.hubspot.com/acme"

    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    cache_similarity_threshold: float = 0.92
    cache_ttl_seconds: int = 3600
    retrieval_confidence_threshold: float = 0.015
    retrieval_top_k: int = 5
    rerank_top_n: int = 3

    session_ttl_seconds: int = 1800
    max_response_tokens: int = 300
    max_hyperlinks_per_response: int = 4

    cors_origins: list[str] = ["http://localhost:8000", "https://example.com"]

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
