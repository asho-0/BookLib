from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.security.user import get_current_user_id
from app.db.models import ReadingStatus
from app.db.repository.bookshelf_repo import BookshelfRepository
from app.db.session import db
from app.schemas.books import BookshelfCollectionScheme, BookshelfEntryScheme, BookshelfUpsertScheme
from app.service.books.bookshelf import BookshelfService, InvalidStatusTransition

profile_router = APIRouter(prefix="/profile", tags=["profile"])


def get_bookshelf_service(
    session: Annotated[Session, Depends(db.db_dependency)],
) -> BookshelfService:
    return BookshelfService(repo=BookshelfRepository(session))


@profile_router.get("/books", response_model=BookshelfCollectionScheme)
async def get_bookshelf(
    current_user_id: Annotated[int, Depends(get_current_user_id)],
    service: Annotated[BookshelfService, Depends(get_bookshelf_service)],
) -> BookshelfCollectionScheme:
    return service.list_books(current_user_id)


@profile_router.get("/books/{status}", response_model=list[BookshelfEntryScheme])
async def get_books_by_status(
    status: ReadingStatus,
    current_user_id: Annotated[int, Depends(get_current_user_id)],
    service: Annotated[BookshelfService, Depends(get_bookshelf_service)],
) -> list[BookshelfEntryScheme]:
    return service.list_books_by_status(current_user_id, status)


@profile_router.post(
    "/books",
    response_model=BookshelfEntryScheme,
    status_code=status.HTTP_201_CREATED,
)
async def save_book(
    body: BookshelfUpsertScheme,
    current_user_id: Annotated[int, Depends(get_current_user_id)],
    service: Annotated[BookshelfService, Depends(get_bookshelf_service)],
) -> BookshelfEntryScheme:
    try:
        async with db.transaction():
            entry = service.save_book(current_user_id, body)
    except InvalidStatusTransition as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return BookshelfEntryScheme.model_validate(entry)


@profile_router.delete(
    "/books/{source}/{source_book_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_book(
    source: str,
    source_book_id: str,
    current_user_id: Annotated[int, Depends(get_current_user_id)],
    service: Annotated[BookshelfService, Depends(get_bookshelf_service)],
) -> Response:
    async with db.transaction():
        deleted = service.delete_book(current_user_id, source, source_book_id)

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Book was not found in the user's bookshelf",
        )

    return Response(status_code=status.HTTP_204_NO_CONTENT)
