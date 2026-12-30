"""Sending email (OTP codes). With no SMTP_HOST configured, codes are logged instead (dev mode)."""
import logging
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings

log = logging.getLogger(__name__)


class EmailError(RuntimeError):
    pass


def send_email(to: str, subject: str, body: str) -> None:
    s = get_settings()
    if not s.smtp_host:
        log.warning("SMTP not configured. Email to %s | %s | %s", to, subject, body)
        return
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = s.smtp_from, to, subject
    msg.set_content(body)
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=20) as smtp:
            smtp.starttls()
            if s.smtp_user:
                smtp.login(s.smtp_user, s.smtp_password)
            smtp.send_message(msg)
    except (smtplib.SMTPException, OSError) as exc:
        log.exception("Sending email to %s failed", to)
        raise EmailError("We couldn't send the email. Try again in a minute.") from exc


def send_otp(to: str, code: str, purpose: str) -> None:
    what = {
        "login": "sign in to Inkling",
        "alumni_work": "verify your work email on Inkling",
    }.get(purpose, "continue on Inkling")
    send_email(
        to,
        f"{code} is your Inkling code",
        f"Use {code} to {what}. It expires in {get_settings().otp_ttl_minutes} minutes.\n\n"
        "If you didn't ask for this, you can ignore this email.",
    )
