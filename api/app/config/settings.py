# api/app/config/settings.py

"""Single source of truth for env vars. SHS_ prefix. No os.getenv in app code (scripts excepted)."""

from typing import Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Loaded from SHS_-prefixed environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="SHS_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    # ── Core ─────────────────────────────────────────────────────────────

    DEBUG: bool = Field(default=False)
    ENV: str = Field(default="development")
    PORT: int = Field(default=8000)
    RUNNING_IN_DOCKER: bool = Field(default=False)

    # ── Database ─────────────────────────────────────────────────────────

    DATABASE_URL: str = Field(description="Postgres connection URL. Required.")
    # Restricted-role URL for request serving (shs_app). Falls back to
    # DATABASE_URL when unset; bootstrap/Alembic/seeding always use DATABASE_URL.
    DATABASE_APP_URL: Optional[str] = Field(default=None)
    DB_POOL_SIZE: int = Field(default=20)
    DB_MAX_OVERFLOW: int = Field(default=30)
    DB_POOL_TIMEOUT: int = Field(default=10)
    DB_POOL_RECYCLE: int = Field(default=1800)
    TEST_DATABASE_URL: Optional[str] = Field(default=None)
    # Max concurrent top-level result-processing sessions (pool-exhaustion guard).
    RESULT_PROCESSING_CONCURRENCY: int = Field(default=8, ge=1)

    # ── Security ─────────────────────────────────────────────────────────

    CREDENTIAL_ENCRYPTION_KEY: Optional[str] = Field(default=None)
    JWT_SECRET_KEY: str = Field(description="JWT signing secret. Required.")
    WORKER_SHARED_SECRET: str = Field(
        description="Shared secret for worker authentication. Required."
    )
    ALLOW_WORKER_VERSION_MISMATCH: bool = Field(
        default=False,
        description="Accept workers whose studio-workers version differs from this API's; logs a warning instead of refusing registration.",
    )

    # ── Auth Tokens ──────────────────────────────────────────────────────

    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=7)
    WEBHOOK_TOKEN_EXPIRE_HOURS: int = Field(default=24)
    WORKER_TOKEN_EXPIRE_MINUTES: int = Field(default=5)

    # ── Server ───────────────────────────────────────────────────────────

    API_BASE_URL: str = Field(default="")
    # Externally-facing API origin (env: SHS_PUBLIC_API_URL, shared with the
    # browser bundle). Read via external_api_base, never directly.
    PUBLIC_API_URL: str = Field(default="")
    SIGNED_URL_TTL_SECONDS: int = Field(default=3600)
    CORS_ORIGINS: str = Field(
        description="Comma-separated list of allowed CORS origins. Required."
    )
    FRONTEND_URL: str = Field(default="")
    STORAGE_BACKEND: str = Field(default="local")
    WORKSPACE_ROOT: Optional[str] = Field(default=None)
    # Largest request body the API accepts, in megabytes.
    MAX_UPLOAD_SIZE_MB: int = Field(default=1024, ge=1)
    # Size of each part of an upload sent in parts, in megabytes.
    UPLOAD_PART_SIZE_MB: int = Field(default=50, ge=1)
    # Hours an unfinished upload in parts is kept after its last part.
    UPLOAD_SESSION_TTL_HOURS: int = Field(default=24, ge=1)

    # ── Logging ──────────────────────────────────────────────────────────

    API_SERVICE_NAME: str = Field(default="api")
    ENABLE_ACCESS_LOGS: bool = Field(default=False)
    LOG_COLORS: bool = Field(default=True)
    LOG_FORMAT: str = Field(default="rich")
    LOG_LEVEL: str = Field(default="INFO")
    SUPPRESS_ACCESS_LOG_SUCCESS: bool = Field(default=True)
    SUPPRESS_WEBSOCKET_LOGS: bool = Field(default=True)
    SUPPRESS_WORKER_POLLING_LOGS: bool = Field(default=True)
    UVICORN_ERROR_LOG_LEVEL: str = Field(default="ERROR")
    UVICORN_LOG_LEVEL: str = Field(default="INFO")

    # ── HTTP Timeouts (seconds) ──────────────────────────────────────────

    ADAPTER_CLIENT_TIMEOUT: float = Field(default=60.0)
    ADAPTER_CREDENTIAL_VALIDATION_TIMEOUT: float = Field(default=10.0)
    ADAPTER_POLL_REQUEST_TIMEOUT: float = Field(default=30.0)
    MARKETPLACE_CATALOG_TIMEOUT: float = Field(default=10.0)
    MARKETPLACE_DOWNLOAD_TIMEOUT: float = Field(default=30.0)
    PACKAGE_DOWNLOAD_TIMEOUT: float = Field(default=60.0)
    WEBHOOK_TIMEOUT: float = Field(default=30.0)

    # ── Adapter Polling ──────────────────────────────────────────────────

    ADAPTER_DEFAULT_MAX_ATTEMPTS: int = Field(default=60)
    ADAPTER_DEFAULT_POLL_INTERVAL: float = Field(default=10.0)
    ADAPTER_DEFAULT_TOTAL_TIMEOUT: float = Field(default=600.0)
    BASE_ADAPTER_INITIAL_DELAY: float = Field(default=2.0)
    BASE_ADAPTER_MAX_POLL_ATTEMPTS: int = Field(default=15)
    BASE_ADAPTER_POLL_INTERVAL: float = Field(default=2.0)

    # ── Worker Management ────────────────────────────────────────────────

    WARN_NO_WORKERS: bool = Field(default=True)
    WORKER_CLEANUP_RETENTION_MINUTES: int = Field(default=30)
    WORKER_HEARTBEAT_TIMEOUT_MINUTES: int = Field(default=3)

    # WAITING_FOR_WEBHOOK notify window - default grace period before a parked
    # WFW step fires its once-per-step "still awaiting provider callback"
    # notification. No timer ever fails the step (I-13); this only nudges the
    # operator. Per-provider override lives in the catalog
    # (client_metadata.webhook_completion.notify_minutes); a provider whose
    # generations finish fast can set a shorter window. 60 is conservative for
    # providers like Leonardo whose healthy renders run 15+ min.
    WEBHOOK_NOTIFY_MINUTES: int = Field(default=60)

    # Periodic cleanup interval - how often the in-process scheduler fires the
    # cleanup cycle (worker deregister + orphan requeue + webhook notify sweep +
    # dead-letter replay). Lower → faster detection, more DB chatter. Higher →
    # cheaper, longer operator wait before stuck instances surface.
    PERIODIC_CLEANUP_INTERVAL_SECONDS: int = Field(default=60)

    # How often the schedule-trigger tick checks for due RRULE workflows. 60s
    # means a scheduled run can lag up to a minute past its nominal time.
    SCHEDULE_TICK_INTERVAL_SECONDS: int = Field(default=60)

    # ── Pagination ───────────────────────────────────────────────────────

    API_PAGE_LIMIT_DEFAULT: int = Field(default=100)
    API_PAGE_LIMIT_MEDIUM: int = Field(default=50)
    API_PAGE_LIMIT_RESOURCE: int = Field(default=20)
    API_PAGE_LIMIT_SMALL: int = Field(default=25)
    API_PAGE_MAX: int = Field(default=100)

    # ── Billing & Org Defaults ───────────────────────────────────────────

    DEFAULT_TRIAL_DAYS: int = Field(default=14)
    PENDING_ORG_MAX_EXECUTIONS: int = Field(default=0)
    PENDING_ORG_MAX_STORAGE_MB: int = Field(default=50)
    PENDING_ORG_MAX_USERS: int = Field(default=1)

    # ── Grace Periods & Buffers ──────────────────────────────────────────

    GRACE_HOURS_STORAGE: int = Field(default=168)
    GRACE_HOURS_WORKFLOWS: int = Field(default=72)
    LIMIT_BUFFER_STORAGE_MB: int = Field(default=1024)
    LIMIT_BUFFER_USERS: int = Field(default=3)
    LIMIT_BUFFER_WORKFLOWS: int = Field(default=10)

    # ── Thumbnails ───────────────────────────────────────────────────────

    THUMBNAIL_MAX_SIZE: int = Field(default=256)
    THUMBNAIL_QUALITY: int = Field(default=85)

    # ── OAuth ────────────────────────────────────────────────────────────

    OAUTH_STATE_EXPIRY: int = Field(default=600)

    # ── Jobs ─────────────────────────────────────────────────────────────

    JOB_RETRY_LIMIT: int = Field(default=3)
    RESULT_CONSUMER_RETRY_PAUSE: int = Field(default=1)

    # ── Queue Defaults ───────────────────────────────────────────────────

    DEFAULT_FETCH_LIMIT: int = Field(default=1000)
    QUEUE_DEFAULT_MAX_CONCURRENCY: int = Field(default=10)
    QUEUE_DEFAULT_MAX_PENDING: int = Field(default=1000)
    QUEUE_DEFAULT_TIMEOUT: int = Field(default=3600)

    # ── Retry / Step Defaults ────────────────────────────────────────────

    DEFAULT_MAX_RETRIES: int = Field(default=3)
    DEFAULT_RETRY_DELAY_SECONDS: int = Field(default=60)
    STEP_DEFAULT_RETRY_COUNT: int = Field(default=0)
    STEP_DEFAULT_RETRY_DELAY: int = Field(default=60)

    # ── System Health ────────────────────────────────────────────────────

    LOG_TAIL_DEFAULT: int = Field(default=100)
    LOG_TAIL_MAX: int = Field(default=1000)
    SYSTEM_HEALTH_DEFAULT_PAGE: int = Field(default=10)
    SYSTEM_HEALTH_MAX_PAGE: int = Field(default=100)

    # ── Catalog & Marketplace ────────────────────────────────────────────

    CATALOG_CACHE_HOURS: int = Field(default=24)
    ALLOWED_QUEUES: str = Field(
        default="",
        description="Operator widening of the queue allowlist, comma-separated; unioned with the compiled defaults",
    )
    COMFYUI_DIRECTORY: str = Field(default="comfyui")
    COMMUNITY_SOURCE: str = Field(
        description="Community catalog source (dir name or URL). Required."
    )
    PLUS_SOURCE: str = Field(
        description="Plus catalog source (dir name or URL). Required."
    )
    PROMPTS_DIRECTORY: str = Field(default="prompts")
    PROVIDERS_DIRECTORY: str = Field(default="providers")
    WORKFLOWS_DIRECTORY: str = Field(default="workflows")

    # ── Admin Bootstrap ──────────────────────────────────────────────────

    ADMIN_EMAIL: str = Field(default="admin@example.com")
    ADMIN_PASSWORD: Optional[str] = Field(default=None)

    # ── Limits ───────────────────────────────────────────────────────────

    AVATAR_MAX_FILE_SIZE: int = Field(default=5 * 1024 * 1024)
    LIMIT_CRITICAL_THRESHOLD: float = Field(default=0.95)
    LIMIT_WARNING_THRESHOLD: float = Field(default=0.80)
    WEBHOOK_SECRET_LENGTH: int = Field(default=32)
    WEBHOOK_TOKEN_LENGTH: int = Field(default=24)

    # ── WebSocket ────────────────────────────────────────────────────────

    WS_IDLE_TIMEOUT_SECONDS: int = Field(default=300)
    WS_MAX_CONNECTIONS_PER_IP: int = Field(default=10)
    WS_MAX_TOTAL_CONNECTIONS: int = Field(default=1000)
    WS_MESSAGE_RATE_LIMIT: int = Field(default=30)
    WS_RATE_LIMIT_WINDOW_SECONDS: int = Field(default=60)
    # Per-connection broadcast send timeout. Half-open sockets (laptop sleep,
    # dropped TCP without FIN) accept bytes into the kernel send buffer until
    # it fills, then send_text parks waiting for ACKs that never arrive.
    # Without a bound, any caller awaiting the broadcast hangs indefinitely.
    WS_SEND_TIMEOUT_SECONDS: float = Field(default=2.0)

    # ── Maintenance ──────────────────────────────────────────────────────

    MAINTENANCE_MODE: bool = Field(default=False)

    # Billing: the operator's Stripe account. All three must be present before
    # billing can be switched on; nothing here is ever stored in the database.
    STRIPE_SECRET_KEY: Optional[str] = Field(default=None)
    STRIPE_WEBHOOK_SECRET: Optional[str] = Field(default=None)
    STRIPE_PUBLISHABLE_KEY: Optional[str] = Field(default=None)
    BILLING_RECONCILE_INTERVAL_SECONDS: int = Field(default=900, ge=60)

    # Email: how often the outbox is delivered. SMTP itself is set on the super-admin Email page.
    EMAIL_DELIVERY_INTERVAL_SECONDS: int = Field(default=30, ge=5)

    # ── Derived ──────────────────────────────────────────────────────────

    @property
    def stripe_configured(self) -> bool:
        """True when every Stripe setting is present."""
        return bool(
            self.STRIPE_SECRET_KEY and self.STRIPE_WEBHOOK_SECRET and self.STRIPE_PUBLISHABLE_KEY
        )

    @property
    def external_api_base(self) -> str:
        """Browser/provider-reachable base for links the API hands out
        (OAuth callbacks, webhook trigger URLs, signed asset URLs).
        SHS_PUBLIC_API_URL, falling back to legacy SHS_API_BASE_URL."""
        return self.PUBLIC_API_URL or self.API_BASE_URL

    # ── Validators ───────────────────────────────────────────────────────

    @field_validator("DATABASE_URL", "DATABASE_APP_URL", "TEST_DATABASE_URL")
    @classmethod
    def validate_database_url(cls, v: Optional[str]) -> Optional[str]:
        """Force asyncpg driver on Postgres URLs."""
        if v and "postgresql://" in v and "+asyncpg" not in v:
            return v.replace("postgresql://", "postgresql+asyncpg://")
        return v


from functools import lru_cache


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Build the singleton Settings on first call.

    Deferring the build to first call keeps `import app.config.settings`
    cheap - modules that only need a value (Database, etc.) read it
    inside functions; tooling that doesn't (Alembic env.py importing
    Base) never triggers full env validation.
    """
    return Settings()  # type: ignore[call-arg]  # pydantic-settings loads from env


def __getattr__(name: str):
    """Back-compat: `from app.config.settings import settings` still works.

    The first attribute access on the returned proxy triggers `get_settings()`.
    Modules that import the proxy but never read from it pay nothing.
    """
    if name == "settings":
        return get_settings()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
