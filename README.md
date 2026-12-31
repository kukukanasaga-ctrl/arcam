# ARC Recruitment Bot

A Telegram recruitment bot (Khmer and English) with AI screening (Groq),
FAQ answers with human handoff, interview slot booking, email and Telegram
campaigns, and a Svelte admin dashboard.

## Requirements

- Python 3.11 or newer
- Node.js 20 or newer (to build and develop the admin dashboard)
- A Telegram bot token from @BotFather
- A Groq API key from https://console.groq.com/keys
- Optional for deployment: accounts on Supabase, Render, and Vercel

## Project Layout

```text
recruit-bot/
├── .env / .env.example / .gitignore
├── bot.py                  # Telegram bot entrypoint
├── admin_server.py         # Admin API and dashboard entrypoint
├── start_bot.bat           # Windows quick start for the bot
├── start_admin.bat         # Windows quick start for the admin dashboard
├── start_services.ps1      # Start both in the background (PowerShell)
├── render.yaml             # Render Blueprint (admin API + bot worker)
├── pyproject.toml
├── requirements.txt
├── data/
│   ├── recruit.db          # SQLite database (created at first start, gitignored)
│   ├── preregistered.csv   # Optional pre-registered list (gitignored)
│   ├── faq.md              # Official FAQ, re-read on each question
│   └── faq.md.example      # FAQ template
├── recruit_bot/
│   ├── config.py           # Paths and environment validation
│   ├── db.py               # SQLite/Postgres schema and queries
│   ├── auth.py             # Supabase Auth token check
│   ├── storage.py          # Supabase Storage archive helpers
│   ├── realtime.py         # Supabase Realtime setup and status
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
│   ├── vercel.json         # Vercel build settings for the dashboard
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
   | `DATABASE_URL` | Optional | Supabase Postgres pooled URL. Empty means local SQLite |
   | `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY` | Optional | Supabase Auth, Storage, and Realtime |
   | `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY` | Optional | Public values for the dashboard build |
   | `ADMIN_CORS_ORIGIN` | Optional | Browser origins allowed to call the admin API |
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

## Deploy (Supabase + Render + Vercel)

Services used:

- **Supabase** — Postgres database, Auth, Storage, and Realtime.
- **Render** — `recruit-admin` web service (admin API) and `recruit-bot` worker (Telegram polling and scheduled jobs).
- **Vercel** — static Svelte admin dashboard (`admin/`), which calls the Render admin API.

Local use does not change. When `DATABASE_URL` is set, the default database path
uses Postgres instead of `data/recruit.db`. Tests always use SQLite.

### 1. Create the Supabase project

1. Create a project at https://supabase.com.
2. Open **Connect** (or **Project Settings > Database**) and copy both strings:
   - **Transaction pooler** (port `6543`) → `DATABASE_URL`
   - **Direct connection** (port `5432`) → `DATABASE_URL_UNPOOLED`
   Add `?sslmode=require` if it is missing.
3. Open **Project Settings > API Keys** and copy:
   - Project URL → `SUPABASE_URL`
   - `anon` / publishable key → `SUPABASE_ANON_KEY`
   - `service_role` / secret key → `SUPABASE_SERVICE_ROLE_KEY`
   - `SUPABASE_JWT_SECRET` is only needed for old projects that sign tokens
     with HS256. New projects use JWKS (ES256) and need no extra value.
4. Set `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` to the same URL and
   anon key (public values used by the dashboard build).

### 2. Supabase services used by the app

- **Auth**: Go to **Authentication > Users** and add an admin user (email and
  password). Turn off public sign-up in **Authentication > Providers > Email**
  if you want only invited admins. The dashboard's “Supabase account” tab uses
  this user.
- **Storage**: The app uses a private bucket named `uploads` (change with
  `SUPABASE_STORAGE_BUCKET`). The admin server creates it automatically on the
  first export or status check. Archived CSV exports go to `exports/`.
- **Realtime**: On startup, the admin server adds `apps` and `messages` to the
  `supabase_realtime` publication and adds a read policy for signed-in users.
  Live updates in the dashboard work when you log in with a Supabase account.
  The admin password login still works for API calls, but not for live updates.
- **Postgres**: Tables are created at startup. Existing data from a local
  `data/recruit.db` is not copied automatically.

The admin API serves `/api/supabase/status` to check all four services.

### Move data from Neon (optional)

```bash
pg_dump "$NEON_DATABASE_URL" --no-owner --no-privileges > recruit.sql
psql "$SUPABASE_DB_URL" -f recruit.sql
```

Use the direct (port `5432`) strings for this step. Then point `DATABASE_URL`
and `DATABASE_URL_UNPOOLED` at Supabase.

### 3. Deploy the backend on Render

1. Push this repository to GitHub.
2. In the Render Dashboard, choose **New > Blueprint** and select the repo.
   `render.yaml` defines the `recruit-admin` web service and the `recruit-bot`
   worker.
3. Fill in the secret environment variables that Render asks for:
   `DATABASE_URL`, `DATABASE_URL_UNPOOLED`, `SUPABASE_URL`,
   `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `ADMIN_PASSWORD`,
   `BOT_TOKEN`, `ADMIN_CHAT_ID`, `GROQ_API_KEY`, `OPEN_DATE`, `DEADLINE`, and
   the optional SMTP or social values you need. Use the same `DATABASE_URL` for
   both services.
4. After the Vercel deploy gives you a URL, set `ADMIN_CORS_ORIGIN` on the
   admin service to that origin, for example `https://your-app.vercel.app`.
   Add several origins separated by commas. The admin API serves `/api/health`
   for Render health checks.
5. Render sets `PORT`; the admin server uses it automatically.

Notes:

- A free Render web service sleeps after 15 idle minutes. The first request
  after sleep takes about one minute.
- Background workers need a paid instance on Render (Starter plan).
- The Connectors page writes values to the `.env` file. On Render this file is
  temporary and is lost on redeploy. Set those values in the Render Dashboard
  environment variables instead.

### 4. Deploy the dashboard on Vercel

1. In Vercel, choose **Add New Project** and import the repo.
2. Set **Root Directory** to `admin`. The framework is Vite, from
   `admin/vercel.json`.
3. Add these environment variables for Production and Preview:
   - `VITE_API_BASE_URL` — URL of the `recruit-admin` Render service, for
     example `https://recruit-admin.onrender.com`
   - `VITE_SUPABASE_URL` — your Supabase project URL
   - `VITE_SUPABASE_ANON_KEY` — your Supabase anon / publishable key
4. Deploy. Then put the Vercel URL in `ADMIN_CORS_ORIGIN` on Render and
   redeploy the admin service if you did not set it yet.

### Run locally against Supabase (optional)

Put the Supabase strings in `.env` as `DATABASE_URL`, `DATABASE_URL_UNPOOLED`,
`SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, and the two
`VITE_SUPABASE_*` values. Start the bot and admin server as usual.

## Tests

```bash
.venv/Scripts/python.exe -m unittest discover -s tests -v
```
