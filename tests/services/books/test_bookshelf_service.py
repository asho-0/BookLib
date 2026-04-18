from collections.abc import Callable

import pytest
from sqlalchemy.orm import Session

from app.db.models import ReadingStatus
from app.db.repository.bookshelf_repo import BookshelfRepository
from app.schemas.books import BookshelfUpsertScheme
from app.service.books.bookshelf import BookshelfService, InvalidStatusTransition


def test_save_book_creates_new_entry(
    db_session: Session,
    user_factory: Callable[..., object],
    sample_book_payload: BookshelfUpsertScheme,
) -> None:
    user = user_factory()
    repo = BookshelfRepository(db_session)
    service = BookshelfService(repo=repo)

    entry = service.save_book(user_id=user.id, payload=sample_book_payload)

    assert entry.id is not None
    assert entry.title == sample_book_payload.title
    assert entry.status == ReadingStatus.WANT_TO_READ


def test_save_book_updates_existing_entry_on_allowed_transition(
    db_session: Session,
    user_factory: Callable[..., object],
    bookshelf_entry_factory: Callable[..., object],
) -> None:
    user = user_factory()
    existing = bookshelf_entry_factory(
        user_id=user.id,
        source_book_id="book-42",
        status=ReadingStatus.WANT_TO_READ,
        title="Old title",
    )
    repo = BookshelfRepository(db_session)
    service = BookshelfService(repo=repo)

    payload = BookshelfUpsertScheme(
        source="google_books",
        source_book_id="book-42",
        title="New title",
        authors=["Kent Beck"],
        description="Updated description.",
        published_year=1999,
        cover_url="https://example.com/new-cover.jpg",
        info_url="https://example.com/new-info",
        status=ReadingStatus.READING,
    )

    updated = service.save_book(user_id=user.id, payload=payload)

    assert updated.id == existing.id
    assert updated.title == "New title"
    assert updated.status == ReadingStatus.READING


def test_save_book_rejects_invalid_transition(
    db_session: Session,
    user_factory: Callable[..., object],
    bookshelf_entry_factory: Callable[..., object],
) -> None:
    user = user_factory()
    bookshelf_entry_factory(
        user_id=user.id,
        source_book_id="book-77",
        status=ReadingStatus.WANT_TO_READ,
    )
    repo = BookshelfRepository(db_session)
    service = BookshelfService(repo=repo)

    payload = BookshelfUpsertScheme(
        source="google_books",
        source_book_id="book-77",
        title="Patterns of Enterprise Application Architecture",
        authors=["Martin Fowler"],
        description="A reference for enterprise systems.",
        published_year=2002,
        cover_url=None,
        info_url=None,
        status=ReadingStatus.READ,
    )

    with pytest.raises(InvalidStatusTransition):
        service.save_book(user_id=user.id, payload=payload)


def test_list_books_groups_entries_by_status(
    db_session: Session,
    user_factory: Callable[..., object],
    bookshelf_entry_factory: Callable[..., object],
) -> None:
    user = user_factory()
    bookshelf_entry_factory(user_id=user.id, source_book_id="read-book", status=ReadingStatus.READ)
    bookshelf_entry_factory(
        user_id=user.id,
        source_book_id="reading-book",
        status=ReadingStatus.READING,
    )
    bookshelf_entry_factory(
        user_id=user.id,
        source_book_id="want-book",
        status=ReadingStatus.WANT_TO_READ,
    )
    repo = BookshelfRepository(db_session)
    service = BookshelfService(repo=repo)

    collection = service.list_books(user_id=user.id)

    assert [item.source_book_id for item in collection.read] == ["read-book"]
    assert [item.source_book_id for item in collection.reading] == ["reading-book"]
    assert [item.source_book_id for item in collection.want_to_read] == ["want-book"]
    assert collection.dropped == []


def test_delete_book_returns_true_when_entry_exists(
    db_session: Session,
    user_factory: Callable[..., object],
    bookshelf_entry_factory: Callable[..., object],
) -> None:
    user = user_factory()
    bookshelf_entry_factory(user_id=user.id, source_book_id="to-delete")
    repo = BookshelfRepository(db_session)
    service = BookshelfService(repo=repo)

    deleted = service.delete_book(
        user_id=user.id,
        source="google_books",
        source_book_id="to-delete",
    )

    assert deleted is True
    assert repo.get_by_source_book(user.id, "google_books", "to-delete") is None


def test_delete_book_returns_false_when_entry_is_missing(
    db_session: Session,
    user_factory: Callable[..., object],
) -> None:
    user = user_factory()
    repo = BookshelfRepository(db_session)
    service = BookshelfService(repo=repo)

    deleted = service.delete_book(
        user_id=user.id,
        source="google_books",
        source_book_id="missing-book",
    )

    assert deleted is False
