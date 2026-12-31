# Problems and fixes log

This file lists the problems we ran into while connecting the ARC Recruitment Bot to hosted Supabase, deploying the dashboard to Vercel, and deploying the admin API to Render. It also lists what we did in the past to fix or work around each problem.

## 1. Render deploy failed: `ADMIN_PASSWORD is missing. Add it to .env`

- Date: 2026-12-31 (deploy `dep-dcr47f740ujc73e7tefg`, service `srv-dcr47en40ujc73e7td90`).
- Symptom: the build succeeded, but the runtime command `python admin_server.py` exited with status 1. Render logs showed `ADMIN_PASSWORD is missing. Add it to .env` on every restart.
- Root cause: `recruit_bot/config.py` called `_require_env("ADMIN_PASSWORD")`, so the server died if the variable was not set. Render does not read `.env`; it reads the environment variables set in the Render Dashboard. None were set.
- Fix (local, uncommitted): `load_admin_settings()` now reads `ADMIN_PASSWORD` from the environment and only raises when it is missing and `ALLOW_EMPTY_ADMIN_PASSWORD` is not set. `admin_server.py` now prints a clear message and exits 1 with a hint to set the variable in the Render Dashboard. These changes are in the working tree only; the failing deploy ran commit `2b6575e`.
- What we still need to do: open the Render Dashboard and set `ADMIN_PASSWORD` (and the other variables) for the service. No env var command exists in Render CLI v2.46.1.

## 2. Render CLI cannot set environment variables

- Symptom: `render services update ... --env-var` failed with "unknown flag: --env-var". `render env` does not exist.
- Root cause: Render CLI v2.46.1 has no command for environment variables.
- Workaround: set every variable in the Render Dashboard (Environment tab) at https://dashboard.render.com/web/srv-dcr47en40ujc73e7td90. After saving, Render redeploys on its own. Alternatively, use the Render REST API (`GET`/`PUT https://api.render.com/v1/services/{serviceId}/env-vars`) with the CLI's API key from `~/.render/cli.yaml`.
- Resolved: set 18 env vars with `PUT https://api.render.com/v1/services/srv-dcr47en40ujc73e7td90/env-vars` using the CLI token. Pushed commit `f602efd`; Render auto-deployed `dep-dcr4ss3ncjis73e4abo0` and it is `live`. `GET https://recruit-admin.onrender.com/api/health` returns `{"ok": true, "db": "postgres"}` and authenticated `/api/*` endpoints return 200.

## 3. Render CLI mangles the health-check path

- Symptom: every update reported `healthCheckPath: "C:/Program Files/Git/api/health"` instead of `/api/health`.
- Root cause: Git Bash turns a leading `/api/...` into a Windows path. `--health-check-path /api/health` was converted to `C:/Program Files/Git/api/health`.
- Fix: the earlier retries in Git Bash never fixed it; they kept writing the mangled path. Running the same update from PowerShell (no MSYS path conversion) set it correctly, and `services get` confirmed `healthCheckPath: "/api/health"`. In Git Bash, use `MSYS_NO_PATHCONV=1` with the command.
- Resolved: health check path is now `/api/health` on the live service.
- Note: even with the wrong path, the build succeeded and the only runtime failure was the missing password.

## 4. Render used Python 3.14 and psycopg binary wheels

- Symptom: build downloaded `psycopg_binary-3.3.11-cp314-cp314-manylinux...` and `cffi-2.1.1-cp314...`.
- Root cause: Render picked Python 3.14.10 by default.
- Fix attempted: we changed `render.yaml` to `runtime: python 3.12`, but Render CLI rejected `python 3.12` as an invalid runtime. We removed the line so Render uses its default. The build still succeeded. If a Python version problem appears, set the runtime in the Render Dashboard.

## 5. App could not find the database (old Neon URL overrode Supabase)

- Symptom: the app read the Neon connection string instead of Supabase.
- Root cause: `.env` still had `DATABASE_URL=postgresql://...neon.tech/...` on lines 33-34, and that value overrode the Supabase URL.
- Fix: deleted those two Neon lines. App then connected to Supabase.

## 6. Database password contained special characters

- Symptom: connection failed with password errors.
- Root cause: the Supabase DB password had `@` and `?`, which break URL parsing.
- Fix: percent-encoded those characters in `DATABASE_URL` and `DATABASE_URL_UNPOOLED`. We used the session pooler on port 5432 for the unpooled URL and the transaction pooler on port 6543 for the pooled URL.

## 7. `realtime.ensure_setup` failed with `NoneType` path

- Symptom: `ensure_setup(None)` crashed because `None` was used as a path.
- Root cause: `recruit_bot/realtime.py` did `db_path or db_mod.DB_PATH` only in some places.
- Fix: changed `ensure_setup` and `status` to use `db_path or db_mod.DB_PATH`. `py_compile` passed.

## 8. Supabase Storage "Bucket not found"

- Symptom: `storage.status()` and uploads failed with "Bucket not found".
- Root cause: the bucket `uploads` did not exist yet, and the code did not detect the missing-bucket response.
- Fix: added `_is_missing_bucket(resp)` to `recruit_bot/storage.py`. It detects HTTP 400, `NoSuchBucket`, and `Bucket not found`. Used in `_ensure_bucket`, `status`, and the upload 404 path. The bucket is now created on first run.

## 9. Supabase Auth aliases were missing

- Symptom: some code looked for `SUPABASE_PUBLISHABLE_KEY` and `SUPABASE_SECRET_KEY`, which did not exist.
- Fix: added aliases. `SUPABASE_PUBLISHABLE_KEY` aliases `SUPABASE_ANON_KEY`. `SUPABASE_SECRET_KEY` aliases `SUPABASE_SERVICE_ROLE_KEY`. `SUPABASE_JWKS_URL` is now supported in `auth.py`.

## 10. Vercel frontend had no API base URL

- Symptom: the dashboard could not reach the backend, so login failed.
- Fix: set `VITE_API_BASE_URL=https://recruit-admin.onrender.com` in the Vercel project and redeployed from `admin/`.

## 11. CORS blocked the dashboard

- Symptom: browser calls from Vercel to Render were blocked.
- Fix: set `ADMIN_CORS_ORIGIN=https://recruit-admin-six.vercel.app` on Render (plus localhost variants). The allowed origins are read from that variable in `_allowed_origin()`.

## 12. Supabase config file was 505 lines of defaults

- Symptom: `supabase/config.jsonc` contained every default setting, which made diffs noisy.
- Fix: trimmed it to only the declared settings: `auth.site_url`, `additional_redirect_urls`, `enable_signup: false`, and the private `uploads` storage bucket. Pushed with `npx supabase config push --yes`.

## 13. Test `todos` table left in the database

- Symptom: a verification table stayed in the hosted database.
- Fix: created migration `20261231112852_drop_todos_check.sql` with `DROP TABLE IF EXISTS public.todos;` and pushed it. Only the 8 app tables remain: apps, handoff, jobs, messages, people, sent, settings, slots.

## 14. Supabase Realtime publication was missing tables

- Symptom: Realtime did not broadcast changes.
- Fix: `realtime.ensure_setup()` added `apps` and `messages` to `supabase_realtime` publication and added the RLS read policy for `authenticated`. Verified in `pg_publication_tables`.

## 15. Vercel Standard Deployment Protection blocked the preview

- Symptom: the public link asked for a Vercel sign-in.
- Fix: the user was told to disable it with `vercel project protection disable recruit-admin --vercel-authentication` if needed.

## What we did in the past (summary)

- Installed the Supabase CLI 3.8.0 as a devDependency and ran `supabase init` and `supabase link` to project `lstqoxqicupzzkhltkxd` ("arc").
- Created and pushed the `todos` check migration, verified it, then created and pushed the drop migration.
- Fixed `.env`: removed old Neon lines, percent-encoded the DB password, set both pooled (6543) and unpooled (5432) URLs.
- Fixed `realtime.py` and `storage.py` so the app runs against Supabase.
- Ran `init_db()`, `realtime.ensure_setup()`, and `storage.status()`; verified 8 tables and the Realtime publication.
- Added env aliases for Supabase keys.
- Linked the `admin/` folder to Vercel project `recruit-admin` and added `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY`.
- Built and deployed the dashboard to https://recruit-admin-six.vercel.app.
- Pushed Supabase Auth config: site URL, redirect URLs, signup disabled.
- Created the Render web service `recruit-admin` (free plan, Python, root `.`).
- Fixed `config.py` and `admin_server.py` so a missing password does not crash with a confusing message.
- Cleaned up temporary files from the repo root.

## 16. Vercel build lacked `VITE_API_BASE_URL`

- Date: 2026-12-31.
- Symptom: the deployed dashboard bundle had no `recruit-admin.onrender.com` URL, so `API_BASE` was empty and requests went to the Vercel origin instead of Render.
- Root cause: the Vercel project only had `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY`; `VITE_API_BASE_URL` was never saved there.
- Fix: added `VITE_API_BASE_URL=https://recruit-admin.onrender.com` to Production, Preview, and Development with `vercel env add`, then redeployed with `vercel --prod --yes`. The new bundle contains the Render URL.

## Current status (2026-12-31)

- Render admin API `recruit-admin`: live at https://recruit-admin.onrender.com (deploy `dep-dcr4ss3ncjis73e4abo0`, commit `f602efd`). `/api/health` returns `{"ok": true, "db": "postgres"}`.
- Vercel dashboard: live at https://recruit-admin-six.vercel.app, rebuilt with the Render API base URL. CORS from that origin returns 204/200.
- Telegram bot: running locally in the background (`python bot.py`, logs in `%TEMP%\recruit-bot*.log`). Not on Render.
- Still optional / open:
  - Run the bot 24/7 on Render as a paid worker (`recruit-bot` in `render.yaml`) if the PC cannot stay on.
  - `ADMIN_AUTH_EMAILS` is unset in Render, so any authenticated Supabase user can sign in (signup is disabled).
  - Tracked log files (`bot.log`, `bot.err.log`, etc.) contain old bot-token URLs; rotate the bot token and purge/untrack them.
  - Update `render.yaml` with `SUPABASE_SERVICE_ROLE_KEY` alias and `SUPABASE_JWKS_URL` (only used as reference; the live service was created via CLI).
