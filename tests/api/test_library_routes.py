import pytest

import app.api.api as library_api
from app.schemas.books import AggregatedBooksResponse, BookPreviewScheme


def test_healthcheck_returns_ok(client) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_home_books_returns_stubbed_response(
    client,
    monkeypatch: pytest.MonkeyPatch,
    sample_book_preview: BookPreviewScheme,
) -> None:
    async def fake_search_books(
        self,
        query: str,
        limit: int,
    ) -> AggregatedBooksResponse:
        assert query == "python"
        assert limit == 5
        return AggregatedBooksResponse(
            query=query,
            total=1,
            sources={"google_books": 1},
            items=[sample_book_preview],
        )

    monkeypatch.setattr(library_api.ExternalBookService, "search_books", fake_search_books)

    response = client.get("/api/home/books", params={"query": "python", "limit": 5})

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["sources"] == {"google_books": 1}


def test_home_books_validates_query_params(client) -> None:
    response = client.get("/api/home/books", params={"query": "", "limit": 0})

    assert response.status_code == 422
