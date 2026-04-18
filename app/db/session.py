import logging
from contextlib import asynccontextmanager
from contextvars import ContextVar, Token
from typing import AsyncIterator

from fastapi import FastAPI
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.db.exceptions import DBPoolError, DBSessionError, DBTransactionError
from app.db.models import Base

logger = logging.getLogger(__name__)


engine = create_engine(settings.DATABASE_URL_psycopg, **settings.engine_options)

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)

_session_ctx: ContextVar[Session | None] = ContextVar("_session_ctx", default=None)


def get_session() -> Session:
    session = _session_ctx.get()
    if session is None:
        raise DBSessionError(
            "No active session. Did you add Depends(db.db_dependency) to your route?"
        )
    return session


class DatabaseManager:
    @asynccontextmanager
    async def db_lifespan(self, app: FastAPI) -> AsyncIterator[None]:
        logger.info("Initializing database engine")
        try:
            if settings.DB_AUTO_CREATE:
                Base.metadata.create_all(bind=engine)
        except SQLAlchemyError as exc:
            logger.critical("Database bootstrap failed: %s", exc, exc_info=True)
            raise DBPoolError(f"Could not initialize the database: {exc}") from exc

        yield

        engine.dispose()
        logger.info("Database engine disposed")

    async def db_dependency(self) -> AsyncIterator[Session]:
        with SessionLocal() as session:
            token = self._bind_session(session)
            try:
                yield session
            except SQLAlchemyError as exc:
                logger.error("DB session error: %s", exc, exc_info=True)
                self._rollback(session)
                raise DBSessionError(f"Database error: {exc}") from exc
            except Exception:
                self._rollback(session)
                raise
            finally:
                self._unbind_session(token, session)

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[Session]:
        session = get_session()
        try:
            yield session
            session.commit()
            logger.debug("Transaction committed on session %s", id(session))
        except SQLAlchemyError as exc:
            logger.error("Transaction failed: %s", exc, exc_info=True)
            self._rollback(session)
            raise DBTransactionError(f"Transaction failed: {exc}") from exc
        except Exception:
            self._rollback(session)
            raise

    async def rollback_db_session(self) -> None:
        session = _session_ctx.get()
        if session is not None:
            self._rollback(session)

    def _bind_session(self, session: Session) -> Token:
        token = _session_ctx.set(session)
        logger.debug("Session %s opened", id(session))
        return token

    def _unbind_session(self, token: Token, session: Session) -> None:
        _session_ctx.reset(token)
        logger.debug("Session %s closed", id(session))

    def _rollback(self, session: Session) -> None:
        session.rollback()


db = DatabaseManager()
