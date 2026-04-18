import sys
from functools import lru_cache

from fastapi.templating import Jinja2Templates
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_ENV_FILE = ".env"
TEST_ENV_FILE = ".env.test"


def _get_env_file() -> str:
    if any("pytest" in arg for arg in sys.argv):
        return TEST_ENV_FILE
    return DEFAULT_ENV_FILE


def _build_postgres_url(
    *,
    driver: str,
    user: str,
    password: str,
    host: str,
    port: int,
    database: str,
) -> str:
    return f"postgresql+{driver}://{user}:{password}@{host}:{port}/{database}"


class Settings(BaseSettings):
    APP_NAME: str
    APP_BASE_URL: str

    FAST_API_DEBUG: bool
    ENGINE_DEBUG: bool
    DB_AUTO_CREATE: bool

    DB_USER: str
    DB_NAME: str
    DB_PASS: str
    DB_HOST: str
    DB_PORT: int
    DB_POSTGRES: str

    SECRET_KEY_FOR_JWT_AUTH: str
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int

    EMAIL_VERIFICATION_SECRET: str
    EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS: int
    SMTP_HOST: str
    SMTP_PORT: int
    SMTP_USER: str
    SMTP_PASSWORD: str
    SMTP_FROM: str

    SSL_CERT_PATH: str

    GOOGLE_BOOKS_API_BASE: str
    EXTERNAL_HTTP_TIMEOUT_SECONDS: float
    EXTERNAL_BOOKS_CACHE_TTL_SECONDS: int = 300
    EXTERNAL_BOOKS_STALE_CACHE_TTL_SECONDS: int = 3600
    EXTERNAL_HTTP_CONNECT_TIMEOUT_SECONDS: float = 5.0
    EXTERNAL_HTTP_READ_TIMEOUT_SECONDS: float = 15.0
    EXTERNAL_HTTP_MAX_RETRIES: int = 3
    EXTERNAL_HTTP_RETRY_BACKOFF_SECONDS: float = 0.75
    HOME_PAGE_DEFAULT_QUERY: str
    HOME_PAGE_DEFAULT_LIMIT: int

    REDIS_URL: str
    CELERY_BROKER_URL: str
    CELERY_RESULT_BACKEND: str
    CELERY_TASK_ALWAYS_EAGER: bool

    model_config = SettingsConfigDict(
        env_file=_get_env_file(),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def DATABASE_URL(self) -> str:
        return _build_postgres_url(
            driver="psycopg2",
            user=self.DB_USER,
            password=self.DB_PASS,
            host=self.DB_HOST,
            port=self.DB_PORT,
            database=self.DB_NAME,
        )

    @property
    def DATABASE_URL_psycopg(self) -> str:
        return self.DATABASE_URL

    @property
    def DATABASE_URL_asyncpg(self) -> str:
        return _build_postgres_url(
            driver="asyncpg",
            user=self.DB_USER,
            password=self.DB_PASS,
            host=self.DB_HOST,
            port=self.DB_PORT,
            database=self.DB_NAME,
        )

    @property
    def admin_database_url(self) -> str:
        return _build_postgres_url(
            driver="psycopg2",
            user=self.DB_USER,
            password=self.DB_PASS,
            host=self.DB_HOST,
            port=self.DB_PORT,
            database=self.DB_POSTGRES,
        )

    @property
    def engine_options(self) -> dict[str, bool | int]:
        return {"echo": self.ENGINE_DEBUG}


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]


settings = get_settings()
templates = Jinja2Templates(directory="app/templates")
