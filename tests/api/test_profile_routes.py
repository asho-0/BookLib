from datetime import datetime, timezone

import app.api.profile as profile_api
from app.db.models import ReadingStatus
from app.schemas.books import BookshelfCollectionScheme, BookshelfEntryScheme
from app.service.books.bookshelf import InvalidStatusTransition


def test_profile_books_returns_collection(client, api_app) -> None:
    created_at = datetime.now(timezone.utc)

    class StubBookshelfService:
        def list_books(self, user_id: int) -> BookshelfCollectionScheme:
            assert user_id == 7
            return BookshelfCollectionScheme(
                read=[
                    BookshelfEntryScheme(
                        id=1,
                        source="google_books",
                        source_book_id="book-1",
                        title="Clean Architecture",
                        authors=["Robert C. Martin"],
                        description="Architecture guide.",
                        published_year=2017,
                        cover_url=None,
                        info_url=None,
                        status=ReadingStatus.READ,
                        created_at=created_at,
                        updated_at=created_at,
                    )
                ]
            )

    api_app.dependency_overrides[profile_api.get_current_user_id] = lambda: 7
    api_app.dependency_overrides[profile_api.get_bookshelf_service] = (
        lambda: StubBookshelfService()
    )

    response = client.get("/api/profile/books")

    assert response.status_code == 200
    payload = response.json()
    assert payload["read"][0]["source_book_id"] == "book-1"
    assert payload["want_to_read"] == []


def test_profile_save_book_maps_invalid_transition_to_409(client, api_app) -> None:
    class StubBookshelfService:
        def save_book(self, user_id: int, body) -> None:
            raise InvalidStatusTransition("Transition from 'want_to_read' to 'read' is not allowed")

    api_app.dependency_overrides[profile_api.get_current_user_id] = lambda: 11
    api_app.dependency_overrides[profile_api.get_bookshelf_service] = (
        lambda: StubBookshelfService()
    )

    response = client.post(
        "/api/profile/books",
        json={
            "source": "google_books",
            "source_book_id": "book-2",
            "title": "Test Driven Development",
            "authors": ["Kent Beck"],
            "description": "TDD by example.",
            "published_year": 2002,
            "cover_url": None,
            "info_url": None,
            "status": "read",
        },
    )

    assert response.status_code == 409
    assert "not allowed" in response.json()["detail"]
