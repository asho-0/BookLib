from celery import Celery

from app.core.config import settings
from app.core.logging.structured_logger import setup_daily_logging

setup_daily_logging(level="DEBUG" if settings.FAST_API_DEBUG else "INFO")

celery_app = Celery(
    "library",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_always_eager=settings.CELERY_TASK_ALWAYS_EAGER,
    task_ignore_result=True,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
)

celery_app.autodiscover_tasks(["app.tasks"])
