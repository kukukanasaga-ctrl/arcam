"""Multi-step application ConversationHandler and AI screening task."""

import json
import logging

from telegram import (
    InlineKeyboardButton as Btn,
    InlineKeyboardMarkup as Kb,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)
from telegram.ext import CallbackQueryHandler, CommandHandler, ConversationHandler, MessageHandler, filters

from recruit_bot.config import BotSettings
from recruit_bot.content import (
    CONSENT_Q,
    EMAIL_RE,
    HOURS_Q,
    HOUR_OPTIONS,
    IDEA_Q,
    PAST_Q,
    SOURCE_OPTIONS,
    SOURCE_Q,
    UNI_OPTIONS,
    USERNAME_RE,
    WHY_Q,
)
from recruit_bot.db import connect, get_job, list_jobs
from recruit_bot.formatting import review_text, screen_block
from recruit_bot.jobs import today
from recruit_bot.llm import SCREEN_PROMPT, llm

log = logging.getLogger("recruit.apply")

(
    S_CONSENT,
    S_NAME,
    S_EMAIL,
    S_USERNAME,
    S_PHONE,
    S_UNI,
    S_UNI_OTHER,
    S_IDEA,
    S_WHY,
    S_PAST,
    S_HOURS,
    S_SOURCE,
    S_SOURCE_OTHER,
    S_REVIEW,
    S_JOB_PICK,
) = range(15)


def consent_kb() -> Kb:
    return Kb([
        [Btn("បាទ/ចាស Yes", callback_data="consent:yes"), Btn("ទេ No", callback_data="consent:no")]
    ])


def contact_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [[KeyboardButton("ចែករំលែកលេខទូរស័ព្ទ Share my phone number", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def option_kb(prefix: str, options: list[str], other_label: str = "ផ្សេងទៀត Other") -> Kb:
    rows, current = [], []
    for idx, option in enumerate(options):
        current.append(Btn(option, callback_data=f"{prefix}:{idx}"))
        if len(current) == 2:
            rows.append(current)
            current = []
    if current:
        rows.append(current)
    rows.append([Btn(other_label, callback_data=f"{prefix}:other")])
    return Kb(rows)


async def ask_review(msg, answers: dict) -> None:
    await msg.reply_text(
        review_text(answers),
        reply_markup=Kb([[
            Btn("ដាក់ស្នើ Submit", callback_data="rv:submit"),
            Btn("ចាប់ផ្តើមម្ដងទៀត Start again", callback_data="rv:restart"),
        ]]),
    )


async def _begin_consent(msg, ctx, chat_id: int, settings: BotSettings, job: dict | None) -> int:
    job_id = job["id"] if job else None
    job_title = job["title"] if job else ""
    with connect(settings.db_path) as conn:
        if job_id is None:
            exists = conn.execute(
                "SELECT 1 FROM apps WHERE chat_id=? AND job_id IS NULL", (chat_id,)
            ).fetchone()
        else:
            exists = conn.execute(
                "SELECT 1 FROM apps WHERE chat_id=? AND job_id=?", (chat_id, job_id)
            ).fetchone()
    if exists:
        label = f" for {job_title}" if job_title else ""
        await msg.reply_text(f"We already have your application{label}.")
        return ConversationHandler.END
    ctx.user_data.clear()
    ctx.user_data["ans"] = {}
    if job_id is not None:
        ctx.user_data["job_id"] = job_id
        ctx.user_data["job_title"] = job_title
        ctx.user_data["active_job_id"] = job_id
    intro = f"📌 {job_title}\n\n{CONSENT_Q}" if job_title else CONSENT_Q
    await msg.reply_text(intro, reply_markup=consent_kb())
    return S_CONSENT


async def apply(u, ctx) -> int:
    settings: BotSettings = ctx.bot_data["settings"]
    cq = u.callback_query
    msg = cq.message if cq else u.message
    if cq:
        await cq.answer()
    current = today()
    if current < settings.open_date or current > settings.deadline:
        await msg.reply_text(f"Applications are open {settings.open_date} to {settings.deadline}.")
        return ConversationHandler.END

    job = None
    if cq:
        parts = cq.data.split(":")
        if len(parts) == 3 and parts[2].isdigit():
            job = get_job(int(parts[2]), settings.db_path)
            if not job or not job["is_active"]:
                await msg.reply_text("This position is no longer accepting applications.")
                return ConversationHandler.END
        await cq.edit_message_reply_markup(None)

    if job is None:
        active_jobs = list_jobs(settings.db_path, active_only=True)
        if len(active_jobs) > 1:
            kb = Kb([[Btn(f"📌 {j['title'][:55]}", callback_data=f"pickjob:{j['id']}")] for j in active_jobs])
            await msg.reply_text(
                "សូមជ្រើសរើសតំណែងដែលអ្នកចង់ដាក់ពាក្យ៖\nWhich position would you like to apply for?",
                reply_markup=kb,
            )
            return S_JOB_PICK
        if len(active_jobs) == 1:
            job = active_jobs[0]

    return await _begin_consent(msg, ctx, u.effective_chat.id, settings, job)


async def step_pick_job(u, ctx) -> int:
    settings: BotSettings = ctx.bot_data["settings"]
    cq = u.callback_query
    await cq.answer()
    await cq.edit_message_reply_markup(None)
    job_id = int(cq.data.split(":")[1])
    job = get_job(job_id, settings.db_path)
    if not job or not job["is_active"]:
        await cq.message.reply_text("This position is no longer accepting applications.")
        return ConversationHandler.END
    return await _begin_consent(cq.message, ctx, u.effective_chat.id, settings, job)


async def cancel(u, ctx) -> int:
    ctx.user_data.clear()
    await u.message.reply_text(
        "បានបោះបង់។ ចុច /apply ដើម្បីចាប់ផ្តើមម្ដងទៀត។\nCancelled. Send /apply to start again.",
        reply_markup=ReplyKeyboardRemove(),
    )
    return ConversationHandler.END


async def step_consent(u, ctx) -> int:
    cq = u.callback_query
    await cq.answer()
    await cq.edit_message_reply_markup(None)
    if not cq.data.endswith("yes"):
        await cq.message.reply_text(
            "សូមអរគុណ។ យើងមិនអាចទទួលពាក្យសុំរបស់អ្នកបានទេ។\n"
            "Thank you. We cannot take an application without consent."
        )
        ctx.user_data.clear()
        return ConversationHandler.END
    ctx.user_data["ans"]["consent"] = "yes"
    await cq.message.reply_text("1/10 — ឈ្មោះពេញរបស់អ្នក?\nYour full name?")
    return S_NAME


async def step_name(u, ctx) -> int:
    text = u.message.text.strip()[:2000]
    if not text:
        await u.message.reply_text("សូមសរសេរឈ្មោះរបស់អ្នក។\nPlease type your name.")
        return S_NAME
    ctx.user_data["ans"]["full_name"] = text
    await u.message.reply_text("2/10 — អ៊ីមែលរបស់អ្នក?\nYour email address?")
    return S_EMAIL


async def step_email(u, ctx) -> int:
    text = u.message.text.strip()
    if not EMAIL_RE.match(text):
        await u.message.reply_text(
            "អ៊ីមែលមិនត្រឹមត្រូវទេ។ សូមវាយម្ដងទៀត។ ឧ. name@example.com\n"
            "That email does not look right. Please type it again. Example: name@example.com"
        )
        return S_EMAIL
    ctx.user_data["ans"]["email"] = text
    username = (u.effective_user.username or "").strip()
    if username:
        ctx.user_data["prefill"] = username
        await u.message.reply_text(
            f"3/10 — ឈ្មោះអ្នកប្រើ Telegram របស់អ្នកគឺ @{username} មែនទេ?\n"
            f"Is your Telegram username @{username}?",
            reply_markup=Kb([
                [Btn(f"បាទ ត្រូវ Yes, @{username}", callback_data="un:ok")],
                [Btn("ទេ ខ្ញុំនឹងវាយ No, I will type it", callback_data="un:type")],
            ]),
        )
    else:
        await u.message.reply_text(
            "3/10 — សូមវាយឈ្មោះអ្នកប្រើ Telegram របស់អ្នក (ឧ. @username)។\n"
            "Please type your Telegram username (e.g. @username)."
        )
    return S_USERNAME


async def _set_username(u, ctx, username: str) -> int:
    ctx.user_data["ans"]["username"] = username
    await u.effective_message.reply_text(
        "4/10 — លេខទូរស័ព្ទរបស់អ្នក? ចុចប៊ូតុងខាងក្រោម ឬវាយលេខ។\n"
        "Your phone number? Tap the button below, or type it.",
        reply_markup=contact_kb(),
    )
    return S_PHONE


async def step_username_cb(u, ctx) -> int:
    cq = u.callback_query
    await cq.answer()
    await cq.edit_message_reply_markup(None)
    if cq.data == "un:ok":
        return await _set_username(u, ctx, "@" + ctx.user_data.get("prefill", ""))
    await cq.message.reply_text(
        "សូមវាយឈ្មោះអ្នកប្រើ Telegram របស់អ្នក (ឧ. @username)។\n"
        "Please type your Telegram username (e.g. @username)."
    )
    return S_USERNAME


async def step_username_text(u, ctx) -> int:
    username = u.message.text.strip().lstrip("@")
    if USERNAME_RE.match(username):
        return await _set_username(u, ctx, "@" + username)
    await u.message.reply_text(
        "ឈ្មោះអ្នកប្រើមិនត្រឹមត្រូវទេ។ សូមវាយម្ដងទៀត (ឧ. @username)។\n"
        "That username does not look right. Please type it again (e.g. @username)."
    )
    return S_USERNAME


async def _set_phone(u, ctx, phone: str) -> int:
    ctx.user_data["ans"]["phone"] = phone
    await u.effective_message.reply_text(
        "បានទទួលលេខទូរស័ព្ទ។\nPhone number received.", reply_markup=ReplyKeyboardRemove()
    )
    await u.effective_message.reply_text(
        "5/10 — សាកលវិទ្យាល័យ ឬកន្លែងការងារបច្ចុប្បន្នរបស់អ្នក?\nUniversity or current work?",
        reply_markup=option_kb("uni", UNI_OPTIONS),
    )
    return S_UNI


async def step_phone_contact(u, ctx) -> int:
    phone = (u.message.contact.phone_number or "").strip()
    if len("".join(ch for ch in phone if ch.isdigit())) < 6:
        await u.message.reply_text(
            "លេខទូរស័ព្ទមិនត្រឹមត្រូវទេ។ សូមវាយលេខម្ដងទៀត។\n"
            "That phone number does not look right. Please type it again."
        )
        return S_PHONE
    return await _set_phone(u, ctx, phone)


async def step_phone_text(u, ctx) -> int:
    text = u.message.text.strip()
    if len("".join(ch for ch in text if ch.isdigit())) < 6:
        await u.message.reply_text(
            "លេខទូរស័ព្ទមិនត្រឹមត្រូវទេ។ សូមវាយលេខម្ដងទៀត ឬចុចប៊ូតុងខាងក្រោម។\n"
            "That phone number does not look right. Please type it again, or tap the button."
        )
        return S_PHONE
    return await _set_phone(u, ctx, text)


async def step_uni_cb(u, ctx) -> int:
    cq = u.callback_query
    await cq.answer()
    await cq.edit_message_reply_markup(None)
    value = cq.data.split(":")[1]
    if value == "other":
        await cq.message.reply_text(
            "សូមវាយសាកលវិទ្យាល័យ ឬកន្លែងការងារបច្ចុប្បន្នរបស់អ្នក។\n"
            "Please type your university or current work."
        )
        return S_UNI_OTHER
    ctx.user_data["ans"]["university"] = UNI_OPTIONS[int(value)]
    await cq.message.reply_text(IDEA_Q)
    return S_IDEA


async def step_uni_other(u, ctx) -> int:
    text = u.message.text.strip()[:200]
    if not text:
        await u.message.reply_text("សូមសរសេរចម្លើយរបស់អ្នក។\nPlease type your answer.")
        return S_UNI_OTHER
    ctx.user_data["ans"]["university"] = text
    await u.message.reply_text(IDEA_Q)
    return S_IDEA


async def step_idea(u, ctx) -> int:
    text = u.message.text.strip()[:2000]
    if not text:
        await u.message.reply_text("សូមសរសេរចម្លើយរបស់អ្នក។\nPlease type your answer.")
        return S_IDEA
    ctx.user_data["ans"]["idea"] = text
    await u.message.reply_text(WHY_Q)
    return S_WHY


async def step_why(u, ctx) -> int:
    text = u.message.text.strip()[:2000]
    if not text:
        await u.message.reply_text("សូមសរសេរចម្លើយរបស់អ្នក។\nPlease type your answer.")
        return S_WHY
    ctx.user_data["ans"]["why_now"] = text
    await u.message.reply_text(PAST_Q)
    return S_PAST


async def step_past(u, ctx) -> int:
    text = u.message.text.strip()[:2000]
    if not text:
        await u.message.reply_text("សូមសរសេរចម្លើយរបស់អ្នក។\nPlease type your answer.")
        return S_PAST
    ctx.user_data["ans"]["past_projects"] = text
    await u.message.reply_text(HOURS_Q, reply_markup=option_kb("hr", HOUR_OPTIONS))
    return S_HOURS


async def step_hours_cb(u, ctx) -> int:
    cq = u.callback_query
    await cq.answer()
    await cq.edit_message_reply_markup(None)
    ctx.user_data["ans"]["hours"] = HOUR_OPTIONS[int(cq.data.split(":")[1])]
    await cq.message.reply_text(SOURCE_Q, reply_markup=option_kb("src", SOURCE_OPTIONS))
    return S_SOURCE


async def step_source_cb(u, ctx) -> int:
    cq = u.callback_query
    await cq.answer()
    await cq.edit_message_reply_markup(None)
    value = cq.data.split(":")[1]
    if value == "other":
        await cq.message.reply_text(
            "សូមប្រាប់យើងថាអ្នកដឹងពីយើងតាមណា។\nPlease type how you heard about us."
        )
        return S_SOURCE_OTHER
    ctx.user_data["ans"]["source"] = SOURCE_OPTIONS[int(value)]
    await ask_review(cq.message, ctx.user_data["ans"])
    return S_REVIEW


async def step_source_other(u, ctx) -> int:
    text = u.message.text.strip()[:200]
    if not text:
        await u.message.reply_text("សូមសរសេរចម្លើយរបស់អ្នក។\nPlease type your answer.")
        return S_SOURCE_OTHER
    ctx.user_data["ans"]["source"] = text
    await ask_review(u.message, ctx.user_data["ans"])
    return S_REVIEW


async def step_review_cb(u, ctx) -> int:
    settings: BotSettings = ctx.bot_data["settings"]
    cq = u.callback_query
    await cq.answer()
    await cq.edit_message_reply_markup(None)
    if cq.data == "rv:restart":
        ctx.user_data["ans"] = {}
        await cq.message.reply_text(CONSENT_Q, reply_markup=consent_kb())
        return S_CONSENT

    answers = ctx.user_data.get("ans", {})
    job_id = ctx.user_data.get("job_id")
    job_title = ctx.user_data.get("job_title", "")
    chat_id = u.effective_chat.id
    with connect(settings.db_path) as conn:
        if job_id is None:
            exists = conn.execute(
                "SELECT 1 FROM apps WHERE chat_id=? AND job_id IS NULL", (chat_id,)
            ).fetchone()
        else:
            exists = conn.execute(
                "SELECT 1 FROM apps WHERE chat_id=? AND job_id=?", (chat_id, job_id)
            ).fetchone()
        if exists:
            await cq.message.reply_text("We already have your application.")
            ctx.user_data.clear()
            return ConversationHandler.END
        app_id = conn.execute(
            "INSERT INTO apps(chat_id, job_id, job_title, name, source, answers, created) "
            "VALUES(?, ?, ?, ?, ?, ?, ?)",
            (
                chat_id,
                job_id,
                job_title,
                answers.get("full_name", ""),
                answers.get("source", ""),
                json.dumps(answers, ensure_ascii=False),
                today().isoformat(),
            ),
        ).lastrowid

    await cq.message.reply_text("បានទទួលហើយ អរគុណ! / Received, thank you!")
    ctx.user_data.clear()
    if job_id is not None:
        ctx.user_data["active_job_id"] = job_id
    ctx.application.create_task(screen(ctx, app_id, answers, job_title))
    return ConversationHandler.END


async def screen(ctx, app_id: int, answers: dict, job_title: str = "") -> None:
    settings: BotSettings = ctx.bot_data["settings"]
    payload = {key: answers.get(key, "") for key in ("idea", "why_now", "past_projects", "hours")}
    if job_title:
        payload["job_title"] = job_title
    try:
        review = await llm(SCREEN_PROMPT, json.dumps(payload, ensure_ascii=False), settings)
    except Exception:
        log.exception("screening failed")
        review = "AI screening failed. Please review manually."
    with connect(settings.db_path) as conn:
        conn.execute("UPDATE apps SET review=? WHERE id=?", (review, app_id))
    await ctx.bot.send_message(
        settings.admin_chat_id,
        screen_block(app_id, answers, review, job_title=job_title),
        parse_mode="HTML",
        reply_markup=Kb([[
            Btn("✅ Shortlist", callback_data=f"dec:yes:{app_id}"),
            Btn("❌ Not selected", callback_data=f"dec:no:{app_id}"),
        ]]),
    )


def _text_step(fn) -> MessageHandler:
    return MessageHandler(filters.TEXT & ~filters.COMMAND, fn)


def _wrong(state: int, btn_only: bool = False) -> MessageHandler:
    async def handler(u, ctx) -> int:
        if btn_only:
            await u.message.reply_text(
                "សូមចុចប៊ូតុងមួយខាងក្រោម។\nPlease tap one of the buttons shown."
            )
        else:
            await u.message.reply_text(
                "សូមវាយចម្លើយរបស់អ្នកជាអក្សរ។\nPlease type your answer as text."
            )
        return state

    return MessageHandler(filters.ALL & ~filters.COMMAND, handler)


def build_application_handler(private_filter) -> ConversationHandler:
    return ConversationHandler(
        entry_points=[
            CommandHandler("apply", apply, filters=private_filter),
            CallbackQueryHandler(apply, pattern=r"^go:apply(?::\d+)?$"),
        ],
        states={
            S_JOB_PICK: [CallbackQueryHandler(step_pick_job, pattern=r"^pickjob:\d+$"), _wrong(S_JOB_PICK, True)],
            S_CONSENT: [CallbackQueryHandler(step_consent, pattern=r"^consent:"), _wrong(S_CONSENT, True)],
            S_NAME: [_text_step(step_name), _wrong(S_NAME)],
            S_EMAIL: [_text_step(step_email), _wrong(S_EMAIL)],
            S_USERNAME: [
                CallbackQueryHandler(step_username_cb, pattern=r"^un:"),
                _text_step(step_username_text),
                _wrong(S_USERNAME),
            ],
            S_PHONE: [
                MessageHandler(filters.CONTACT, step_phone_contact),
                _text_step(step_phone_text),
                _wrong(S_PHONE),
            ],
            S_UNI: [CallbackQueryHandler(step_uni_cb, pattern=r"^uni:"), _wrong(S_UNI, True)],
            S_UNI_OTHER: [_text_step(step_uni_other), _wrong(S_UNI_OTHER)],
            S_IDEA: [_text_step(step_idea), _wrong(S_IDEA)],
            S_WHY: [_text_step(step_why), _wrong(S_WHY)],
            S_PAST: [_text_step(step_past), _wrong(S_PAST)],
            S_HOURS: [CallbackQueryHandler(step_hours_cb, pattern=r"^hr:"), _wrong(S_HOURS, True)],
            S_SOURCE: [CallbackQueryHandler(step_source_cb, pattern=r"^src:"), _wrong(S_SOURCE, True)],
            S_SOURCE_OTHER: [_text_step(step_source_other), _wrong(S_SOURCE_OTHER)],
            S_REVIEW: [CallbackQueryHandler(step_review_cb, pattern=r"^rv:"), _wrong(S_REVIEW, True)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        allow_reentry=True,
        per_message=False,
    )
