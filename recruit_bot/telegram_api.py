"""Lightweight synchronous Telegram Bot API helpers for the admin server."""

import logging
import time

import httpx

log = logging.getLogger("recruit.telegram_api")

_bot_username_cache: dict[str, tuple[float, str]] = {}


def get_bot_username(bot_token: str) -> str:
    """Return the Telegram bot @username via getMe, cached for a short time."""
    if not bot_token:
        return ""
    now = time.time()
    cached = _bot_username_cache.get(bot_token)
    if cached and now - cached[0] < (300 if cached[1] else 60):
        return cached[1]
    try:
        with httpx.Client(timeout=3) as client:
            resp = client.get(f"https://api.telegram.org/bot{bot_token}/getMe")
        data = resp.json()
        if data.get("ok"):
            username = str((data.get("result") or {}).get("username") or "")
            _bot_username_cache[bot_token] = (now, username)
            return username
    except Exception:
        log.warning("Telegram getMe failed")
    _bot_username_cache[bot_token] = (now, "")
    return ""


def build_slot_reply_markup(slots: list[dict]) -> dict:
    """Build inline keyboard markup JSON matching bot handler callback format."""
    return {
        "inline_keyboard": [
            [{"text": s["at"], "callback_data": f"slot:{s['id']}"}] for s in slots
        ]
    }


def decision_message_text(choice: str, name: str, cohorts_url: str = "", job_title: str = "") -> str:
    role = f" ({job_title})" if job_title else ""
    if choice == "yes":
        return f"អបអរសាទរ {name}! You are shortlisted{role}. Pick a time:"
    return (
        f"សួស្តី {name} អរគុណសម្រាប់ការដាក់ពាក្យ។\n"
        f"Thank you for the work you put into your application{role}. "
        f"We can't offer you a place this time. We'd be glad to see you apply again: {cohorts_url}"
    )


def send_telegram_message(
    bot_token: str,
    chat_id: int,
    text: str,
    reply_markup: dict | None = None,
) -> tuple[bool, str]:
    """Send a message via Telegram Bot API without leaking the bot token in errors."""
    if not bot_token:
        return False, "BOT_TOKEN is not configured."
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload: dict = {"chat_id": chat_id, "text": text}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    try:
        with httpx.Client(timeout=15) as client:
            resp = client.post(url, json=payload)
        if resp.status_code >= 400:
            log.warning("Telegram sendMessage failed with status %s", resp.status_code)
            return False, f"Telegram returned HTTP {resp.status_code}."
        data = resp.json()
        if not data.get("ok"):
            return False, str(data.get("description") or "Telegram rejected the message.")
        return True, ""
    except Exception:
        log.warning("Telegram sendMessage network error")
        return False, "Could not reach Telegram API."
