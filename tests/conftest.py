from collections.abc import Callable, Generator
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

import app.api.auth.auth as auth_api
import app.api.profile as profile_api
import app.run as run_module
from app.core.config import settings
from app.db.models import BookshelfEntryTable, ReadingStatus, UserTable
from app.db.session import SessionLocal, engine
from app.db.utils import create_database, drop_database, run_migrations
from app.schemas.books import BookPreviewScheme, BookshelfUpsertScheme


def _assert_test_database() -> None:
    if "test" not in settings.DB_NAME.casefold():
        raise RuntimeError(
            f"Refusing to run tests against non-test database: {settings.DB_NAME}"
        )


@pytest.hookimpl(tryfirst=True)
def pytest_sessionstart(session: pytest.Session) -> None:
    _assert_test_database()
    try:
        create_database(settings.DB_NAME)
        run_migrations(settings.DATABASE_URL_psycopg)
    finally:
        print("\nDB created")


@pytest.hookimpl(trylast=True)
def pytest_sessionfinish(
    session: pytest.Session,
    exitstatus: int,
) -> None:
    _assert_test_database()
    try:
        engine.dispose()
    finally:
        print("\nDB closed")
    try:
        drop_database(settings.DB_NAME)
    finally:
        print("Database dropped")


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture
def user_factory(
    db_session: Session,
) -> Callable[..., UserTable]:
    def factory(
        *,
        username: str = "reader",
        email: str = "reader@example.com",
        password_hash: str = "hashed-password",
        email_verified: bool = False,
        verification_token: str | None = None,
    ) -> UserTable:
        user = UserTable(
            username=username,
            email=email,
            password_hash=password_hash,
            email_verified=email_verified,
            verification_token=verification_token,
        )
        db_session.add(user)
        db_session.flush()
        db_session.refresh(user)
        return user

    return factory


@pytest.fixture
def bookshelf_entry_factory(
    db_session: Session,
    user_factory: Callable[..., UserTable],
) -> Callable[..., BookshelfEntryTable]:
    def factory(
        *,
        user_id: int | None = None,
        source: str = "google_books",
        source_book_id: str = "book-1",
        title: str = "Clean Code",
        authors: list[str] | None = None,
        description: str | None = "A classic book about code quality.",
        published_year: int | None = 2008,
        cover_url: str | None = "https://example.com/cover.jpg",
        info_url: str | None = "https://example.com/info",
        status: ReadingStatus = ReadingStatus.WANT_TO_READ,
    ) -> BookshelfEntryTable:
        owner_id = user_id
        if owner_id is None:
            owner = user_factory(
                username=f"user_{source_book_id}",
                email=f"{source_book_id}@example.com",
            )
            owner_id = owner.id

        entry = BookshelfEntryTable(
            user_id=owner_id,
            source=source,
            source_book_id=source_book_id,
            title=title,
            authors=authors or ["Robert C. Martin"],
            description=description,
            published_year=published_year,
            cover_url=cover_url,
            info_url=info_url,
            status=status,
        )
        db_session.add(entry)
        db_session.flush()
        db_session.refresh(entry)
        return entry

    return factory


@pytest.fixture
def sample_book_payload() -> BookshelfUpsertScheme:
    return BookshelfUpsertScheme(
        source="google_books",
        source_book_id="book-1",
        title="Domain-Driven Design",
        authors=["Eric Evans"],
        description="Strategic design reference.",
        published_year=2003,
        cover_url="https://example.com/ddd.jpg",
        info_url="https://example.com/ddd",
        status=ReadingStatus.WANT_TO_READ,
    )


@pytest.fixture
def sample_book_preview() -> BookPreviewScheme:
    return BookPreviewScheme(
        source="google_books",
        source_book_id="preview-1",
        title="Refactoring",
        authors=["Martin Fowler"],
        description="Improving the design of existing code.",
        published_year=1999,
        cover_url="https://example.com/refactoring.jpg",
        info_url="https://example.com/refactoring",
    )


@pytest.fixture(scope="session")
def api_app():
    @asynccontextmanager
    async def noop_lifespan(_app):
        yield

    @asynccontextmanager
    async def noop_transaction():
        yield

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(run_module.db, "db_lifespan", noop_lifespan)
    monkeypatch.setattr(auth_api.db, "transaction", noop_transaction)
    monkeypatch.setattr(profile_api.db, "transaction", noop_transaction)

    app = run_module.app
    try:
        yield app
    finally:
        app.dependency_overrides.clear()
        monkeypatch.undo()


@pytest.fixture(scope="session")
def client(api_app) -> Generator[TestClient, None, None]:
    with TestClient(api_app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def reset_dependency_overrides(api_app) -> Generator[None, None, None]:
    try:
        yield
    finally:
        api_app.dependency_overrides.clear()


@pytest.fixture
def now_utc() -> datetime:
    return datetime.now(timezone.utc)
