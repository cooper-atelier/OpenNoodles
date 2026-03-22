import os

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Supabase
    supabase_url: str
    supabase_service_key: str

    # LLM
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_model: str = "gpt-4o"

    # Embedding (separate endpoint)
    embedding_base_url: str = "https://api.openai.com/v1"
    embedding_api_key: str = ""
    embedding_model: str = "text-embedding-3-small"
    embedding_dimension: int = 1024

    # Admin
    admin_email: str = ""

    # Retrieval
    retrieval_top_k: int = 10
    retrieval_threshold: float = 0.3

    # Hybrid search (vector + keyword)
    hybrid_search_enabled: bool = True
    rrf_k: int = 60
    bm25_weight: float = 1.0
    vector_weight: float = 1.0
    bm25_match_count: int = 20

    # Reranking
    rerank_enabled: bool = False
    rerank_model: str = ""
    rerank_top_k: int = 5

    # Chunking
    chunk_size: int = 256
    chunk_overlap: int = 25

    # Text-to-SQL
    text_to_sql_enabled: bool = True
    text_to_sql_max_rows: int = 50

    # Web search
    web_search_enabled: bool = True
    web_search_api_key: str = ""
    web_search_max_results: int = 5

    # Memory
    memory_window: int = 20

    # LangSmith
    langchain_tracing_v2: bool = True
    langchain_api_key: str = ""
    langchain_project: str = "opennoodles"

    # CORS
    frontend_url: str = "http://localhost:5173"

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()

# LangSmith reads config from env vars directly, not from Pydantic.
# Export them so @traceable picks them up.
os.environ.setdefault("LANGCHAIN_TRACING_V2", str(settings.langchain_tracing_v2).lower())
os.environ.setdefault("LANGCHAIN_API_KEY", settings.langchain_api_key)
os.environ.setdefault("LANGCHAIN_PROJECT", settings.langchain_project)
