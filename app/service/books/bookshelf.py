from app.db.models import BookshelfEntryTable, ReadingStatus
from app.db.repository.bookshelf_repo import BookshelfRepository
from app.schemas.books import BookshelfCollectionScheme, BookshelfEntryScheme, BookshelfUpsertScheme


class InvalidStatusTransition(ValueError):
    pass


ALLOWED_TRANSITIONS: dict[ReadingStatus, set[ReadingStatus]] = {
    ReadingStatus.WANT_TO_READ: {ReadingStatus.READING},
    ReadingStatus.READING: {ReadingStatus.READ, ReadingStatus.DROPPED},
    ReadingStatus.READ: set(),
    ReadingStatus.DROPPED: set(),
}


class BookshelfService:
    def __init__(self, repo: BookshelfRepository) -> None:
        self._repo = repo

    def save_book(
        self,
        user_id: int,
        payload: BookshelfUpsertScheme,
    ) -> BookshelfEntryTable:
        entry = self._repo.get_by_source_book(
            user_id=user_id,
            source=payload.source,
            source_book_id=payload.source_book_id,
        )
        if entry is None:
            return self._repo.add(
                BookshelfEntryTable(
                    user_id=user_id,
                    source=payload.source,
                    source_book_id=payload.source_book_id,
                    title=payload.title,
                    authors=payload.authors,
                    description=payload.description,
                    published_year=payload.published_year,
                    cover_url=payload.cover_url,
                    info_url=payload.info_url,
                    status=payload.status,
                )
            )

        self._validate_transition(entry.status, payload.status)
        entry.title = payload.title
        entry.authors = payload.authors
        entry.description = payload.description
        entry.published_year = payload.published_year
        entry.cover_url = payload.cover_url
        entry.info_url = payload.info_url
        entry.status = payload.status
        return self._repo.update(entry)

    def list_books(self, user_id: int) -> BookshelfCollectionScheme:
        grouped: dict[ReadingStatus, list[BookshelfEntryScheme]] = {
            ReadingStatus.READ: [],
            ReadingStatus.WANT_TO_READ: [],
            ReadingStatus.DROPPED: [],
            ReadingStatus.READING: [],
        }
        for entry in self._repo.list_by_user(user_id):
            grouped[entry.status].append(BookshelfEntryScheme.model_validate(entry))

        return BookshelfCollectionScheme(
            read=grouped[ReadingStatus.READ],
            want_to_read=grouped[ReadingStatus.WANT_TO_READ],
            dropped=grouped[ReadingStatus.DROPPED],
            reading=grouped[ReadingStatus.READING],
        )

    def list_books_by_status(
        self,
        user_id: int,
        status: ReadingStatus,
    ) -> list[BookshelfEntryScheme]:
        return [
            BookshelfEntryScheme.model_validate(entry)
            for entry in self._repo.list_by_user_and_status(user_id, status)
        ]

    def delete_book(self, user_id: int, source: str, source_book_id: str) -> bool:
        entry = self._repo.get_by_source_book(user_id, source, source_book_id)
        if entry is None:
            return False
        self._repo.delete(entry)
        return True

    def _validate_transition(
        self,
        current_status: ReadingStatus,
        new_status: ReadingStatus,
    ) -> None:
        if current_status == new_status:
            return
        if new_status not in ALLOWED_TRANSITIONS[current_status]:
            raise InvalidStatusTransition(
                f"Transition from '{current_status.value}' to '{new_status.value}' is not allowed"
            )
