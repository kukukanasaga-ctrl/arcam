# ARC Recruitment Bot

A Telegram recruitment bot (Khmer and English) with AI screening (Groq),
FAQ answers with human handoff, interview slot booking, email and Telegram
campaigns, and a Svelte admin dashboard.

## Requirements

- Python 3.11 or newer
- Node.js 20 or newer (to build and develop the admin dashboard)
- A Telegram bot token from @BotFather
- A Groq API key from https://console.groq.com/keys

## Project Layout

```text
recruit-bot/
├── .env / .env.example / .gitignore
├── bot.py                  # Telegram bot entrypoint
├── admin_server.py         # Admin API and dashboard entrypoint
├── start_bot.bat           # Windows quick start for the bot
├── start_admin.bat         # Windows quick start for the admin dashboard
├── start_services.ps1      # Start both in the background (PowerShell)
├── pyproject.toml
├── requirements.txt
├── data/
│   ├── recruit.db          # SQLite database (created at first start, gitignored)
│   ├── preregistered.csv   # Optional pre-registered list (gitignored)
│   ├── faq.md              # Official FAQ, re-read on each question
│   └── faq.md.example      # FAQ template
├── recruit_bot/
│   ├── config.py           # Paths and environment validation
│   ├── db.py               # SQLite schema and queries
│   ├── content.py          # Bilingual texts and labels
│   ├── llm.py              # Groq API client
│   ├── mailer.py           # SMTP email helper
│   ├── formatting.py       # Review cards, reports, CSV export
│   ├── jobs.py             # Campaign, reminder, and weekly jobs
│   ├── bot.py              # Bot setup and polling loop
│   ├── admin.py            # HTTP API and static file server
│   ├── single_instance.py  # Prevents two copies from running at once
│   ├── telegram_api.py     # Telegram API calls for the admin server
│   └── handlers/
│       ├── start.py        # /start, /job, /hr, /history, /contact
│       ├── apply.py        # Application flow and AI screening
│       ├── faq.py          # FAQ answers and admin replies
│       └── admin.py        # Decisions, booking, /addslot, /report, /export
├── admin/                  # Svelte 5 + Vite admin dashboard
│   ├── vite.config.js      # Vite config, proxies /api to port 8080
│   └── src/
│       ├── App.svelte
│       ├── main.js
│       ├── app.css
│       └── lib/            # Login, Overview, Applicants, Slots, Editors, ...
└── tests/
    └── test_core.py
```

## Setup

Run these steps once from the project root.

1. Create a virtual environment and install Python packages:

   ```bash
   python -m venv .venv
   .venv/Scripts/python.exe -m pip install -r requirements.txt
   ```

   On Linux or macOS, use `.venv/bin/python` instead.

2. Copy `.env.example` to `.env` and fill in your values:

   | Variable | Required for | Notes |
   | --- | --- | --- |
   | `BOT_TOKEN` | Bot | Token from @BotFather |
   | `ADMIN_CHAT_ID` | Bot | Your Telegram numeric chat ID |
   | `GROQ_API_KEY` | Bot | Groq API key |
   | `OPEN_DATE` | Bot | Format `YYYY-MM-DD` |
   | `DEADLINE` | Bot | Format `YYYY-MM-DD` |
   | `ADMIN_PASSWORD` | Admin | Login password for the dashboard |
   | `ADMIN_PORT` | Admin | Default is `8080` |
   | `GROQ_MODEL` | Bot | Default is `openai/gpt-oss-120b` |
   | `COHORTS_URL`, `SMTP_*`, `FACEBOOK_*`, `LINKEDIN_*` | Optional | Can stay empty |

3. Edit `data/faq.md` with your official answers. The bot reloads it on each
   question, so no restart is needed.

4. Build the admin dashboard:

   ```bash
   cd admin
   npm install
   npm run build
   cd ..
   ```

## Start

You can run the bot and the admin dashboard separately. Both resolve paths
from the project root, so the current folder does not matter. Use two
terminals, or the background script below.

### Start the Telegram bot

```bash
.venv/Scripts/python.exe bot.py
```

The bot starts polling Telegram. Keep the terminal open.

### Start the admin dashboard

```bash
.venv/Scripts/python.exe admin_server.py
```

Then open http://localhost:8080 and log in with `ADMIN_PASSWORD`.

### Windows quick start scripts

- Double-click `start_bot.bat` to start the bot.
- Double-click `start_admin.bat` to start the admin dashboard.
- Run `start_services.ps1` in PowerShell to start both in the background.
  Logs go to `bot.log`, `bot.err.log`, `admin.log`, and `admin.err.log`.

Note: the `.bat` files and `start_services.ps1` contain a fixed Python path
(`C:\Python315\python.exe`) and project path. Edit those paths if your setup
is different, or use the plain `python` commands above.

### Frontend development (hot reload)

```bash
cd admin
npm run dev
```

The Vite dev server shows the dashboard with live reload. It sends `/api`
requests to the admin server on port 8080, so start `admin_server.py` first.

## Bot Commands

Applicants:

- `/start` — Show the job description with Apply and Ask buttons
- `/job` — List open jobs
- `/apply` — Start the application flow
- `/cancel` — Cancel an application in progress
- `/history` — Show the status of your applications
- `/hr` — Contact HR
- `/contact` — Show contact info

Admin (only for `ADMIN_CHAT_ID`):

- `/addslot 2027-01-22 14:00` — Add an interview slot (Asia/Phnom_Penh)
- `/report` — Show application counts by source
- `/export` — Export applications as `applications.csv`
- Reply to a forwarded FAQ question to answer the applicant directly

## Tests

```bash
.venv/Scripts/python.exe -m unittest discover -s tests -v
```
