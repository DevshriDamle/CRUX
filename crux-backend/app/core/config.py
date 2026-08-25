"""
CRUX — Application Configuration.

Every setting is loaded from environment variables / the .env file. Defaults are
development-friendly; the production validator refuses to start the app with
insecure defaults once APP_ENV=production.
"""
from functools import lru_cache
from typing import Annotated, List, Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

INSECURE_SECRETS = {
    "change-me-in-production",
    "change-me-to-a-long-random-secret-key-in-production",
}

# libpq understands these; asyncpg does not, and passes them straight through to
# `connect()` where they blow up. Managed Postgres URLs are full of them.
_LIBPQ_ONLY_PARAMS = {
    "channel_binding",
    "pgbouncer",
    "sslrootcert",
    "sslcert",
    "sslkey",
    "sslcrl",
    "target_session_attrs",
    "options",
}


# NoDecode stops pydantic-settings from JSON-parsing these before our own
# validator runs, so both `a,b` and `["a","b"]` are accepted in .env.
CsvList = Annotated[List[str], NoDecode]


def _split_csv(value: object) -> object:
    """Accept both `a,b` and `["a","b"]` for list-valued env vars."""
    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            return []
        if raw.startswith("["):
            import json

            try:
                return json.loads(raw)
            except ValueError:
                pass
        return [item.strip() for item in raw.split(",") if item.strip()]
    return value


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # -- App ---------------------------------------------------
    APP_NAME: str = "CRUX"
    APP_ENV: Literal["development", "staging", "production", "test"] = "development"
    DEBUG: bool = True
    SECRET_KEY: str = "change-me-in-production"
    ALLOWED_ORIGINS: CsvList = ["http://localhost:3000"]
    ALLOWED_HOSTS: CsvList = ["*"]
    ENABLE_DOCS: bool = True
    LOG_LEVEL: str = "INFO"

    # -- Database ----------------------------------------------
    DATABASE_URL: str = "postgresql+asyncpg://crux:crux_password@localhost:5432/crux_db"
    DATABASE_POOL_SIZE: int = 10
    DATABASE_MAX_OVERFLOW: int = 20
    DATABASE_ECHO: bool = False
    # Serverless / transaction-pooled Postgres (pgbouncer, Neon `-pooler`,
    # Supabase pooler) cannot use prepared-statement caching. Auto-detected from
    # the host name; set true explicitly for a pooler the host hints miss.
    DATABASE_POOLED: bool = False
    # Create tables on boot. Convenient in dev; production should use Alembic.
    AUTO_CREATE_TABLES: bool = True

    # -- Redis (optional - rate limiting across replicas) -------
    REDIS_URL: str = ""

    # -- JWT ---------------------------------------------------
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # -- Google OAuth ------------------------------------------
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:3000/auth/callback"
    GOOGLE_AUTH_URL: str = "https://accounts.google.com/o/oauth2/v2/auth"
    GOOGLE_TOKEN_URL: str = "https://oauth2.googleapis.com/token"
    GOOGLE_USERINFO_URL: str = "https://www.googleapis.com/oauth2/v3/userinfo"

    # -- Storage -----------------------------------------------
    STORAGE_PROVIDER: Literal["s3", "r2", "local"] = "local"
    AWS_ACCESS_KEY_ID: str = ""
    AWS_SECRET_ACCESS_KEY: str = ""
    AWS_REGION: str = "ap-south-1"
    AWS_ENDPOINT_URL: str = ""          # set for Cloudflare R2 / MinIO
    S3_BUCKET_NAME: str = "crux-uploads"
    S3_CDN_BASE_URL: str = ""
    LOCAL_UPLOAD_DIR: str = "uploads"

    # -- Email -------------------------------------------------
    EMAIL_ENABLED: bool = True
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_STARTTLS: bool = True
    FROM_EMAIL: str = "noreply@crux.app"
    FROM_NAME: str = "CRUX"

    # -- AI Matching -------------------------------------------
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    EMBEDDING_DIM: int = 384
    MATCH_CACHE_TTL_HOURS: int = 24
    TOP_K_MATCHES: int = 20
    # When false CRUX never loads sentence-transformers and uses the
    # deterministic hashing encoder instead (no torch download required).
    ENABLE_SEMANTIC_EMBEDDINGS: bool = True
    ENABLE_SCHEDULER: bool = True

    # -- Rate Limiting -----------------------------------------
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_PER_MINUTE: int = 120
    AUTH_RATE_LIMIT_PER_MINUTE: int = 10
    WRITE_RATE_LIMIT_PER_MINUTE: int = 40

    # -- Frontend ----------------------------------------------
    FRONTEND_URL: str = "http://localhost:3000"

    # -- File Upload -------------------------------------------
    MAX_UPLOAD_SIZE_MB: int = 25
    MAX_AVATAR_SIZE_MB: int = 5
    ALLOWED_IMAGE_TYPES: CsvList = ["image/jpeg", "image/png", "image/webp", "image/gif"]
    ALLOWED_FILE_TYPES: CsvList = [
        "application/pdf", "text/plain", "text/markdown", "text/csv",
        "application/zip", "application/x-zip-compressed",
        "application/json",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "image/jpeg", "image/png", "image/webp", "image/gif",
    ]

    # -- Bootstrap ---------------------------------------------
    # Comma-separated emails promoted to `admin` on startup.
    ADMIN_EMAILS: CsvList = []
    SEED_LOOKUPS_ON_STARTUP: bool = True

    # -- Validators --------------------------------------------
    _split = field_validator(
        "ALLOWED_ORIGINS", "ALLOWED_HOSTS", "ALLOWED_IMAGE_TYPES",
        "ALLOWED_FILE_TYPES", "ADMIN_EMAILS",
        mode="before",
    )(_split_csv)

    @field_validator("ADMIN_EMAILS", mode="after")
    @classmethod
    def _lower_admin_emails(cls, v: List[str]) -> List[str]:
        return [e.strip().lower() for e in v if e.strip()]

    @field_validator("DATABASE_URL", mode="after")
    @classmethod
    def _require_async_driver(cls, v: str) -> str:
        """
        Normalise the connection strings managed Postgres hosts hand out.

        Two fixes, both needed before the app can talk to Neon / Supabase /
        Render / Fly:

        1. The scheme is `postgres://` or `postgresql://`; SQLAlchemy needs the
           explicit async driver `postgresql+asyncpg://`.
        2. The query string carries libpq-only parameters — `sslmode`,
           `channel_binding`, `sslrootcert` — which asyncpg does not accept and
           which raise `TypeError: connect() got an unexpected keyword argument
           'sslmode'` on the first connection. They are stripped, and an
           equivalent `ssl=` argument asyncpg *does* understand is put back
           whenever the original asked for TLS.
        """
        if v.startswith("postgres://"):
            v = v.replace("postgres://", "postgresql+asyncpg://", 1)
        elif v.startswith("postgresql://"):
            v = v.replace("postgresql://", "postgresql+asyncpg://", 1)

        if "+asyncpg" not in v or "?" not in v:
            return v

        base, _, query = v.partition("?")
        keep: List[str] = []
        ssl_required = False

        for param in query.split("&"):
            if not param:
                continue
            key, _, value = param.partition("=")
            key_lc = key.lower()

            if key_lc == "sslmode":
                # disable/allow/prefer → no TLS demand; require and stricter → TLS.
                ssl_required = value.lower() not in ("disable", "allow", "prefer")
            elif key_lc in _LIBPQ_ONLY_PARAMS:
                continue  # asyncpg has no equivalent; drop it
            else:
                keep.append(param)

        if ssl_required and not any(p.lower().startswith("ssl=") for p in keep):
            keep.append("ssl=require")

        return f"{base}?{'&'.join(keep)}" if keep else base

    @model_validator(mode="after")
    def _validate_production(self) -> "Settings":
        if self.APP_ENV != "production":
            return self
        problems: List[str] = []
        if self.SECRET_KEY in INSECURE_SECRETS or len(self.SECRET_KEY) < 32:
            problems.append("SECRET_KEY must be a unique value of at least 32 characters")
        if self.DEBUG:
            problems.append("DEBUG must be false")
        if "*" in self.ALLOWED_ORIGINS:
            problems.append("ALLOWED_ORIGINS must not be a wildcard (credentials are allowed)")
        if "*" in self.ALLOWED_HOSTS:
            problems.append("ALLOWED_HOSTS must list the real hostnames")
        if problems:
            raise ValueError(
                "Refusing to start in production with insecure configuration:\n  - "
                + "\n  - ".join(problems)
            )
        return self

    # -- Derived helpers ---------------------------------------
    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def max_avatar_bytes(self) -> int:
        return self.MAX_AVATAR_SIZE_MB * 1024 * 1024

    @property
    def storage_base_url(self) -> str:
        if self.STORAGE_PROVIDER == "local":
            return "/uploads"
        if self.S3_CDN_BASE_URL:
            return self.S3_CDN_BASE_URL.rstrip("/")
        if self.AWS_ENDPOINT_URL:
            return f"{self.AWS_ENDPOINT_URL.rstrip('/')}/{self.S3_BUCKET_NAME}"
        return f"https://{self.S3_BUCKET_NAME}.s3.{self.AWS_REGION}.amazonaws.com"

    @property
    def email_configured(self) -> bool:
        return bool(self.EMAIL_ENABLED and self.SMTP_HOST and self.SMTP_USER)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
