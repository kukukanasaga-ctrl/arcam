"""Scheduled background jobs for campaigns, interview reminders, and weekly reports."""

import asyncio
from datetime import datetime, timedelta
import logging

from recruit_bot.config import BotSettings, TZ
from recruit_bot.db import claim_pending_email, connect, finish_queued_email
from recruit_bot.formatting import report_text
from recruit_bot.mailer import send_email

log = logging.getLogger("recruit.jobs")


def today():
    return datetime.now(TZ).date()


async def campaign(ctx) -> None:
    settings: BotSettings = ctx.bot_data["settings"]
    current = today()
    if not settings.open_date <= current <= settings.deadline:
        return

    stage, km, en = "launch", "ការដាក់ពាក្យបានបើកហើយ!", "Applications are open!"
    if current >= settings.deadline - timedelta(days=3):
        stage, km, en = "last", "ជិតផុតកំណត់ហើយ!", "The deadline is close!"
    elif current >= settings.open_date + timedelta(days=7):
        stage, km, en = "week", "កុំភ្លេចដាក់ពាក្យ!", "A reminder to apply!"

    with connect(settings.db_path) as conn:
        people = conn.execute("SELECT * FROM people").fetchall()

    for person in people:
        if person["chat_id"]:
            with connect(settings.db_path) as conn:
                already_applied = conn.execute(
                    "SELECT 1 FROM apps WHERE chat_id=?", (person["chat_id"],)
                ).fetchone()
            if already_applied:
                continue

        text = (
            f"សួស្តី {person['name']}! {km} ផុតកំណត់៖ {settings.deadline}\n"
            f"Hi {person['name']}! {en} Deadline: {settings.deadline}\n"
            f"https://t.me/{ctx.bot.username}?start={person['token']}"
        )
        for channel in ("tg", "mail"):
            key = f"{stage}:{channel}:{person['token']}"
            with connect(settings.db_path) as conn:
                already_sent = conn.execute("SELECT 1 FROM sent WHERE key=?", (key,)).fetchone()
            if already_sent or (channel == "tg" and not person["chat_id"]):
                continue
            try:
                if channel == "tg":
                    await ctx.bot.send_message(person["chat_id"], text)
                else:
                    await asyncio.to_thread(
                        send_email,
                        person["email"],
                        "Applications / ការដាក់ពាក្យ",
                        text,
                        settings,
                    )
                with connect(settings.db_path) as conn:
                    conn.execute("INSERT INTO sent VALUES(?)", (key,))
            except Exception:
                log.exception("send failed, will retry: %s", key)


async def remind_interviews(ctx) -> None:
    settings: BotSettings = ctx.bot_data["settings"]
    tomorrow = (today() + timedelta(days=1)).isoformat()
    with connect(settings.db_path) as conn:
        due = conn.execute(
            "SELECT * FROM slots WHERE chat_id IS NOT NULL AND reminded=0 AND at LIKE ?",
            (tomorrow + "%",),
        ).fetchall()
    for slot in due:
        await ctx.bot.send_message(
            slot["chat_id"], f"រំលឹក / Reminder: your interview is tomorrow, {slot['at']}"
        )
        with connect(settings.db_path) as conn:
            conn.execute("UPDATE slots SET reminded=1 WHERE id=?", (slot["id"],))


async def deliver_emails(ctx) -> None:
    """Send emails queued by the admin API (Render blocks outbound SMTP)."""
    settings: BotSettings = ctx.bot_data["settings"]
    for _ in range(10):
        item = claim_pending_email(settings.db_path)
        if not item:
            return
        try:
            await asyncio.to_thread(
                send_email, item["recipient"], item["subject"], item["body"], settings
            )
        except Exception as exc:
            log.exception("queued email #%s failed", item["id"])
            finish_queued_email(item["id"], False, str(exc), settings.db_path)
        else:
            finish_queued_email(item["id"], True, "", settings.db_path)
            log.info("queued email #%s sent to %s", item["id"], item["recipient"])


async def weekly(ctx) -> None:
    settings: BotSettings = ctx.bot_data["settings"]
    await ctx.bot.send_message(
        settings.admin_chat_id, "Weekly report\n" + report_text(settings.db_path)[:3900]
    )
