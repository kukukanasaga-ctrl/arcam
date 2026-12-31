"""FAQ answering backed by each job's description and FAQ with human handoff."""

import logging
import re

from recruit_bot.config import BotSettings
from recruit_bot.db import connect, get_applicant_name, get_job, get_job_description, list_jobs, log_message
from recruit_bot.formatting import md_to_html
from recruit_bot.llm import llm

log = logging.getLogger("recruit.faq")


def _build_faq_context(settings: BotSettings, active_job_id: int | None) -> tuple[str, str]:
    """Return (knowledge_block, job_title_label) for the LLM prompt."""
    if active_job_id is not None:
        job = get_job(active_job_id, settings.db_path)
        if job:
            return (
                f"JOB TITLE: {job['title']}\n\n"
                f"JOB DESCRIPTION:\n{job['description']}\n\n"
                f"FAQ:\n{job['faq_content']}",
                job["title"],
            )

    active_jobs = list_jobs(settings.db_path, active_only=True)
    if len(active_jobs) == 1:
        job = active_jobs[0]
        return (
            f"JOB TITLE: {job['title']}\n\n"
            f"JOB DESCRIPTION:\n{job['description']}\n\n"
            f"FAQ:\n{job['faq_content']}",
            job["title"],
        )

    if len(active_jobs) > 1:
        blocks = [
            f"=== JOB #{j['id']}: {j['title']} ===\n"
            f"DESCRIPTION:\n{j['description']}\n\n"
            f"FAQ:\n{j['faq_content']}"
            for j in active_jobs
        ]
        return "\n\n".join(blocks), ""

    fallback_faq = settings.faq_path.read_text(encoding="utf-8") if settings.faq_path.exists() else ""
    return (
        f"JOB DESCRIPTION:\n{get_job_description(settings.db_path)}\n\nFAQ:\n{fallback_faq}",
        "",
    )


async def faq(u, ctx) -> None:
    settings: BotSettings = ctx.bot_data["settings"]
    text = u.message.text
    active_job_id = ctx.user_data.get("active_job_id")
    job_label_for_log = ""
    if active_job_id is not None:
        _j = get_job(active_job_id, settings.db_path)
        if _j:
            job_label_for_log = _j["title"]
    user_name = get_applicant_name(u.effective_chat.id, settings.db_path)
    if not user_name:
        user_name = (u.effective_user.full_name or u.effective_user.username or "") if u.effective_user else ""
    log_message(settings.db_path, u.effective_chat.id, "in", text, user_name=user_name, job_title=job_label_for_log)
    knowledge, job_label = _build_faq_context(settings, active_job_id)

    system_prompt = (
        "Answer questions about the job and the company, in the user's language (Khmer or English). "
        "Use only the job details and FAQ below. Do not mix information from different jobs. "
        "If they do not clearly answer the question, reply exactly HANDOFF.\n\n"
        + knowledge
    )
    try:
        reply = await llm(system_prompt, text, settings)
    except Exception:
        log.exception("faq failed")
        reply = "HANDOFF"

    if re.search("HANDOFF", reply):
        prefix = f"[Job: {job_label}]\n" if job_label else ""
        msg = await ctx.bot.send_message(
            settings.admin_chat_id, f"{prefix}Question (reply to this message):\n{text[:3400]}"
        )
        with connect(settings.db_path) as conn:
            conn.execute("INSERT INTO handoff VALUES(?, ?)", (msg.message_id, u.effective_chat.id))
        reply = "ក្រុមការងារនឹងឆ្លើយតប / A team member will answer you."

    await u.message.reply_text(md_to_html(reply), parse_mode="HTML")


async def admin_reply(u, ctx) -> None:
    settings: BotSettings = ctx.bot_data["settings"]
    if not u.message.reply_to_message:
        return
    with connect(settings.db_path) as conn:
        row = conn.execute(
            "SELECT chat_id FROM handoff WHERE msg_id=?",
            (u.message.reply_to_message.message_id,),
        ).fetchone()
    if row:
        await ctx.bot.send_message(row["chat_id"], u.message.text)
        log_message(settings.db_path, row["chat_id"], "out", u.message.text, user_name="Admin")
