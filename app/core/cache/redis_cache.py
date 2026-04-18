import logging

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import settings

logger = logging.getLogger(__name__)


class RedisCache:
    def __init__(self, url: str, default_ttl_seconds: int, prefix: str) -> None:
        self._url = url
        self._default_ttl_seconds = default_ttl_seconds
        self._prefix = prefix

    def _build_key(self, key: str) -> str:
        return f"{self._prefix}:{key}"

    async def get(self, key: str) -> str | None:
        client = Redis.from_url(self._url, decode_responses=True)
        try:
            return await client.get(self._build_key(key))
        except RedisError as exc:
            logger.warning("Redis cache read failed for %s: %s", key, exc)
            return None
        finally:
            await client.aclose()

    async def set(
        self,
        key: str,
        value: str,
        ttl_seconds: int | None = None,
    ) -> None:
        client = Redis.from_url(self._url, decode_responses=True)
        try:
            await client.set(
                self._build_key(key),
                value,
                ex=ttl_seconds or self._default_ttl_seconds,
            )
        except RedisError as exc:
            logger.warning("Redis cache write failed for %s: %s", key, exc)
        finally:
            await client.aclose()


redis_cache = RedisCache(
    url=settings.REDIS_URL,
    default_ttl_seconds=settings.EXTERNAL_BOOKS_CACHE_TTL_SECONDS,
    prefix="external_books",
)
