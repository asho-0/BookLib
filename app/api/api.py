from fastapi import APIRouter, Query

from typing import Annotated

from app.core.config import settings
from app.schemas.books import AggregatedBooksResponse
from app.service.books import ExternalBookService

api_router = APIRouter(prefix="/api", tags=["library"])


@api_router.get("/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


@api_router.get("/home/books", response_model=AggregatedBooksResponse)
async def get_home_books(
    query: Annotated[str, Query(min_length=1)] = settings.HOME_PAGE_DEFAULT_QUERY,
    limit: Annotated[int, Query(ge=1, le=40)] = settings.HOME_PAGE_DEFAULT_LIMIT,
) -> AggregatedBooksResponse:
    service = ExternalBookService()
    return await service.search_books(query=query, limit=limit)
