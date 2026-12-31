"""Entry handlers: /start, job list/detail browsing, and Ask a question prompt."""

from datetime import datetime

from telegram import InlineKeyboardButton as Btn, InlineKeyboardMarkup as Kb

from recruit_bot.config import BotSettings
from recruit_bot.db import connect, get_job, get_job_description, list_jobs


def _job_tag(job: dict) -> str:
    f = job.get("fields", {}) or {}
    return (f.get("company") or f.get("location") or f.get("employment_type") or "").strip()


def _format_updated(value: str) -> str:
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S").strftime("%b %d, %Y")
    except (ValueError, TypeError):
        return value or ""


def job_detail_kb(job_id: int | None, show_back: bool = False) -> Kb:
    suffix = f":{job_id}" if job_id is not None else ""
    rows = [
        [
            Btn("📝 ដាក់ពាក្យ Apply", callback_data=f"go:apply{suffix}"),
            Btn("💬 សួរសំណួរ Ask a question", callback_data=f"go:ask{suffix}"),
        ],
    ]
    if show_back:
        rows.append([Btn("← មើលការងារផ្សេងទៀត / All open jobs", callback_data="job:list")])
    return Kb(rows)


def job_list_kb(jobs: list[dict]) -> Kb:
    rows = []
    chunk: list[Btn] = []
    for i, j in enumerate(jobs, 1):
        short = j["title"]
        if len(short) > 26:
            short = short[:25] + "…"
        chunk.append(Btn(f"{i} {short}", callback_data=f"job:view:{j['id']}"))
        if len(chunk) == 2:
            rows.append(chunk)
            chunk = []
    if chunk:
        rows.append(chunk)
    return Kb(rows)


def _job_list_text(jobs: list[dict]) -> str:
    lines = [f"👋 Hi! We have {len(jobs)} open position(s).", "", "Select a job below to view details and apply:"]
    for i, j in enumerate(jobs, 1):
        lines.append(f"{i}. {j['title']}")
        tag = _job_tag(j)
        status = "Open" if j["is_active"] else "Closed"
        lines.append(f"   • {tag} • {status}" if tag else f"   • {status}")
    lines.append("")
    lines.append("ℹ Tap a button below to view details or apply directly.")
    return "\n".join(lines)


async def _send_job_list(msg, jobs: list[dict]) -> None:
    await msg.reply_text(_job_list_text(jobs), reply_markup=job_list_kb(jobs))


async def start(u, ctx) -> None:
    settings: BotSettings = ctx.bot_data["settings"]
    if ctx.args:
        arg = str(ctx.args[0])
        if arg.startswith("job_") and arg[4:].isdigit():
            job = get_job(int(arg[4:]), settings.db_path)
            if job and job["is_active"]:
                ctx.user_data["active_job_id"] = job["id"]
                active_count = len(list_jobs(settings.db_path, active_only=True))
                text = job["description"] or get_job_description(settings.db_path)
                await u.message.reply_text(
                    text, reply_markup=job_detail_kb(job["id"], show_back=active_count > 1)
                )
                return
        with connect(settings.db_path) as conn:
            conn.execute(
                "UPDATE people SET chat_id=? WHERE token=? AND chat_id IS NULL",
                (u.effective_chat.id, arg),
            )
    active_jobs = list_jobs(settings.db_path, active_only=True)
    if len(active_jobs) > 1:
        ctx.user_data.pop("active_job_id", None)
        await _send_job_list(u.message, active_jobs)
        return
    if len(active_jobs) == 1:
        job = active_jobs[0]
        ctx.user_data["active_job_id"] = job["id"]
        text = job["description"] or get_job_description(settings.db_path)
        await u.message.reply_text(text, reply_markup=job_detail_kb(job["id"], show_back=False))
        return
    await u.message.reply_text(
        get_job_description(settings.db_path), reply_markup=job_detail_kb(None, show_back=False)
    )


async def job_list(u, ctx) -> None:
    settings: BotSettings = ctx.bot_data["settings"]
    cq = u.callback_query
    await cq.answer()
    active_jobs = list_jobs(settings.db_path, active_only=True)
    if not active_jobs:
        try:
            await cq.message.delete()
        except Exception:
            await cq.edit_message_text(get_job_description(settings.db_path))
        return
    if len(active_jobs) == 1:
        job = active_jobs[0]
        ctx.user_data["active_job_id"] = job["id"]
        text = job["description"] or get_job_description(settings.db_path)
        try:
            await cq.edit_message_text(text, reply_markup=job_detail_kb(job["id"], show_back=False))
        except Exception:
            await cq.message.reply_text(text, reply_markup=job_detail_kb(job["id"], show_back=False))
        return
    ctx.user_data.pop("active_job_id", None)
    try:
        await cq.message.delete()
    except Exception:
        await cq.edit_message_text(_job_list_text(active_jobs), reply_markup=job_list_kb(active_jobs))


async def job_view(u, ctx) -> None:
    settings: BotSettings = ctx.bot_data["settings"]
    cq = u.callback_query
    await cq.answer()
    try:
        job_id = int(cq.data.split(":")[2])
    except (IndexError, ValueError):
        return
    job = get_job(job_id, settings.db_path)
    if not job or not job["is_active"]:
        await cq.message.reply_text("តំណែងនេះមិនបើកទទួលពាក្យទៀតទេ។\nThis position is no longer open.")
        active_jobs = list_jobs(settings.db_path, active_only=True)
        if active_jobs:
            await _send_job_list(cq.message, active_jobs)
        return
    ctx.user_data["active_job_id"] = job["id"]
    active_count = len(list_jobs(settings.db_path, active_only=True))
    text = job["description"] or job["title"]
    status = "🟢 Open" if job["is_active"] else "🔴 Closed"
    updated = _format_updated(job.get("updated_at", ""))
    extra = f"\n\nStatus: {status}"
    if updated:
        extra += f"\nLast Updated: {updated}"
    text = text + extra
    await cq.message.reply_text(text, reply_markup=job_detail_kb(job["id"], show_back=active_count > 1))


async def ask_help(u, ctx) -> None:
    settings: BotSettings = ctx.bot_data["settings"]
    cq = u.callback_query
    await cq.answer()
    parts = cq.data.split(":")
    job = None
    if len(parts) == 3 and parts[2].isdigit():
        job = get_job(int(parts[2]), settings.db_path)
        if job:
            ctx.user_data["active_job_id"] = job["id"]
    else:
        active = list_jobs(settings.db_path, active_only=True)
        if len(active) == 1:
            job = active[0]
            ctx.user_data["active_job_id"] = job["id"]
    await cq.edit_message_reply_markup(None)
    if job:
        await cq.message.reply_text(
            f"សូមវាយសំណួររបស់អ្នកអំពី «{job['title']}»។\n"
            f"Please type your question about {job['title']}."
        )
    else:
        await cq.message.reply_text(
            "សូមវាយសំណួររបស់អ្នកអំពីការងារ ឬក្រុមហ៊ុន។\n"
            "Please type your question about the job or the company."
        )


async def cmd_job(u, ctx) -> None:
    settings = ctx.bot_data["settings"]
    active_jobs = list_jobs(settings.db_path, active_only=True)
    if not active_jobs:
        await u.message.reply_text("No open positions right now.")
        return
    ctx.user_data.pop("active_job_id", None)
    await _send_job_list(u.message, active_jobs)


async def cmd_hr(u, ctx) -> None:
    await u.message.reply_text(
        "សូមវាយសំណួររបស់អ្នកសម្រាប់ក្រុម HR។ យើងនឹងឆ្លើយតបអ្នក។\n"
        "Please type your question for our HR team. We will reply to you."
    )


async def cmd_history(u, ctx) -> None:
    settings: BotSettings = ctx.bot_data["settings"]
    chat_id = u.effective_chat.id
    with connect(settings.db_path) as conn:
        rows = conn.execute(
            "SELECT id, job_title, status, created FROM apps WHERE chat_id=? ORDER BY id DESC",
            (chat_id,),
        ).fetchall()
    if not rows:
        await u.message.reply_text(
            "អ្នកមិនទាន់បានដាក់ពាក្យទេ។ ប្រើ /apply ដើម្បីចាប់ផ្តើម។\n"
            "You have not applied yet. Use /apply to start."
        )
        return
    lines = ["Your applications:"]
    for r in rows:
        lines.append(f"#{r['id']} {r['job_title'] or 'General'} — {r['status']} ({r['created']})")
    await u.message.reply_text("\n".join(lines))


async def cmd_contact(u, ctx) -> None:
    settings: BotSettings = ctx.bot_data["settings"]
    jobs = list_jobs(settings.db_path, active_only=True) or list_jobs(settings.db_path)
    lines = ["Contact our team:"]
    if jobs:
        f = jobs[0].get("faq_fields", {}) or {}
        for key in ("phone", "email", "telegram", "website"):
            if f.get(key):
                lines.append(f"{key.title()}: {f[key]}")
    if len(lines) == 1:
        lines.append("Please type your question and our team will reply.")
    await u.message.reply_text("\n".join(lines))
