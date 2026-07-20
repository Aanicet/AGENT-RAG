from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
BASE_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_name: str = "Ceiba RAG Agent"
    app_env: str = "development"
    debug: bool = True
    secret_key: str = "insecure-dev-secret-key"

    # Database
    database_url: str = "postgresql+psycopg2://rag_user:rag_password@localhost:5432/rag_db"

    # JWT
    jwt_secret_key: str = "insecure-dev-jwt-secret"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    # Anthropic Claude
    anthropic_api_key: str = ""

    # Groq
    groq_api_key: str = ""

    default_llm_model: str = "llama-3.3-70b-versatile"
    default_llm_effort: str = "medium"

    # ChromaDB
    # "persistent" (default, embedded — fine for a single-process dev setup)
    # or "http" (points at a standalone Chroma server — required once more
    # than one backend/worker process writes to the same collection, e.g.
    # in the production docker-compose stack).
    chroma_mode: str = "persistent"
    chroma_persist_dir: str = str(BASE_DIR / "storage" / "chroma")
    chroma_collection_name: str = "documents"
    chroma_host: str = "chromadb"
    chroma_port: int = 8000

    # Embeddings
    embedding_model: str = "paraphrase-multilingual-MiniLM-L12-v2"

    # OCR (scanned PDFs). Falls back to "eng" if the requested tessdata
    # language packs aren't installed on the host.
    ocr_languages: str = "fra+eng"
    ocr_dpi: int = 300

    # Storage
    upload_dir: str = str(BASE_DIR / "storage" / "uploads")
    max_upload_size_mb: int = 100

    # Redis / Celery
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # CORS
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:8501"])

    # Logging
    log_level: str = "INFO"
    log_dir: str = str(BASE_DIR / "logs")

    # RAG tuning
    chunk_size: int = 1000
    chunk_overlap: int = 150
    default_top_k: int = 5
    max_context_chars: int = 12000

    # Supported model aliases exposed to the UI
    available_models: list[str] = Field(
        default_factory=lambda: [
            "llama-3.3-70b-versatile",
            "openai/gpt-oss-120b",
            "moonshotai/kimi-k2-instruct",
            "claude-opus-4-8",
            "claude-sonnet-5",
            "claude-haiku-4-5",
        ]
    )


settings = Settings()

Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
Path(settings.chroma_persist_dir).mkdir(parents=True, exist_ok=True)
Path(settings.log_dir).mkdir(parents=True, exist_ok=True)
