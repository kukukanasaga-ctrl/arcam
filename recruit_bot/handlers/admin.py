"""Admin decisions, interview slot booking, reports, and CSV export."""

from datetime import datetime
import logging
from pathlib import Path

from telegram import InlineKeyboardButton as Btn, InlineKeyboardMarkup as Kb

from recruit_bot.config import BotSettings, TZ
from recruit_bot.db import connect
from recruit_bot.formatting import export_csv_bytes, report_text
from recruit_bot.telegram_api import decision_message_text

log = logging.getLogger("recruit.admin_handlers")


def slot_keyboard(db_path: Path) -> Kb | None:
    now_str = datetime.now(TZ).strftime("%Y-%m-%d %H:%M")
    with connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM slots WHERE chat_id IS NULL AND at>? ORDER BY at LIMIT 20", (now_str,)
        ).fetchall()
    return Kb([[Btn(r["at"], callback_data=f"slot:{r['id']}")] for r in rows]) if rows else None


async def decide(u, ctx) -> None:
    settings: BotSettings = ctx.bot_data["settings"]
    cq = u.callback_query
    if cq.message.chat.id != settings.admin_chat_id:
        return await cq.answer()
    _, choice, app_id = cq.data.split(":")
    with connect(settings.db_path) as conn:
        row = conn.execute("SELECT * FROM apps WHERE id=?", (app_id,)).fetchone()
    kb = slot_keyboard(settings.db_path)
    if choice == "yes" and not kb:
        return await cq.answer("Add slots first: /addslot 2027-01-22 14:00", show_alert=True)

    status = "shortlisted" if choice == "yes" else "rejected"
    with connect(settings.db_path) as conn:
        updated = conn.execute(
            "UPDATE apps SET status=? WHERE id=? AND status='new'", (status, app_id)
        ).rowcount
    if not updated:
        return await cq.answer("Already decided")

    try:
        job_title = row["job_title"] if "job_title" in row.keys() else ""
        msg_text = decision_message_text(choice, row["name"], settings.cohorts_url, job_title or "")
        if choice == "yes":
            await ctx.bot.send_message(row["chat_id"], msg_text, reply_markup=kb)
        else:
            await ctx.bot.send_message(row["chat_id"], msg_text)
    except Exception:
        log.exception("notify applicant failed: app %s", app_id)
        await ctx.bot.send_message(
            settings.admin_chat_id,
            f"Could not notify applicant of #{app_id}. They may have blocked the bot or not started it.",
        )

    await cq.answer(status)
    await cq.edit_message_reply_markup(None)


async def book(u, ctx) -> None:
    settings: BotSettings = ctx.bot_data["settings"]
    cq, chat_id = u.callback_query, u.effective_chat.id
    slot_id = cq.data.split(":")[1]
    with connect(settings.db_path) as conn:
        shortlisted = conn.execute(
            "SELECT 1 FROM apps WHERE chat_id=? AND status='shortlisted'", (chat_id,)
        ).fetchone()
        if not shortlisted:
            return await cq.answer()
        already_booked = conn.execute(
            "SELECT 1 FROM slots WHERE chat_id=?", (chat_id,)
        ).fetchone()
        if already_booked:
            return await cq.answer("You already have a slot", show_alert=True)
        claimed = conn.execute(
            "UPDATE slots SET chat_id=? WHERE id=? AND chat_id IS NULL", (chat_id, slot_id)
        ).rowcount
        if not claimed:
            await cq.answer("Just taken, pick another", show_alert=True)
            return await cq.edit_message_reply_markup(slot_keyboard(settings.db_path))
        at = conn.execute("SELECT at FROM slots WHERE id=?", (slot_id,)).fetchone()["at"]

    await cq.answer()
    await cq.edit_message_text(f"បានកក់ / Booked: {at} (Phnom Penh)")
    await ctx.bot.send_message(settings.admin_chat_id, f"Interview booked: {at}")


async def addslot(u, ctx) -> None:
    settings: BotSettings = ctx.bot_data["settings"]
    try:
        at = datetime.strptime(" ".join(ctx.args), "%Y-%m-%d %H:%M").strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return await u.message.reply_text("Use: /addslot 2027-01-22 14:00")
    with connect(settings.db_path) as conn:
        conn.execute("INSERT OR IGNORE INTO slots(at) VALUES(?)", (at,))
    await u.message.reply_text(f"Slot added: {at}")


async def report(u, ctx) -> None:
    settings: BotSettings = ctx.bot_data["settings"]
    await u.message.reply_text(report_text(settings.db_path)[:4000])


async def export(u, ctx) -> None:
    settings: BotSettings = ctx.bot_data["settings"]
    data = export_csv_bytes(settings.db_path)
    await u.message.reply_document(data, filename="applications.csv")
