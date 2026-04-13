from fastapi import APIRouter, Query

from app.core.config import settings
from app.schemas.books import AggregatedBooksResponse
from app.service.books import ExternalBookService

api_router = APIRouter(prefix="/api", tags=["library"])


@api_router.get("/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


@api_router.get("/home/books", response_model=AggregatedBooksResponse)
async def get_home_books(
    query: str = Query(default=settings.HOME_PAGE_DEFAULT_QUERY, min_length=1),
    limit: int = Query(default=settings.HOME_PAGE_DEFAULT_LIMIT, ge=1, le=40),
) -> AggregatedBooksResponse:
    service = ExternalBookService()
    return await service.search_books(query=query, limit=limit)
