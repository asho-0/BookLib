import logging
from contextlib import contextmanager

from sqlalchemy import create_engine, text
from sqlalchemy.exc import ProgrammingError

from app.core.config import settings

logger = logging.getLogger(__name__)


@contextmanager
def _admin_connection():
    with create_engine(
        settings.admin_database_url,
        isolation_level="AUTOCOMMIT",
    ).begin() as conn:
        yield conn


def _execute_admin_statement(statement: str) -> None:
    with _admin_connection() as conn:
        conn.execute(text(statement))


def create_database(db_name: str) -> None:
    try:
        _execute_admin_statement(f"CREATE DATABASE {db_name};")
    except ProgrammingError:
        logger.error("Database %s already exists", db_name)
    else:
        logger.info("Database %s created", db_name)


def drop_database(db_name: str) -> None:
    try:
        _execute_admin_statement(f"DROP DATABASE {db_name} WITH (FORCE);")
    except ProgrammingError:
        logger.error("Database %s does not exist", db_name)
    else:
        logger.info("Database %s dropped", db_name)


def run_migrations(db_url: str) -> None:
    import alembic.command
    import alembic.config

    alembic_config = alembic.config.Config("alembic.ini")
    alembic_config.set_main_option("sqlalchemy.url", db_url)
    alembic.command.upgrade(alembic_config, "head")
    logger.info("Alembic upgrade completed for: %s", db_url)
