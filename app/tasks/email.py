import logging

from app.service.auth.email import EmailService
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    name="app.tasks.email.send_verification_email",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
)
def send_verification_email_task(email: str, token: str) -> None:
    logger.info("Sending verification email to %s via Celery", email)
    EmailService().send_verification_email(email, token)
