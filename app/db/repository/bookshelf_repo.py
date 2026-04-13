from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import BookshelfEntryTable, ReadingStatus


class BookshelfRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_source_book(
        self,
        user_id: int,
        source: str,
        source_book_id: str,
    ) -> BookshelfEntryTable | None:
        return self._session.scalar(
            select(BookshelfEntryTable).where(
                BookshelfEntryTable.user_id == user_id,
                BookshelfEntryTable.source == source,
                BookshelfEntryTable.source_book_id == source_book_id,
            )
        )

    def list_by_user(self, user_id: int) -> list[BookshelfEntryTable]:
        return list(
            self._session.scalars(
                select(BookshelfEntryTable)
                .where(BookshelfEntryTable.user_id == user_id)
                .order_by(BookshelfEntryTable.updated_at.desc())
            )
        )

    def list_by_user_and_status(
        self,
        user_id: int,
        status: ReadingStatus,
    ) -> list[BookshelfEntryTable]:
        return list(
            self._session.scalars(
                select(BookshelfEntryTable)
                .where(
                    BookshelfEntryTable.user_id == user_id,
                    BookshelfEntryTable.status == status,
                )
                .order_by(BookshelfEntryTable.updated_at.desc())
            )
        )

    def add(self, entry: BookshelfEntryTable) -> BookshelfEntryTable:
        self._session.add(entry)
        self._session.flush()
        self._session.refresh(entry)
        return entry

    def update(self, entry: BookshelfEntryTable) -> BookshelfEntryTable:
        self._session.add(entry)
        self._session.flush()
        self._session.refresh(entry)
        return entry

    def delete(self, entry: BookshelfEntryTable) -> None:
        self._session.delete(entry)
        self._session.flush()
