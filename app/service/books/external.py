import asyncio
import logging

import httpx

from app.core.config import settings
from app.schemas.books import AggregatedBooksResponse, BookPreviewScheme

logger = logging.getLogger(__name__)


class ExternalBookService:
    async def search_books(
        self,
        query: str,
        limit: int,
    ) -> AggregatedBooksResponse:
        google_books, open_library_books = await asyncio.gather(
            self._search_google_books(query, limit),
            self._search_open_library(query, limit),
        )

        merged = self._deduplicate(google_books + open_library_books)
        sources = {
            "google_books": len([item for item in merged if item.source == "google_books"]),
            "open_library": len([item for item in merged if item.source == "open_library"]),
        }
        return AggregatedBooksResponse(
            query=query,
            total=len(merged),
            sources=sources,
            items=merged,
        )

    async def _search_google_books(
        self,
        query: str,
        limit: int,
    ) -> list[BookPreviewScheme]:
        params = {"q": query, "maxResults": min(limit, 40), "printType": "books"}
        data = await self._fetch_json(
            f"{settings.GOOGLE_BOOKS_API_BASE}/volumes",
            params=params,
        )
        items = data.get("items", [])
        results: list[BookPreviewScheme] = []
        for item in items:
            volume_info = item.get("volumeInfo", {})
            image_links = volume_info.get("imageLinks", {})
            published_date = volume_info.get("publishedDate")
            results.append(
                BookPreviewScheme(
                    source="google_books",
                    source_book_id=item.get("id", ""),
                    title=volume_info.get("title") or "Untitled",
                    authors=volume_info.get("authors") or [],
                    description=volume_info.get("description"),
                    published_year=self._extract_year(published_date),
                    cover_url=(
                        image_links.get("thumbnail")
                        or image_links.get("smallThumbnail")
                    ),
                    info_url=volume_info.get("infoLink"),
                )
            )
        return [item for item in results if item.source_book_id]

    async def _search_open_library(
        self,
        query: str,
        limit: int,
    ) -> list[BookPreviewScheme]:
        params = {"q": query, "limit": min(limit, 50)}
        data = await self._fetch_json(
            f"{settings.OPEN_LIBRARY_API_BASE}/search.json",
            params=params,
        )
        docs = data.get("docs", [])
        results: list[BookPreviewScheme] = []
        for item in docs:
            work_key = item.get("key")
            cover_id = item.get("cover_i")
            results.append(
                BookPreviewScheme(
                    source="open_library",
                    source_book_id=(work_key or "").removeprefix("/works/"),
                    title=item.get("title") or "Untitled",
                    authors=item.get("author_name") or [],
                    description=None,
                    published_year=item.get("first_publish_year"),
                    cover_url=(
                        f"https://covers.openlibrary.org/b/id/{cover_id}-L.jpg"
                        if cover_id
                        else None
                    ),
                    info_url=(
                        f"{settings.OPEN_LIBRARY_API_BASE}{work_key}"
                        if work_key
                        else None
                    ),
                )
            )
        return [item for item in results if item.source_book_id]

    async def _fetch_json(
        self,
        url: str,
        params: dict[str, str | int],
    ) -> dict:
        timeout = httpx.Timeout(settings.EXTERNAL_HTTP_TIMEOUT_SECONDS)
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.get(url, params=params)
                response.raise_for_status()
                payload = response.json()
                if isinstance(payload, dict):
                    return payload
        except httpx.HTTPError as exc:
            logger.warning("External provider request failed for %s: %s", url, exc)
        return {}

    def _deduplicate(self, items: list[BookPreviewScheme]) -> list[BookPreviewScheme]:
        unique: dict[tuple[str, str, int | None], BookPreviewScheme] = {}
        for item in items:
            first_author = item.authors[0].casefold() if item.authors else ""
            key = (item.title.casefold(), first_author, item.published_year)
            unique.setdefault(key, item)
        return list(unique.values())

    def _extract_year(self, published_date: str | None) -> int | None:
        if not published_date:
            return None
        year_fragment = published_date[:4]
        return int(year_fragment) if year_fragment.isdigit() else None
