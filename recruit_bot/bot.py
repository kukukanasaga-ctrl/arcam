"""Telegram bot application builder and runtime entrypoint."""

from datetime import time
import logging

from telegram import BotCommand, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, MessageHandler, filters

from recruit_bot.config import BotSettings, TZ, load_bot_settings
from recruit_bot.db import import_people, init_db, migrate_answers, reset_stale_emails
from recruit_bot.handlers.admin import addslot, book, decide, export, report
from recruit_bot.handlers.apply import build_application_handler
from recruit_bot.handlers.faq import admin_reply, faq
from recruit_bot.handlers.start import ask_help, cmd_contact, cmd_history, cmd_hr, cmd_job, job_list, job_view, start
from recruit_bot.jobs import campaign, deliver_emails, remind_interviews, weekly


async def _set_bot_commands(app) -> None:
    await app.bot.set_my_commands(
        [
            BotCommand("start", "Start the bot"),
            BotCommand("job", "View open jobs"),
            BotCommand("hr", "Contact HR"),
            BotCommand("history", "My application status"),
            BotCommand("contact", "Contact info"),
            BotCommand("apply", "Apply for a job"),
        ]
    )


def configure_logging() -> None:
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # URLs contain the bot token


def build_app(settings: BotSettings) -> Application:
    app = Application.builder().token(settings.bot_token).build()
    app.bot_data["settings"] = settings

    private = filters.ChatType.PRIVATE
    admin = filters.Chat(settings.admin_chat_id)
    text = filters.TEXT & ~filters.COMMAND

    for name, handler in (("addslot", addslot), ("report", report), ("export", export)):
        app.add_handler(CommandHandler(name, handler, filters=admin))
    app.add_handler(MessageHandler(admin & text & filters.REPLY, admin_reply))
    app.add_handler(CommandHandler("start", start, filters=private))
    for name, handler in (("job", cmd_job), ("hr", cmd_hr), ("history", cmd_history), ("contact", cmd_contact)):
        app.add_handler(CommandHandler(name, handler, filters=private))
    app.add_handler(CallbackQueryHandler(job_list, pattern=r"^job:list$"))
    app.add_handler(CallbackQueryHandler(job_view, pattern=r"^job:view:\d+$"))
    app.add_handler(build_application_handler(private))
    app.add_handler(CallbackQueryHandler(ask_help, pattern=r"^go:ask(?::\d+)?$"))
    app.add_handler(MessageHandler(private & text, faq))
    app.add_handler(CallbackQueryHandler(decide, pattern=r"^dec:"))
    app.add_handler(CallbackQueryHandler(book, pattern=r"^slot:"))

    jobs = app.job_queue
    jobs.run_repeating(deliver_emails, interval=3, first=2)
    jobs.run_repeating(campaign, interval=3600, first=10)
    jobs.run_repeating(remind_interviews, interval=3600, first=20)
    jobs.run_daily(weekly, time(9, 0, tzinfo=TZ), days=(1,))  # 1 = Monday
    app.post_init = _set_bot_commands
    return app


def main() -> None:
    from recruit_bot.single_instance import acquire
    acquire("recruit-bot", 47231)
    configure_logging()
    settings = load_bot_settings()
    init_db(settings.db_path, faq_path=settings.faq_path)
    reset_stale_emails(settings.db_path)
    migrate_answers(settings.db_path)
    import_people(settings.prereg_path, settings.db_path)
    app = build_app(settings)
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
