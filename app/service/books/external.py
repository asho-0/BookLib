import asyncio
import hashlib
import logging
from typing import TypeAlias, cast

import httpx
from pydantic import ValidationError

from app.core.cache import redis_cache
from app.core.config import settings
from app.schemas.books import AggregatedBooksResponse, BookPreviewScheme

logger = logging.getLogger(__name__)

JSONPrimitive: TypeAlias = str | int | float | bool | None
JSONValue: TypeAlias = JSONPrimitive | list["JSONValue"] | dict[str, "JSONValue"]
JSONMapping: TypeAlias = dict[str, JSONValue]
RetryableParams: TypeAlias = dict[str, str | int]


class ExternalBookService:
    CACHE_KEY_VERSION = "v3"
    RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}

    async def search_books(
        self,
        query: str,
        limit: int,
    ) -> AggregatedBooksResponse:
        cache_key = self._build_cache_key(query, limit)
        stale_cache_key = self._build_stale_cache_key(cache_key)

        cached_response = await self._get_cached_response(cache_key)
        if cached_response is not None:
            logger.info("Books search cache hit for query='%s' limit=%s", query, limit)
            return cached_response

        google_books, google_books_successful = await self._search_google_books(query, limit)

        if not google_books_successful:
            stale_response = await self._get_cached_response(stale_cache_key)
            if stale_response is not None:
                logger.warning(
                    "Google Books request failed for query='%s' limit=%s; returning stale cache",
                    query,
                    limit,
                )
                return stale_response

        response = self._build_response(query=query, items=google_books)

        if google_books_successful:
            await self._cache_successful_response(
                cache_key=cache_key,
                stale_cache_key=stale_cache_key,
                response=response,
            )
        else:
            logger.warning(
                "Google Books request failed and no stale cache exists for query='%s' limit=%s; returning empty response without caching",
                query,
                limit,
            )

        return response

    async def _search_google_books(
        self,
        query: str,
        limit: int,
    ) -> tuple[list[BookPreviewScheme], bool]:
        params: RetryableParams = {
            "q": query,
            "maxResults": min(limit, 40),
            "printType": "books",
        }
        data, successful = await self._fetch_json(
            f"{settings.GOOGLE_BOOKS_API_BASE}/volumes",
            params=params,
            provider="google_books",
        )
        items = self._as_mapping_list(data.get("items"))
        results = [self._build_google_book(item) for item in items]
        return [item for item in results if item.source_book_id], successful

    async def _fetch_json(
        self,
        url: str,
        params: RetryableParams,
        provider: str,
    ) -> tuple[JSONMapping, bool]:
        timeout = self._build_timeout()
        headers = self._build_headers()

        for attempt in range(1, settings.EXTERNAL_HTTP_MAX_RETRIES + 1):
            try:
                async with httpx.AsyncClient(
                    timeout=timeout,
                    headers=headers,
                    follow_redirects=True,
                ) as client:
                    response = await client.get(url, params=params)
                    response.raise_for_status()
                    payload = response.json()
                    if isinstance(payload, dict):
                        return cast(JSONMapping, payload), True
            except httpx.HTTPStatusError as exc:
                status_code = exc.response.status_code
                self._log_retry_status_error(
                    provider=provider,
                    url=url,
                    attempt=attempt,
                    status_code=status_code,
                )
                if (
                    status_code not in self.RETRYABLE_STATUS_CODES
                    or attempt == settings.EXTERNAL_HTTP_MAX_RETRIES
                ):
                    break
            except (httpx.ConnectTimeout, httpx.ReadTimeout, httpx.ConnectError) as exc:
                self._log_retry_transport_error(
                    provider=provider,
                    url=url,
                    attempt=attempt,
                    exc=exc,
                )
                if attempt == settings.EXTERNAL_HTTP_MAX_RETRIES:
                    break
            except httpx.HTTPError as exc:
                self._log_retry_http_error(
                    provider=provider,
                    url=url,
                    attempt=attempt,
                    exc=exc,
                )
                break

            await asyncio.sleep(settings.EXTERNAL_HTTP_RETRY_BACKOFF_SECONDS * attempt)

        return {}, False

    async def _get_cached_response(
        self,
        cache_key: str,
    ) -> AggregatedBooksResponse | None:
        cached_payload = await redis_cache.get(cache_key)
        if cached_payload is None:
            return None

        try:
            return AggregatedBooksResponse.model_validate_json(cached_payload)
        except ValidationError as exc:
            logger.warning("Invalid cached response for %s: %s", cache_key, exc)
            return None

    async def _set_cached_response(
        self,
        cache_key: str,
        response: AggregatedBooksResponse,
        ttl_seconds: int | None = None,
    ) -> None:
        await redis_cache.set(
            cache_key,
            response.model_dump_json(),
            ttl_seconds=ttl_seconds,
        )

    async def _cache_successful_response(
        self,
        *,
        cache_key: str,
        stale_cache_key: str,
        response: AggregatedBooksResponse,
    ) -> None:
        await self._set_cached_response(cache_key, response)
        await self._set_cached_response(
            stale_cache_key,
            response,
            ttl_seconds=settings.EXTERNAL_BOOKS_STALE_CACHE_TTL_SECONDS,
        )

    def _build_response(
        self,
        *,
        query: str,
        items: list[BookPreviewScheme],
    ) -> AggregatedBooksResponse:
        merged = self._deduplicate(items)
        return AggregatedBooksResponse(
            query=query,
            total=len(merged),
            sources={"google_books": len(merged)},
            items=merged,
        )

    def _build_google_book(self, item: JSONMapping) -> BookPreviewScheme:
        volume_info = self._as_mapping(item.get("volumeInfo"))
        image_links = self._as_mapping(volume_info.get("imageLinks"))
        published_date = self._as_str(volume_info.get("publishedDate"))
        return BookPreviewScheme(
            source="google_books",
            source_book_id=self._as_str(item.get("id")) or "",
            title=self._as_str(volume_info.get("title")) or "Untitled",
            authors=self._as_string_list(volume_info.get("authors")),
            description=self._as_str(volume_info.get("description")),
            published_year=self._extract_year(published_date),
            cover_url=(
                self._as_str(image_links.get("thumbnail"))
                or self._as_str(image_links.get("smallThumbnail"))
            ),
            info_url=self._as_str(volume_info.get("infoLink")),
        )

    def _deduplicate(self, items: list[BookPreviewScheme]) -> list[BookPreviewScheme]:
        unique: dict[tuple[str, str, int | None], BookPreviewScheme] = {}
        for item in items:
            first_author = item.authors[0].casefold() if item.authors else ""
            key = (item.title.casefold(), first_author, item.published_year)
            unique.setdefault(key, item)
        return list(unique.values())

    def _extract_year(self, published_date: str | None) -> int | None:
        if not published_date:
            return None
        year_fragment = published_date[:4]
        return int(year_fragment) if year_fragment.isdigit() else None

    def _as_mapping(self, value: JSONValue | object) -> JSONMapping:
        if isinstance(value, dict):
            return cast(JSONMapping, value)
        return {}

    def _as_mapping_list(self, value: JSONValue | object) -> list[JSONMapping]:
        if not isinstance(value, list):
            return []
        return [cast(JSONMapping, item) for item in value if isinstance(item, dict)]

    def _as_str(self, value: JSONValue | object) -> str | None:
        if isinstance(value, str):
            return value
        return None

    def _as_string_list(self, value: JSONValue | object) -> list[str]:
        if not isinstance(value, list):
            return []
        return [item for item in value if isinstance(item, str)]

    def _build_cache_key(self, query: str, limit: int) -> str:
        normalized_query = " ".join(query.casefold().split())
        payload = f"{self.CACHE_KEY_VERSION}:{normalized_query}:{limit}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def _build_stale_cache_key(self, cache_key: str) -> str:
        return f"{cache_key}:stale"

    def _build_timeout(self) -> httpx.Timeout:
        return httpx.Timeout(
            timeout=settings.EXTERNAL_HTTP_TIMEOUT_SECONDS,
            connect=settings.EXTERNAL_HTTP_CONNECT_TIMEOUT_SECONDS,
            read=settings.EXTERNAL_HTTP_READ_TIMEOUT_SECONDS,
        )

    def _build_headers(self) -> dict[str, str]:
        return {
            "Accept": "application/json",
            "User-Agent": f"{settings.APP_NAME}/1.0 (+{settings.APP_BASE_URL})",
        }

    def _log_retry_status_error(
        self,
        *,
        provider: str,
        url: str,
        attempt: int,
        status_code: int,
    ) -> None:
        logger.warning(
            "External provider request failed for %s (%s) on attempt %s/%s: HTTPStatusError %s",
            provider,
            url,
            attempt,
            settings.EXTERNAL_HTTP_MAX_RETRIES,
            status_code,
        )

    def _log_retry_transport_error(
        self,
        *,
        provider: str,
        url: str,
        attempt: int,
        exc: Exception,
    ) -> None:
        logger.warning(
            "External provider request failed for %s (%s) on attempt %s/%s: %s: %s",
            provider,
            url,
            attempt,
            settings.EXTERNAL_HTTP_MAX_RETRIES,
            type(exc).__name__,
            exc,
        )

    def _log_retry_http_error(
        self,
        *,
        provider: str,
        url: str,
        attempt: int,
        exc: Exception,
    ) -> None:
        logger.warning(
            "External provider request failed for %s (%s) on attempt %s/%s: %s: %s",
            provider,
            url,
            attempt,
            settings.EXTERNAL_HTTP_MAX_RETRIES,
            type(exc).__name__,
            exc,
        )
