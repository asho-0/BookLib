import logging

from app.service.auth.email import EmailService

logger = logging.getLogger(__name__)


def send_verification_email(email: str, token: str) -> None:
    try:
        EmailService().send_verification_email(email, token)
    except Exception:
        logger.warning(
            "Failed to send verification email to %s",
            email,
            exc_info=True,
        )
        raise
