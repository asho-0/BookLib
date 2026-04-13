from datetime import datetime

from pydantic import BaseModel, Field

from app.db.models import ReadingStatus


class BookPreviewScheme(BaseModel):
    source: str
    source_book_id: str
    title: str
    authors: list[str] = Field(default_factory=list)
    description: str | None = None
    published_year: int | None = None
    cover_url: str | None = None
    info_url: str | None = None


class AggregatedBooksResponse(BaseModel):
    query: str
    total: int
    sources: dict[str, int]
    items: list[BookPreviewScheme]


class BookshelfUpsertScheme(BookPreviewScheme):
    status: ReadingStatus


class BookshelfEntryScheme(BookshelfUpsertScheme):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class BookshelfCollectionScheme(BaseModel):
    read: list[BookshelfEntryScheme] = Field(default_factory=list)
    want_to_read: list[BookshelfEntryScheme] = Field(default_factory=list)
    dropped: list[BookshelfEntryScheme] = Field(default_factory=list)
    reading: list[BookshelfEntryScheme] = Field(default_factory=list)
