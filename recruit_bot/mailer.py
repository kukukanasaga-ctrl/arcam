"""SMTP email helper for launch and reminder campaigns."""

from email.message import EmailMessage
import smtplib

from recruit_bot.config import BotSettings


def send_email(to: str, subject: str, body: str, settings: BotSettings) -> None:
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = settings.smtp_user, to, subject
    msg.set_content(body)
    with smtplib.SMTP_SSL(settings.smtp_host, 465, timeout=30) as smtp:
        smtp.login(settings.smtp_user, settings.smtp_pass)
        smtp.send_message(msg)
