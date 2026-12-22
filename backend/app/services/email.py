from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger(__name__)


class EmailResult:
    def __init__(self, sent: bool, reason: str | None = None):
        self.sent = sent
        self.reason = reason


def send_email(to: str, subject: str, body: str) -> EmailResult:
    """Email adapter. Delivery stays disabled until SMTP credentials are configured."""
    if not settings.email_enabled or not settings.smtp_host:
        logger.info("Email disabled; would send %r to %s", subject, to)
        return EmailResult(False, "email_not_configured")
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            smtp.starttls()
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(message)
        return EmailResult(True)
    except Exception as exc:  # pragma: no cover - depends on external SMTP
        logger.warning("Email delivery failed: %s", exc)
        return EmailResult(False, "smtp_error")


def send_sms(to: str, body: str) -> EmailResult:
    """SMS adapter. Stays disabled until a provider + API key are configured."""
    if not settings.sms_enabled or not settings.sms_api_key:
        logger.info("SMS disabled; would send %r to %s", body, to)
        return EmailResult(False, "sms_not_configured")
    logger.warning("SMS provider %r not implemented", settings.sms_provider)
    return EmailResult(False, "provider_not_implemented")
