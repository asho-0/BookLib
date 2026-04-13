import logging
import smtplib
import ssl
from email.message import EmailMessage

from app.core.config import settings, templates

logger = logging.getLogger(__name__)


class EmailService:
    def _send(self, to: str, subject: str, html: str) -> None:
        if not settings.SMTP_HOST:
            logger.info(
                "SMTP is not configured. Email to %s was not sent; content logged only.",
                to,
            )
            return

        message = EmailMessage()
        message["From"] = settings.SMTP_FROM
        message["To"] = to
        message["Subject"] = subject
        message.set_content("HTML email is required to view this message.")
        message.add_alternative(html, subtype="html")

        tls_context = ssl.create_default_context()
        if settings.SSL_CERT_PATH:
            tls_context.load_verify_locations(cafile=settings.SSL_CERT_PATH)

        with smtplib.SMTP(
            settings.SMTP_HOST,
            settings.SMTP_PORT,
            timeout=10,
        ) as smtp:
            smtp.starttls(context=tls_context)
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            smtp.send_message(message)

        logger.info("Email '%s' sent to %s", subject, to)

    def send_verification_email(self, email: str, token: str) -> None:
        verify_url = f"{settings.APP_BASE_URL}/auth/verify?token={token}"
        html = templates.get_template("email/verify_email.html").render(
            verify_url=verify_url,
            expire_hours=settings.EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS,
        )
        self._send(
            to=email,
            subject="Confirm your registration",
            html=html,
        )
        logger.info("Verification URL for %s: %s", email, verify_url)
