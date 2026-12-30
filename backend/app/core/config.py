"""Application settings, loaded from environment variables / .env.

Every secret and every tunable lives here so nothing is hard-coded elsewhere.
"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- App ---
    app_name: str = "Inkling"
    environment: str = "development"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:3000"

    # --- Database ---
    # Postgres in docker-compose; SQLite works for quick local runs and tests.
    database_url: str = "postgresql+psycopg2://campuspulse:campuspulse@localhost:5432/campuspulse"

    # --- Scheduler ---
    enable_scheduler: bool = True
    fetch_interval_hours: int = 6

    # --- LLM (any OpenAI-compatible chat API: OpenAI, Groq, Gemini, OpenRouter, Ollama...) ---
    # Leave LLM_API_KEY empty to run in "offline" mode (extractive summaries, heuristic scores).
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: int = 60

    # --- Embeddings ---
    # "fastembed" = free local semantic model (default), "openai" = OpenAI-compatible API,
    # "hash" = tiny keyword-hash embedder (no downloads; weakest).
    embedding_provider: str = "fastembed"
    embedding_api_key: str = ""
    embedding_base_url: str = "https://api.openai.com/v1"
    embedding_model: str = "text-embedding-3-small"
    embedding_dim: int = 384

    # --- News engine tuning ---
    dedup_threshold: float = 0.85        # cosine similarity above this = same story (semantic models)
    dedup_threshold_hash: float = 0.55   # same idea for the hash embedder, whose scores run lower
    dedup_window_hours: int = 72         # only compare against recent items
    summarize_top_n: int = 30            # cost control: only summarize the top N per run
    relevance_top_n: int = 60            # only LLM-score relevance for the top N candidates
    digest_size: int = 7
    digest_window_hours: int = 36

    # Ranking weights (sum to 1.0)
    w_engagement: float = 0.30
    w_recency: float = 0.25
    w_credibility: float = 0.15
    w_relevance: float = 0.30
    recency_half_life_hours: float = 24.0

    # --- Reddit (optional; falls back to public RSS feeds when empty) ---
    reddit_client_id: str = ""
    reddit_client_secret: str = ""
    reddit_user_agent: str = "Inkling/0.1 (student news digest)"

    # --- GitHub (optional token raises the search API rate limit) ---
    github_token: str = ""

    # --- Shared secrets (replaced by JWT admin auth in Phase 2) ---
    bot_api_token: str = "change-me-bot"      # Telegram bot -> backend
    admin_token: str = "change-me-admin"      # manual pipeline trigger

    # --- Pilot college ---
    pilot_college_name: str = "Amrita Vishwa Vidyapeetham"
    # Student emails must end with one of these (comma-separated). Edit per college.
    pilot_student_email_domains: str = "students.amrita.edu"

    # --- Auth ---
    jwt_secret: str = "dev-only-change-me-to-a-long-random-string"
    jwt_expiry_days: int = 30
    otp_ttl_minutes: int = 10
    otp_max_attempts: int = 5
    otp_resend_seconds: int = 60

    # --- Email (SMTP). Empty host = dev mode: OTPs are logged, not sent. ---
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "Inkling <no-reply@inkling.local>"

    # --- Personalisation ---
    timezone: str = "Asia/Kolkata"
    interest_boost: float = 12.0          # rank points added for a story in one of your interests
    company_boost: float = 15.0           # rank points added for a story about a company you follow
    max_per_category_in_digest: int = 3   # keep the digest varied
    learn_cards_for_top_n: int = 10       # pre-generate learn cards for the top N each run
    verify_resource_links: bool = True    # HTTP-check LLM-suggested resource links before showing them

    # --- Ask Community ---
    similar_threshold: float = 0.80        # "has this been asked?" (semantic embeddings)
    similar_threshold_hash: float = 0.22   # same, for the hash embedder
    rag_min_similarity: float = 0.60       # answers below this aren't used for AI search
    rag_min_similarity_hash: float = 0.10
    auto_hide_reports: int = 3             # distinct reports that hide a post until an admin reviews it

    @property
    def email_dev_mode(self) -> bool:
        return not self.smtp_host and self.environment == "development"

    @property
    def llm_enabled(self) -> bool:
        return bool(self.llm_api_key)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
