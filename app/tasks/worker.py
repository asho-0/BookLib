import logging

from app.tasks.email import send_verification_email_task

logger = logging.getLogger(__name__)


def send_verification_email(email: str, token: str) -> None:
    try:
        send_verification_email_task.delay(email=email, token=token)
    except Exception:
        logger.warning(
            "Failed to enqueue verification email to %s",
            email,
            exc_info=True,
        )
        raise
