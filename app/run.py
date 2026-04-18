from fastapi import FastAPI
from fastapi.exceptions import HTTPException, RequestValidationError

from app.api import api_router, profile_router
from app.api.auth import auth_router
from app.core.config import settings
from app.core.exception_handlers import (
    http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.core.logging.structured_logger import setup_daily_logging
from app.db.session import db


def create_app() -> FastAPI:
    app = FastAPI(title=settings.APP_NAME, lifespan=db.db_lifespan)

    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(
        RequestValidationError, validation_exception_handler
    )
    app.add_exception_handler(Exception, unhandled_exception_handler)

    app.include_router(api_router)
    app.include_router(profile_router, prefix="/api")
    app.include_router(auth_router)

    return app


app = create_app()

if __name__ == "__main__":
    setup_daily_logging(level="DEBUG" if settings.FAST_API_DEBUG else "INFO")

    import uvicorn

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        reload=settings.FAST_API_DEBUG,
        log_level="debug" if settings.FAST_API_DEBUG else "info",
    )
