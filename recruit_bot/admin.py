"""HTTP API and static server for the Svelte admin dashboard."""

from dataclasses import replace
from datetime import datetime
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import os
import re
import threading
import time
from urllib.parse import parse_qs, unquote, urlparse

from recruit_bot import realtime as supabase_realtime
from recruit_bot import storage as supabase_storage
from recruit_bot.config import AdminSettings, TZ, load_admin_settings, update_env_file
from recruit_bot.content import EMAIL_RE, FIELD_LABELS
from recruit_bot.db import (
    add_slot,
    connect,
    create_job,
    decide_app,
    delete_job,
    delete_slot,
    faq_warnings,
    format_faq_markdown,
    get_faq_payload,
    get_job,
    get_job_payload,
    get_open_slots,
    get_overview,
    get_queued_email,
    init_db,
    list_apps,
    list_jobs,
    list_message_threads,
    list_slot_candidates,
    log_message,
    mark_messages_read,
    list_slots,
    normalize_faq_data,
    queue_email,
    save_faq_meta,
    save_job_payload,
    schedule_interview,
    set_job_active,
    update_job,
    update_job_faq,
    write_text_atomic,
)
from recruit_bot.mailer import send_email
from recruit_bot.formatting import export_csv_bytes
from recruit_bot.telegram_api import (
    build_slot_reply_markup,
    decision_message_text,
    get_bot_username,
    send_telegram_message,
)

log = logging.getLogger("recruit.admin")

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".json": "application/json",
    ".map": "application/json",
}
_DECIDE_RE = re.compile(r"^/api/apps/(\d+)/decide$")
_JOB_ID_RE = re.compile(r"^/api/jobs/(\d+)$")
_JOB_FAQ_RE = re.compile(r"^/api/jobs/(\d+)/faq$")
_SLOT_ID_RE = re.compile(r"^/api/slots/(\d+)$")
_CONNECTOR_RE = re.compile(r"^/api/connectors/([a-z]+)$")

CONNECTOR_FIELDS: dict[str, list[dict]] = {
    "telegram": [
        {"key": "BOT_TOKEN", "label": "Bot token", "type": "password", "required": True},
    ],
    "email": [
        {"key": "SMTP_HOST", "label": "SMTP host", "type": "text", "required": True, "placeholder": "smtp.gmail.com"},
        {"key": "SMTP_USER", "label": "Sender email / SMTP username", "type": "text", "required": True},
        {"key": "SMTP_PASS", "label": "SMTP password or app password", "type": "password", "required": True},
    ],
    "facebook": [
        {"key": "FACEBOOK_ACCESS_TOKEN", "label": "Page access token", "type": "password", "required": True},
        {"key": "FACEBOOK_PAGE_ID", "label": "Page ID (optional)", "type": "text", "required": False},
    ],
    "linkedin": [
        {"key": "LINKEDIN_ACCESS_TOKEN", "label": "Access token", "type": "password", "required": True},
        {"key": "LINKEDIN_ORGANIZATION_ID", "label": "Organization ID (optional)", "type": "text", "required": False},
    ],
}
def _supabase_status(settings: AdminSettings) -> dict:
    """Check each Supabase service the app is wired to."""
    db_status = {
        "configured": True,
        "ok": False,
        "engine": "postgres" if _env_get("DATABASE_URL") else "sqlite",
    }
    try:
        with connect(settings.db_path) as conn:
            conn.execute("SELECT 1")
        db_status["ok"] = True
    except Exception as exc:  # pragma: no cover - depends on database
        db_status["detail"] = str(exc)[:200]
    return {
        "postgres": db_status,
        "objectStorage": supabase_storage.status(),
        "realtime": supabase_realtime.status(settings.db_path),
    }


_write_lock = threading.Lock()


def _interview_message(name: str, job_title: str, at: str) -> str:
    greeting = f"Hello {name.strip()}," if name and name.strip() else "Hello,"
    role = f" for the {job_title} role" if job_title else ""
    return (
        f"{greeting}\n\n"
        f"Thank you for your application. We are pleased to invite you to an interview{role}.\n\n"
        f"Interview time: {at} (Phnom Penh time, GMT+7)\n\n"
        f"Please reply to this message to confirm that you can attend. "
        f"If this time does not work for you, reply and we will help you find another time.\n\n"
        f"Best regards,\nARC Recruitment Team"
    )


def _on_render() -> bool:
    """Render blocks outbound SMTP on free services; email is relayed by the bot."""
    return bool(os.getenv("RENDER") or os.getenv("RENDER_SERVICE_ID"))


def _send_interview_email(
    settings: AdminSettings, to: str, subject: str, body: str
) -> tuple[bool, str]:
    if not to or not EMAIL_RE.match(to):
        return False, "No valid email address on file."
    if not (settings.smtp_host and settings.smtp_user and settings.smtp_pass):
        return False, "SMTP is not configured in .env (SMTP_HOST, SMTP_USER, SMTP_PASS)."
    if _on_render():
        try:
            email_id = queue_email(to, subject, body, settings.db_path)
        except Exception:
            log.exception("could not queue interview email")
            return False, "Could not queue email for delivery."
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            item = get_queued_email(email_id, settings.db_path)
            if item and item["status"] == "sent":
                return True, ""
            if item and item["status"] == "failed":
                log.error("queued interview email #%s failed: %s", email_id, item["error"])
                return False, "Could not send email. Check the SMTP settings."
            time.sleep(0.4)
        # Still pending: the bot will deliver it as soon as it is running.
        return True, ""
    try:
        send_email(to, subject, body, settings)
        return True, ""
    except Exception:
        log.exception("interview email failed")
        return False, "Could not send email. Check the SMTP settings."


def _env_get(name: str, fallback: str = "") -> str:
    value = os.getenv(name)
    if value is not None and value.strip():
        return value.strip()
    return fallback


def _effective_settings(settings: AdminSettings) -> AdminSettings:
    """Settings with the latest credentials from .env / process env."""
    return replace(
        settings,
        bot_token=_env_get("BOT_TOKEN", settings.bot_token),
        smtp_host=_env_get("SMTP_HOST", settings.smtp_host),
        smtp_user=_env_get("SMTP_USER", settings.smtp_user),
        smtp_pass=_env_get("SMTP_PASS", settings.smtp_pass),
    )


def _connectors(settings: AdminSettings) -> list[dict]:
    """Connection status for the apps and channels this workspace can use."""
    bot_token = _env_get("BOT_TOKEN", settings.bot_token)
    smtp_host = _env_get("SMTP_HOST", settings.smtp_host)
    smtp_user = _env_get("SMTP_USER", settings.smtp_user)
    smtp_pass = _env_get("SMTP_PASS", settings.smtp_pass)
    fb_token = _env_get("FACEBOOK_ACCESS_TOKEN")
    fb_page = _env_get("FACEBOOK_PAGE_ID")
    li_token = _env_get("LINKEDIN_ACCESS_TOKEN")
    li_org = _env_get("LINKEDIN_ORGANIZATION_ID")

    email_ready = bool(smtp_host and smtp_user and smtp_pass)
    email_account = ""
    if smtp_user:
        email_account = smtp_user
        if smtp_host:
            email_account += f" via {smtp_host}"
    elif smtp_host:
        email_account = f"{smtp_host} (login missing)"

    base = [
        {
            "id": "telegram",
            "name": "Telegram",
            "description": "Bot messages, FAQ handoff, interview slots, and applicant alerts.",
            "connected": bool(bot_token),
            "account": "Bot token is set" if bot_token else "",
            "env": ["BOT_TOKEN"],
        },
        {
            "id": "email",
            "name": "Email (SMTP)",
            "description": "Campaign emails and interview invitation emails.",
            "connected": email_ready,
            "account": email_account if email_ready else "",
            "env": ["SMTP_HOST", "SMTP_USER", "SMTP_PASS"],
        },
        {
            "id": "facebook",
            "name": "Facebook",
            "description": "Facebook page connection for future campaigns and lead capture.",
            "connected": bool(fb_token),
            "account": f"Page {fb_page}" if fb_token and fb_page else ("Access token is set" if fb_token else ""),
            "env": ["FACEBOOK_ACCESS_TOKEN", "FACEBOOK_PAGE_ID"],
        },
        {
            "id": "linkedin",
            "name": "LinkedIn",
            "description": "LinkedIn organization connection for future job posts and lead capture.",
            "connected": bool(li_token),
            "account": (
                f"Organization {li_org}"
                if li_token and li_org
                else ("Access token is set" if li_token else "")
            ),
            "env": ["LINKEDIN_ACCESS_TOKEN", "LINKEDIN_ORGANIZATION_ID"],
        },
    ]
    for item in base:
        item["fields"] = CONNECTOR_FIELDS.get(item["id"], [])
    return base


def _job_summary(job: dict) -> dict:
    fields = job.get("fields") or {}
    return {
        "id": job["id"],
        "title": job["title"],
        "company": str(fields.get("company", "") or ""),
        "location": str(fields.get("location", "") or ""),
        "is_active": job["is_active"],
        "job_mode": job["job_mode"],
        "app_count": job["app_count"],
        "faq_warnings": job["faq_warnings"],
        "updated_at": job["updated_at"],
    }


def make_handler(settings: AdminSettings) -> type[BaseHTTPRequestHandler]:
    """Create a request handler class bound to the provided AdminSettings."""
    dist_resolved = settings.dist_dir.resolve()

    class AdminHandler(BaseHTTPRequestHandler):
        def _allowed_origin(self) -> str:
            origin = (self.headers.get("Origin") or "").strip()
            if not origin:
                return ""
            allowed = [
                item.strip()
                for item in _env_get("ADMIN_CORS_ORIGIN").split(",")
                if item.strip()
            ]
            if "*" in allowed:
                return "*"
            return origin if origin in allowed else ""

        def _send_cors_headers(self) -> None:
            origin = self._allowed_origin()
            if not origin:
                return
            self.send_header("Access-Control-Allow-Origin", origin)
            if origin != "*":
                self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Admin-Key, X-Admin-Email")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            self._send_cors_headers()
            self.send_header("Content-Length", "0")
            self.end_headers()

        def send_json(self, code: int, payload: dict) -> None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self._send_cors_headers()
            self.end_headers()
            self.wfile.write(data)

        def _is_authed(self) -> bool:
            provided = self.headers.get("X-Admin-Key", "")
            if not (settings.password and provided and hmac.compare_digest(provided, settings.password)):
                return False
            allowed = [item.strip().lower() for item in settings.admin_email.split(",") if item.strip()]
            if allowed:
                email = (self.headers.get("X-Admin-Email") or "").strip().lower()
                if email not in allowed:
                    return False
            return True

        def _read_json_body(self, max_bytes: int = 100_000) -> tuple[dict | None, tuple[int, str] | None]:
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return None, (400, "Bad request.")
            if length > max_bytes:
                return None, (413, "Too large.")
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except Exception:
                return None, (400, "Bad request.")
            if not isinstance(body, dict):
                return None, (400, "Bad request.")
            return body, None

        def _require_auth(self) -> bool:
            if not self._is_authed():
                self.send_json(401, {"error": "Wrong email or password."})
                return False
            return True

        def _enrich_job(self, job: dict) -> dict:
            return {
                **job,
                "max_job_len": settings.max_job_len,
                "max_faq_len": settings.max_faq_len,
            }

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            query = parse_qs(parsed.query)

            if path == "/api/health":
                engine = "postgres" if _env_get("DATABASE_URL") else "sqlite"
                return self.send_json(200, {"ok": True, "db": engine})

            if path == "/api/supabase/status":
                if not self._require_auth():
                    return
                return self.send_json(200, {"services": _supabase_status(settings)})

            if path == "/api/exports":
                if not self._require_auth():
                    return
                try:
                    exports = supabase_storage.list_exports()
                except Exception:
                    log.exception("list exports failed")
                    return self.send_json(502, {"error": "Object storage is unavailable."})
                return self.send_json(200, {"exports": exports, "configured": supabase_storage.is_configured()})

            if path == "/api/overview":
                if not self._require_auth():
                    return
                overview = get_overview(settings.db_path, settings.open_date, settings.deadline)
                if not overview["job_warnings"] and not overview["counts"]["total_jobs"]:
                    faq_text = settings.faq_path.read_text(encoding="utf-8") if settings.faq_path.exists() else ""
                    overview["faq_warnings"] = faq_warnings(faq_text)
                else:
                    overview["faq_warnings"] = [
                        f"{jw['title']}: {jw['warnings'][0]}"
                        for jw in overview["job_warnings"]
                        if jw["warnings"]
                    ]
                overview["telegram_ready"] = bool(settings.bot_token)
                overview["bot_username"] = get_bot_username(
                    _env_get("BOT_TOKEN", settings.bot_token)
                )
                return self.send_json(200, overview)

            if path == "/api/jobs":
                if not self._require_auth():
                    return
                jobs = list_jobs(settings.db_path)
                return self.send_json(
                    200,
                    {
                        "jobs": [_job_summary(j) for j in jobs],
                        "max_job_len": settings.max_job_len,
                        "max_faq_len": settings.max_faq_len,
                    },
                )

            job_match = _JOB_ID_RE.match(path)
            if job_match:
                if not self._require_auth():
                    return
                job = get_job(int(job_match.group(1)), settings.db_path)
                if not job:
                    return self.send_json(404, {"error": "Job not found."})
                return self.send_json(200, self._enrich_job(job))

            if path == "/api/connectors":
                if not self._require_auth():
                    return
                return self.send_json(200, {"connectors": _connectors(settings)})

            if path == "/api/messages":
                if not self._require_auth():
                    return
                threads = list_message_threads(settings.db_path)
                return self.send_json(200, {"threads": threads})

            if path == "/api/slots":
                if not self._require_auth():
                    return
                now = datetime.now(TZ).strftime("%Y-%m-%d %H:%M")
                return self.send_json(
                    200,
                    {
                        "now": now,
                        "slots": list_slots(settings.db_path),
                        "applicants": list_slot_candidates(settings.db_path),
                    },
                )

            if path == "/api/apps":
                if not self._require_auth():
                    return
                status = (query.get("status") or [""])[0].strip().lower()
                source = (query.get("source") or [""])[0].strip()
                q = (query.get("q") or [""])[0]
                raw_job_id = (query.get("job_id") or [""])[0].strip()
                job_id = int(raw_job_id) if raw_job_id.isdigit() else None
                apps = list_apps(settings.db_path, status=status, source=source, query=q, job_id=job_id)
                all_apps = list_apps(settings.db_path)
                sources = sorted({a["source"] for a in all_apps if a["source"]})
                jobs = [{"id": j["id"], "title": j["title"], "is_active": j["is_active"]} for j in list_jobs(settings.db_path)]
                open_slots = get_open_slots(settings.db_path)
                return self.send_json(
                    200,
                    {
                        "apps": apps,
                        "sources": sources,
                        "jobs": jobs,
                        "open_slots": len(open_slots),
                        "fields": [{"key": k, "label": lbl} for k, lbl in FIELD_LABELS],
                        "telegram_ready": bool(settings.bot_token),
                    },
                )

            if path == "/api/apps/export":
                if not self._require_auth():
                    return
                data = export_csv_bytes(settings.db_path)
                archive_key = ""
                try:
                    archive_key = supabase_storage.archive_export_csv(data) or ""
                except Exception:
                    log.exception("export archive upload failed")
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="applications.csv"')
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                if archive_key:
                    self.send_header("X-Export-Archive", archive_key)
                self._send_cors_headers()
                self.send_header("Access-Control-Expose-Headers", "X-Export-Archive, Content-Disposition")
                self.end_headers()
                self.wfile.write(data)
                return

            # Legacy single-job endpoints kept for compatibility
            if path == "/api/job":
                if not self._require_auth():
                    return
                payload = get_job_payload(settings.db_path)
                payload["max"] = settings.max_job_len
                return self.send_json(200, payload)

            if path == "/api/faq":
                if not self._require_auth():
                    return
                payload = get_faq_payload(settings.faq_path, settings.db_path)
                payload["max"] = settings.max_faq_len
                payload["warnings"] = faq_warnings(payload["content"])
                return self.send_json(200, payload)

            return self._serve_static(path)

        def do_PUT(self) -> None:
            path = urlparse(self.path).path

            faq_match = _JOB_FAQ_RE.match(path)
            if faq_match:
                if not self._require_auth():
                    return
                body, err = self._read_json_body()
                if err:
                    return self.send_json(err[0], {"error": err[1]})
                mode = str(body.get("mode", "structured")).strip().lower()
                if mode not in ("structured", "raw"):
                    return self.send_json(400, {"error": "Invalid editor mode."})
                job_id = int(faq_match.group(1))
                with _write_lock:
                    job, save_err = update_job_faq(
                        job_id=job_id,
                        db_path=settings.db_path,
                        mode=mode,
                        content=str(body.get("content", "")),
                        fields=body.get("fields"),
                        items=body.get("items"),
                        max_len=settings.max_faq_len,
                        mirror_faq_path=settings.faq_path,
                    )
                if save_err == "not_found":
                    return self.send_json(404, {"error": "Job not found."})
                if save_err:
                    return self.send_json(400, {"error": save_err})
                log.info("job #%s faq updated (mode=%s, %s chars)", job_id, mode, len(job["faq_content"]))
                return self.send_json(200, self._enrich_job(job))

            job_match = _JOB_ID_RE.match(path)
            if job_match:
                if not self._require_auth():
                    return
                body, err = self._read_json_body()
                if err:
                    return self.send_json(err[0], {"error": err[1]})
                job_id = int(job_match.group(1))
                if set(body.keys()) == {"is_active"}:
                    with _write_lock:
                        job, save_err = set_job_active(
                            job_id, bool(body.get("is_active")), settings.db_path
                        )
                    if save_err == "not_found":
                        return self.send_json(404, {"error": "Job not found."})
                    log.info("job #%s active=%s", job_id, job["is_active"])
                    return self.send_json(200, self._enrich_job(job))
                mode = str(body.get("mode", "structured")).strip().lower()
                if mode not in ("structured", "raw"):
                    return self.send_json(400, {"error": "Invalid editor mode."})
                is_active = body.get("is_active") if "is_active" in body else None
                title = str(body["title"]) if "title" in body and body["title"] is not None else None
                with _write_lock:
                    job, save_err = update_job(
                        job_id=job_id,
                        db_path=settings.db_path,
                        mode=mode,
                        description=str(body.get("description", "")),
                        fields=body.get("fields"),
                        title=title,
                        is_active=is_active,
                        max_len=settings.max_job_len,
                        mirror_faq_path=settings.faq_path,
                    )
                if save_err == "not_found":
                    return self.send_json(404, {"error": "Job not found."})
                if save_err:
                    return self.send_json(400, {"error": save_err})
                log.info("job #%s updated (mode=%s, active=%s)", job_id, mode, job["is_active"])
                return self.send_json(200, self._enrich_job(job))

            if path == "/api/job":
                if not self._require_auth():
                    return
                body, err = self._read_json_body()
                if err:
                    return self.send_json(err[0], {"error": err[1]})
                mode = str(body.get("mode", "raw")).strip().lower()
                if mode not in ("structured", "raw"):
                    return self.send_json(400, {"error": "Invalid editor mode."})
                with _write_lock:
                    payload, save_err = save_job_payload(
                        mode=mode,
                        description=str(body.get("description", "")),
                        fields=body.get("fields"),
                        max_len=settings.max_job_len,
                        db_path=settings.db_path,
                    )
                if save_err:
                    return self.send_json(400, {"error": save_err})
                payload["max"] = settings.max_job_len
                return self.send_json(200, payload)

            if path == "/api/faq":
                if not self._require_auth():
                    return
                body, err = self._read_json_body()
                if err:
                    return self.send_json(err[0], {"error": err[1]})
                mode = str(body.get("mode", "raw")).strip().lower()
                if mode not in ("structured", "raw"):
                    return self.send_json(400, {"error": "Invalid editor mode."})
                existing_jobs = list_jobs(settings.db_path)
                if existing_jobs:
                    with _write_lock:
                        job, save_err = update_job_faq(
                            job_id=existing_jobs[0]["id"],
                            db_path=settings.db_path,
                            mode=mode,
                            content=str(body.get("content", "")),
                            fields=body.get("fields"),
                            items=body.get("items"),
                            max_len=settings.max_faq_len,
                            mirror_faq_path=settings.faq_path,
                        )
                    if save_err:
                        return self.send_json(400, {"error": save_err})
                    return self.send_json(
                        200,
                        {
                            "id": job["id"],
                            "content": job["faq_content"],
                            "fields": job["faq_fields"],
                            "items": job["faq_items"],
                            "mode": job["faq_mode"],
                            "has_fields": job["has_faq_fields"],
                            "max": settings.max_faq_len,
                            "warnings": job["faq_warnings"],
                        },
                    )
                if mode == "structured":
                    data = normalize_faq_data({"fields": body.get("fields"), "items": body.get("items")})
                    content = format_faq_markdown(data)
                    if len(content) > settings.max_faq_len:
                        return self.send_json(400, {"error": f"Too long. Max {settings.max_faq_len} characters."})
                    with _write_lock:
                        write_text_atomic(settings.faq_path, content + ("\n" if content else ""))
                        save_faq_meta("structured", data, settings.db_path)
                else:
                    content = str(body.get("content", "")).replace("\r\n", "\n").strip()
                    if len(content) > settings.max_faq_len:
                        return self.send_json(400, {"error": f"Too long. Max {settings.max_faq_len} characters."})
                    with _write_lock:
                        write_text_atomic(settings.faq_path, content + ("\n" if content else ""))
                        save_faq_meta("raw", None, settings.db_path)
                payload = get_faq_payload(settings.faq_path, settings.db_path)
                payload["max"] = settings.max_faq_len
                payload["warnings"] = faq_warnings(payload["content"])
                return self.send_json(200, payload)

            return self.send_json(404, {"error": "Not found."})

        def do_POST(self) -> None:
            path = urlparse(self.path).path

            if path == "/api/jobs":
                if not self._require_auth():
                    return
                body, err = self._read_json_body()
                if err:
                    return self.send_json(err[0], {"error": err[1]})
                mode = str(body.get("mode", "structured")).strip().lower()
                if mode not in ("structured", "raw"):
                    return self.send_json(400, {"error": "Invalid editor mode."})
                with _write_lock:
                    job, create_err = create_job(
                        db_path=settings.db_path,
                        title=str(body.get("title", "")),
                        mode=mode,
                        fields=body.get("fields"),
                        description=str(body.get("description", "")),
                        is_active=bool(body.get("is_active", True)),
                        max_len=settings.max_job_len,
                        mirror_faq_path=settings.faq_path,
                    )
                if create_err:
                    return self.send_json(400, {"error": create_err})
                log.info("created job #%s (%s)", job["id"], job["title"])
                return self.send_json(201, self._enrich_job(job))

            if path == "/api/slots":
                if not self._require_auth():
                    return
                body, err = self._read_json_body(max_bytes=4096)
                if err:
                    return self.send_json(err[0], {"error": err[1]})
                try:
                    at = datetime.strptime(str(body.get("at", "")).strip(), "%Y-%m-%d %H:%M").strftime(
                        "%Y-%m-%d %H:%M"
                    )
                except ValueError:
                    return self.send_json(400, {"error": "Use date and time format: 2027-01-22 14:00"})
                with _write_lock:
                    slot, add_err = add_slot(at, settings.db_path)
                if add_err == "exists":
                    return self.send_json(409, {"error": "This slot already exists."})
                log.info("slot #%s added (%s)", slot["id"], at)
                return self.send_json(201, slot)

            conn_match = _CONNECTOR_RE.match(path)
            if conn_match:
                if not self._require_auth():
                    return
                conn_id = conn_match.group(1)
                field_defs = CONNECTOR_FIELDS.get(conn_id)
                if not field_defs:
                    return self.send_json(404, {"error": "Connector not found."})
                body, err = self._read_json_body(max_bytes=8192)
                if err:
                    return self.send_json(err[0], {"error": err[1]})
                raw_fields = body.get("fields") if isinstance(body.get("fields"), dict) else body
                updates: dict[str, str] = {}
                for fdef in field_defs:
                    key = fdef["key"]
                    value = str(raw_fields.get(key, "") or "").strip()
                    if fdef["required"] and not value:
                        if _env_get(key):
                            continue  # keep the saved value
                        return self.send_json(400, {"error": f"{fdef['label']} is required."})
                    if value:
                        updates[key] = value
                    elif not fdef["required"] and key in raw_fields:
                        updates[key] = ""
                if not updates:
                    return self.send_json(400, {"error": "Fill in at least one field."})
                # Required fields that are not in the form keep their old value.
                with _write_lock:
                    update_env_file(updates, settings.env_path)
                log.info("connector %s credentials updated", conn_id)
                return self.send_json(200, {"connectors": _connectors(settings)})

            if path == "/api/interviews":
                if not self._require_auth():
                    return
                body, err = self._read_json_body(max_bytes=20000)
                if err:
                    return self.send_json(err[0], {"error": err[1]})
                try:
                    at = datetime.strptime(str(body.get("at", "")).strip(), "%Y-%m-%d %H:%M").strftime(
                        "%Y-%m-%d %H:%M"
                    )
                except ValueError:
                    return self.send_json(400, {"error": "Use date and time format: 2027-01-22 14:00"})
                raw_ids = body.get("app_ids")
                if not isinstance(raw_ids, list) or not raw_ids:
                    return self.send_json(400, {"error": "Select at least one applicant."})
                app_ids = []
                for value in raw_ids:
                    try:
                        app_ids.append(int(value))
                    except (TypeError, ValueError):
                        continue
                if not app_ids:
                    return self.send_json(400, {"error": "Select at least one applicant."})
                eff_settings = _effective_settings(settings)
                results = []
                for app_id in app_ids:
                    with _write_lock:
                        info, sched_err = schedule_interview(app_id, at, settings.db_path)
                    if sched_err:
                        reason = (
                            "Application not found."
                            if sched_err == "not_found"
                            else "This applicant has no Telegram chat."
                        )
                        results.append({"app_id": app_id, "ok": False, "error": reason})
                        continue
                    message = _interview_message(info["name"], info["job_title"], at)
                    subject = f"Interview invitation: {info['job_title'] or 'ARC Recruitment'} — {at}"
                    tg_ok, tg_err = send_telegram_message(
                        eff_settings.bot_token, int(info["chat_id"]), message
                    )
                    mail_ok, mail_err = _send_interview_email(
                        eff_settings, info["email"], subject, message
                    )
                    results.append(
                        {
                            "app_id": app_id,
                            "ok": True,
                            "slot_id": info["slot_id"],
                            "at": at,
                            "name": info["name"],
                            "email": info["email"],
                            "telegram_sent": tg_ok,
                            "telegram_error": "" if tg_ok else tg_err,
                            "email_sent": mail_ok,
                            "email_error": "" if mail_ok else mail_err,
                        }
                    )
                    log.info(
                        "interview scheduled app #%s at %s (tg=%s mail=%s)",
                        app_id,
                        at,
                        tg_ok,
                        mail_ok,
                    )
                return self.send_json(200, {"at": at, "results": results})

            if path == "/api/messages/reply":
                if not self._require_auth():
                    return
                body, err = self._read_json_body(max_bytes=4096)
                if err:
                    return self.send_json(err[0], {"error": err[1]})
                try:
                    chat_id = int(body.get("chat_id"))
                except (TypeError, ValueError):
                    return self.send_json(400, {"error": "chat_id is required."})
                text = str(body.get("text", "")).strip()
                if not text:
                    return self.send_json(400, {"error": "Message cannot be empty."})
                eff_settings = _effective_settings(settings)
                tg_ok, tg_err = send_telegram_message(eff_settings.bot_token, chat_id, text)
                if tg_ok:
                    log_message(settings.db_path, chat_id, "out", text, user_name="Admin")
                    mark_messages_read(settings.db_path, chat_id)
                if not tg_ok:
                    return self.send_json(400, {"error": tg_err or "Could not send message."})
                return self.send_json(200, {"sent": True})

            if path == "/api/messages/read":
                if not self._require_auth():
                    return
                body, err = self._read_json_body(max_bytes=1024)
                if err:
                    return self.send_json(err[0], {"error": err[1]})
                try:
                    chat_id = int(body.get("chat_id"))
                except (TypeError, ValueError):
                    return self.send_json(400, {"error": "chat_id is required."})
                mark_messages_read(settings.db_path, chat_id)
                return self.send_json(200, {"ok": True})

            match = _DECIDE_RE.match(path)
            if not match:
                return self.send_json(404, {"error": "Not found."})
            if not self._require_auth():
                return
            body, err = self._read_json_body(max_bytes=4096)
            if err:
                return self.send_json(err[0], {"error": err[1]})
            app_id = int(match.group(1))
            choice = str(body.get("choice", "")).strip().lower()
            if choice not in ("yes", "no"):
                return self.send_json(400, {"error": "Choice must be 'yes' or 'no'."})

            slots = get_open_slots(settings.db_path) if choice == "yes" else []
            if choice == "yes" and not slots:
                return self.send_json(
                    409,
                    {"error": "Add interview slots first via Telegram (/addslot 2027-01-22 14:00)."},
                )

            with _write_lock:
                app_row, err_code = decide_app(settings.db_path, app_id=app_id, choice=choice)

            if err_code == "not_found":
                return self.send_json(404, {"error": "Application not found."})
            if err_code == "already_decided":
                return self.send_json(409, {"error": "Application was already decided.", "app": app_row})

            notified = False
            warning = ""
            if app_row and app_row.get("chat_id"):
                markup = build_slot_reply_markup(slots) if choice == "yes" else None
                text = decision_message_text(
                    choice, app_row["name"], settings.cohorts_url, app_row.get("job_title", "")
                )
                notified, send_err = send_telegram_message(
                    settings.bot_token, int(app_row["chat_id"]), text, reply_markup=markup
                )
                if not notified:
                    warning = f"Status saved, but Telegram notification failed: {send_err}"
            log.info("application #%s marked %s (notified=%s)", app_id, app_row["status"], notified)
            return self.send_json(
                200,
                {"app": app_row, "notified": notified, "warning": warning},
            )

        def do_DELETE(self) -> None:
            path = urlparse(self.path).path
            slot_match = _SLOT_ID_RE.match(path)
            if slot_match:
                if not self._require_auth():
                    return
                slot_id = int(slot_match.group(1))
                with _write_lock:
                    ok, err_code = delete_slot(slot_id, settings.db_path)
                if err_code == "not_found":
                    return self.send_json(404, {"error": "Slot not found."})
                if err_code == "booked":
                    return self.send_json(409, {"error": "This slot is booked and cannot be deleted."})
                log.info("deleted slot #%s", slot_id)
                return self.send_json(200, {"deleted": slot_id})
            job_match = _JOB_ID_RE.match(path)
            if not job_match:
                return self.send_json(404, {"error": "Not found."})
            if not self._require_auth():
                return
            job_id = int(job_match.group(1))
            with _write_lock:
                ok, err_code = delete_job(job_id, settings.db_path)
            if not ok and err_code == "not_found":
                return self.send_json(404, {"error": "Job not found."})
            if not ok and err_code == "has_apps":
                return self.send_json(
                    409,
                    {"error": "This job already has applications. Close it instead of deleting it."},
                )
            log.info("deleted job #%s", job_id)
            return self.send_json(200, {"deleted": job_id})

        def _serve_static(self, path: str) -> None:
            rel = unquote(path).lstrip("/") or "index.html"
            target = (settings.dist_dir / rel).resolve()
            if dist_resolved not in target.parents and target != dist_resolved:
                return self.send_json(403, {"error": "Forbidden."})
            if not target.is_file():
                target = settings.dist_dir / "index.html"
            if not target.is_file():
                return self.send_json(404, {"error": "Dashboard not built. Run: cd admin && npm run build"})
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", CONTENT_TYPES.get(target.suffix, "application/octet-stream"))
            self.send_header("Content-Length", str(len(data)))
            if target.suffix == ".html":
                self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, fmt: str, *args) -> None:
            pass

    return AdminHandler


def main() -> None:
    from recruit_bot.single_instance import acquire
    acquire("recruit-admin", 47232)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    settings = load_admin_settings()
    init_db(settings.db_path, faq_path=settings.faq_path)
    for note in supabase_realtime.ensure_setup(settings.db_path):
        log.info("Supabase Realtime setup: %s", note)
    if not (settings.dist_dir / "index.html").is_file():
        log.warning("admin/dist is missing. Run: cd admin && npm run build")
    log.info("Admin dashboard: http://localhost:%s", settings.port)
    ThreadingHTTPServer(("0.0.0.0", settings.port), make_handler(settings)).serve_forever()


if __name__ == "__main__":
    main()
