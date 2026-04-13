class DBError(Exception):
    """Base class for database-related application errors."""


class DBPoolError(DBError):
    """Raised when the application cannot initialize the database."""


class DBConnectionError(DBError):
    """Raised when no database session is available in the current context."""


class DBTransactionError(DBError):
    """Raised when a transaction fails."""


class DBQueryError(DBError):
    """Raised when a repository query fails."""

    def __init__(self, query: str, original: Exception) -> None:
        self.query = query
        self.original = original
        super().__init__(f"Query failed: {original!r} | query='{query[:120]}'")


class DBSessionError(DBError):
    """Raised when session lifecycle management fails."""
