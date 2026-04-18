import asyncio

import pytest

import app.service.books.external as external_module
from app.schemas.books import AggregatedBooksResponse, BookPreviewScheme
from app.service.books.external import ExternalBookService


def test_search_books_returns_cached_response_without_fetching(
    monkeypatch: pytest.MonkeyPatch,
    sample_book_preview: BookPreviewScheme,
) -> None:
    cached_response = AggregatedBooksResponse(
        query="python",
        total=1,
        sources={"google_books": 1},
        items=[sample_book_preview],
    )

    async def fake_get(_key: str) -> str | None:
        return cached_response.model_dump_json()

    async def unexpected_search(
        self,
        query: str,
        limit: int,
    ) -> tuple[list[BookPreviewScheme], bool]:
        raise AssertionError(f"_search_google_books should not be called for {query=} {limit=}")

    async def fake_set(_key: str, _value: str, ttl_seconds: int | None = None) -> None:
        return None

    monkeypatch.setattr(external_module.redis_cache, "get", fake_get)
    monkeypatch.setattr(external_module.redis_cache, "set", fake_set)
    monkeypatch.setattr(ExternalBookService, "_search_google_books", unexpected_search)

    result = asyncio.run(ExternalBookService().search_books(query="python", limit=10))

    assert result == cached_response


def test_search_books_caches_successful_google_books_response(
    monkeypatch: pytest.MonkeyPatch,
    sample_book_preview: BookPreviewScheme,
) -> None:
    cache_writes: list[tuple[str, str, int | None]] = []

    async def fake_get(_key: str) -> str | None:
        return None

    async def fake_set(key: str, value: str, ttl_seconds: int | None = None) -> None:
        cache_writes.append((key, value, ttl_seconds))

    async def fake_search(
        self,
        query: str,
        limit: int,
    ) -> tuple[list[BookPreviewScheme], bool]:
        assert query == "python"
        assert limit == 10
        return [sample_book_preview], True

    monkeypatch.setattr(external_module.redis_cache, "get", fake_get)
    monkeypatch.setattr(external_module.redis_cache, "set", fake_set)
    monkeypatch.setattr(ExternalBookService, "_search_google_books", fake_search)

    result = asyncio.run(ExternalBookService().search_books(query="python", limit=10))

    assert result.total == 1
    assert result.sources == {"google_books": 1}
    assert len(cache_writes) == 2
    assert cache_writes[0][2] is None
    assert cache_writes[1][2] == external_module.settings.EXTERNAL_BOOKS_STALE_CACHE_TTL_SECONDS


def test_search_books_returns_stale_cache_when_google_books_fails(
    monkeypatch: pytest.MonkeyPatch,
    sample_book_preview: BookPreviewScheme,
) -> None:
    stale_response = AggregatedBooksResponse(
        query="python",
        total=1,
        sources={"google_books": 1},
        items=[sample_book_preview],
    )

    async def fake_get(key: str) -> str | None:
        if key.endswith(":stale"):
            return stale_response.model_dump_json()
        return None

    async def fake_set(_key: str, _value: str, ttl_seconds: int | None = None) -> None:
        return None

    async def failed_search(
        self,
        query: str,
        limit: int,
    ) -> tuple[list[BookPreviewScheme], bool]:
        assert query == "python"
        assert limit == 10
        return [], False

    monkeypatch.setattr(external_module.redis_cache, "get", fake_get)
    monkeypatch.setattr(external_module.redis_cache, "set", fake_set)
    monkeypatch.setattr(ExternalBookService, "_search_google_books", failed_search)

    result = asyncio.run(ExternalBookService().search_books(query="python", limit=10))

    assert result == stale_response


def test_search_books_does_not_cache_empty_response_when_provider_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cache_writes: list[tuple[str, str, int | None]] = []

    async def fake_get(_key: str) -> str | None:
        return None

    async def fake_set(key: str, value: str, ttl_seconds: int | None = None) -> None:
        cache_writes.append((key, value, ttl_seconds))

    async def failed_search(
        self,
        query: str,
        limit: int,
    ) -> tuple[list[BookPreviewScheme], bool]:
        assert query == "python"
        assert limit == 10
        return [], False

    monkeypatch.setattr(external_module.redis_cache, "get", fake_get)
    monkeypatch.setattr(external_module.redis_cache, "set", fake_set)
    monkeypatch.setattr(ExternalBookService, "_search_google_books", failed_search)

    result = asyncio.run(ExternalBookService().search_books(query="python", limit=10))

    assert result.total == 0
    assert result.sources == {"google_books": 0}
    assert cache_writes == []
