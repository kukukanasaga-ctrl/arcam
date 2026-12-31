"""Shared database access, schema setup, migrations, and queries.

Uses SQLite (the file at ``data/recruit.db``) by default, and PostgreSQL
(Supabase) when the ``DATABASE_URL`` environment variable is set for the default
database path. A custom ``db_path`` (used by tests) always stays on SQLite.
"""

from contextlib import contextmanager
import csv
from datetime import date, datetime
import json
import logging
import os
from pathlib import Path
import re
import secrets
import sqlite3
import tempfile
import threading
from typing import Iterator

from recruit_bot.config import DB_PATH, PREREG_PATH, TZ, load_env
from recruit_bot.content import DEFAULT_JOB

log = logging.getLogger("recruit.db")

_env_lock = threading.Lock()
_env_loaded = False

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS people(
  token TEXT PRIMARY KEY,
  name TEXT,
  email TEXT UNIQUE,
  source TEXT,
  chat_id BIGINT
);
CREATE TABLE IF NOT EXISTS jobs(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL DEFAULT '',
  is_active INTEGER NOT NULL DEFAULT 1,
  job_mode TEXT NOT NULL DEFAULT 'structured',
  job_fields TEXT NOT NULL DEFAULT '{}',
  description TEXT NOT NULL DEFAULT '',
  faq_mode TEXT NOT NULL DEFAULT 'structured',
  faq_fields TEXT NOT NULL DEFAULT '{}',
  faq_content TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS apps(
  id INTEGER PRIMARY KEY,
  chat_id BIGINT,
  job_id INTEGER,
  job_title TEXT DEFAULT '',
  name TEXT,
  source TEXT,
  answers TEXT,
  review TEXT,
  status TEXT DEFAULT 'new',
  created TEXT,
  UNIQUE(chat_id, job_id)
);
CREATE TABLE IF NOT EXISTS slots(
  id INTEGER PRIMARY KEY,
  at TEXT NOT NULL,
  chat_id BIGINT UNIQUE,
  reminded INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_slots_at ON slots(at);
CREATE TABLE IF NOT EXISTS sent(
  key TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS handoff(
  msg_id INTEGER PRIMARY KEY,
  chat_id BIGINT
);
CREATE TABLE IF NOT EXISTS messages(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  chat_id BIGINT NOT NULL,
  direction TEXT NOT NULL DEFAULT 'in',
  text TEXT NOT NULL DEFAULT '',
  user_name TEXT NOT NULL DEFAULT '',
  job_title TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT '',
  read INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_messages_chat ON messages(chat_id, id);
CREATE TABLE IF NOT EXISTS settings(
  key TEXT PRIMARY KEY,
  value TEXT
);
CREATE TABLE IF NOT EXISTS email_outbox(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  recipient TEXT NOT NULL,
  subject TEXT NOT NULL DEFAULT '',
  body TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'pending',
  error TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT '',
  sent_at TEXT NOT NULL DEFAULT ''
);
"""

JOB_FIELD_KEYS = (
    "title",
    "company",
    "location",
    "employment_type",
    "salary",
    "experience",
    "description",
    "requirements",
    "benefits",
    "dates",
    "how_to_apply",
    "contact",
)

FAQ_FIELD_KEYS = (
    "cost",
    "equity",
    "schedule",
    "location",
    "eligibility",
    "language",
    "phone",
    "email",
    "telegram",
    "website",
    "support_hours",
    "notes",
)

_FAQ_LABEL_MAP = {
    "cost": "cost",
    "equity": "equity",
    "equity / terms": "equity",
    "schedule": "schedule",
    "location": "location",
    "eligibility": "eligibility",
    "language": "language",
    "phone": "phone",
    "email": "email",
    "telegram": "telegram",
    "website": "website",
    "website / social": "website",
    "support hours": "support_hours",
    "office hours": "support_hours",
    "contact": "phone",
}


def _now_iso() -> str:
    return datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")


def write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=".tmp_", suffix=path.suffix or ".txt")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def faq_warnings(content: str) -> list[str]:
    warnings = []
    trimmed = (content or "").strip()
    if not trimmed:
        warnings.append("FAQ is empty — the bot will hand off every question for this job.")
        return warnings
    if "Replace with the official FAQ" in trimmed:
        warnings.append("Placeholder text is still present in this job's FAQ.")
    has_contact = False
    for line in trimmed.splitlines():
        low = line.strip().lstrip("-* ").replace("**", "").lower()
        if low.startswith(("contact:", "phone:", "email:", "telegram:")):
            value = low.split(":", 1)[1].strip() if ":" in low else ""
            if value:
                has_contact = True
                break
    if not has_contact:
        warnings.append("No contact info found (add Phone, Email, or Telegram).")
    return warnings


def _database_url(db_path: Path, unpooled: bool = False) -> str:
    """Return DATABASE_URL when the default database path maps to Postgres.

    Schema setup and migrations use ``DATABASE_URL_UNPOOLED`` (direct
    connection) when it is set; normal queries keep the pooled URL.
    """
    try:
        if Path(db_path).resolve() != DB_PATH.resolve():
            return ""
    except OSError:
        return ""
    global _env_loaded
    with _env_lock:
        if not _env_loaded:
            load_env()
            _env_loaded = True
    if unpooled:
        direct = os.getenv("DATABASE_URL_UNPOOLED", "").strip()
        if direct:
            return direct
    return os.getenv("DATABASE_URL", "").strip()


def is_postgres(db_path: Path = DB_PATH) -> bool:
    """True when the default database path uses DATABASE_URL (Postgres)."""
    return bool(_database_url(db_path))


class _PgRow(dict):
    """Dict row that also accepts integer index access, like sqlite3.Row."""

    def __getitem__(self, key):
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)


class _PgCursor:
    def __init__(self, cur, lastrowid=None):
        self._cur = cur
        self.lastrowid = lastrowid

    @property
    def rowcount(self) -> int:
        return self._cur.rowcount

    def fetchone(self):
        row = self._cur.fetchone()
        if row is None:
            return None
        return _PgRow(row) if isinstance(row, dict) else row

    def fetchall(self):
        rows = self._cur.fetchall()
        return [_PgRow(r) if isinstance(r, dict) else r for r in rows]

    def __iter__(self):
        for row in self._cur.fetchall():
            yield _PgRow(row) if isinstance(row, dict) else row


_PG_AUTO_ID_TABLE = re.compile(
    r"^\s*INSERT\s+INTO\s+(jobs|slots|apps|messages|email_outbox)\b", re.IGNORECASE
)
_INSERT_OR_IGNORE = re.compile(r"^\s*INSERT\s+OR\s+IGNORE\s+INTO\s+", re.IGNORECASE)


def _to_pg_sql(sql: str) -> tuple[str, bool]:
    """Convert SQLite SQL to Postgres SQL and report if the new id is needed."""
    ignore = bool(_INSERT_OR_IGNORE.match(sql))
    if ignore:
        sql = _INSERT_OR_IGNORE.sub("INSERT INTO ", sql, count=1)
    sql = sql.replace("?", "%s")
    if ignore and "ON CONFLICT" not in sql.upper():
        sql = sql.rstrip().rstrip(";") + " ON CONFLICT DO NOTHING"
    wants_id = bool(_PG_AUTO_ID_TABLE.match(sql)) and not ignore and "RETURNING" not in sql.upper()
    return sql, wants_id


class _PgConnection:
    """Small sqlite3-like wrapper around a psycopg connection."""

    is_postgres = True

    def __init__(self, raw):
        self._raw = raw

    def execute(self, sql: str, params: tuple | list = ()) -> _PgCursor:
        pg_sql, wants_id = _to_pg_sql(sql)
        cur = self._raw.cursor()
        if wants_id:
            pg_sql = pg_sql.rstrip().rstrip(";") + " RETURNING id"
        cur.execute(pg_sql, tuple(params) if params else None)
        lastrowid = None
        if wants_id:
            row = cur.fetchone()
            if row is not None:
                lastrowid = row.get("id") if isinstance(row, dict) else row[0]
        return _PgCursor(cur, lastrowid=lastrowid)

    def executescript(self, script: str) -> None:
        cur = self._raw.cursor()
        for statement in script.split(";"):
            stmt = statement.strip()
            if stmt:
                cur.execute(stmt)
        cur.close()

    def commit(self) -> None:
        self._raw.commit()

    def rollback(self) -> None:
        self._raw.rollback()

    def close(self) -> None:
        self._raw.close()


def _pg_schema() -> str:
    """SCHEMA_SQL adapted for Postgres: identity ids and no SQLite-only types."""
    return re.sub(
        r"\bid INTEGER PRIMARY KEY(?: AUTOINCREMENT)?",
        "id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY",
        SCHEMA_SQL,
    )


def _ensure_pg_bigint_chat_ids(conn) -> None:
    """Widen legacy Postgres chat_id columns; Telegram IDs exceed 32-bit INTEGER."""
    for table in ("people", "apps", "slots", "handoff", "messages"):
        conn.execute(f"ALTER TABLE {table} ALTER COLUMN chat_id TYPE BIGINT")


def _open_postgres(url: str) -> _PgConnection:
    try:
        import psycopg
        from psycopg.rows import dict_row
    except ImportError as exc:  # pragma: no cover - depends on environment
        raise RuntimeError(
            "DATABASE_URL is set but psycopg is not installed. Run: pip install -r requirements.txt"
        ) from exc
    # prepare_threshold=None keeps the pooled Supabase connection safe for Supavisor.
    raw = psycopg.connect(url, row_factory=dict_row, prepare_threshold=None)
    return _PgConnection(raw)


@contextmanager
def connect(db_path: Path = DB_PATH, direct: bool = False) -> Iterator:
    """Open a database connection, commit on success, and always close it.

    ``direct=True`` prefers ``DATABASE_URL_UNPOOLED`` for schema/migrations.
    """
    url = _database_url(db_path, unpooled=direct)
    if url:
        conn = _open_postgres(url)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=10000")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _apps_needs_rebuild(conn: sqlite3.Connection) -> bool:
    cols = {r[1] for r in conn.execute("PRAGMA table_info(apps)").fetchall()}
    if "job_id" not in cols or "job_title" not in cols:
        return True
    # Check whether the legacy UNIQUE(chat_id) constraint is still present
    for idx in conn.execute("PRAGMA index_list(apps)").fetchall():
        if idx[2]:  # unique
            idx_cols = [r[2] for r in conn.execute(f"PRAGMA index_info({idx[1]})").fetchall()]
            if idx_cols == ["chat_id"]:
                return True
    return False


def _ensure_apps_multi_job_schema(conn: sqlite3.Connection) -> None:
    if not _apps_needs_rebuild(conn):
        return
    cols = {r[1] for r in conn.execute("PRAGMA table_info(apps)").fetchall()}
    job_id_expr = "job_id" if "job_id" in cols else "NULL"
    job_title_expr = "COALESCE(job_title, '')" if "job_title" in cols else "''"
    conn.executescript(
        f"""
        CREATE TABLE apps_new(
          id INTEGER PRIMARY KEY,
          chat_id INTEGER,
          job_id INTEGER,
          job_title TEXT DEFAULT '',
          name TEXT,
          source TEXT,
          answers TEXT,
          review TEXT,
          status TEXT DEFAULT 'new',
          created TEXT,
          UNIQUE(chat_id, job_id)
        );
        INSERT INTO apps_new(id, chat_id, job_id, job_title, name, source, answers, review, status, created)
        SELECT id, chat_id, {job_id_expr}, {job_title_expr}, name, source, answers, review, status, created
        FROM apps;
        DROP TABLE apps;
        ALTER TABLE apps_new RENAME TO apps;
        """
    )
    log.info("migrated apps table to support per-job applications")


def _slots_at_is_unique(conn: sqlite3.Connection) -> bool:
    for idx in conn.execute("PRAGMA index_list(slots)").fetchall():
        if idx[2]:
            cols = [r[2] for r in conn.execute(f"PRAGMA index_info({idx[1]})").fetchall()]
            if cols == ["at"]:
                return True
    return False


def _ensure_slots_multi_booking_schema(conn: sqlite3.Connection) -> None:
    """Allow several booked interviews at the same date and time (one per applicant)."""
    if not _slots_at_is_unique(conn):
        return
    conn.executescript(
        """
        CREATE TABLE slots_new(
          id INTEGER PRIMARY KEY,
          at TEXT NOT NULL,
          chat_id INTEGER UNIQUE,
          reminded INTEGER DEFAULT 0
        );
        INSERT INTO slots_new(id, at, chat_id, reminded)
        SELECT id, at, chat_id, reminded FROM slots;
        DROP TABLE slots;
        ALTER TABLE slots_new RENAME TO slots;
        CREATE INDEX IF NOT EXISTS idx_slots_at ON slots(at);
        """
    )
    log.info("migrated slots table to allow several interviews at the same time")


def empty_job_fields() -> dict[str, str]:
    return {k: "" for k in JOB_FIELD_KEYS}


def normalize_job_fields(raw: object) -> dict[str, str]:
    data = raw if isinstance(raw, dict) else {}
    return {k: str(data.get(k, "") or "").replace("\r\n", "\n").strip() for k in JOB_FIELD_KEYS}


def format_job_description(fields: dict[str, str]) -> str:
    """Compile structured job fields into a clean Telegram-ready description."""
    f = normalize_job_fields(fields)
    sections: list[str] = []

    header_parts: list[str] = []
    if f["title"]:
        header_parts.append(f"🚀 {f['title']}")
    if f["company"]:
        header_parts.append(f["company"])
    meta_parts = [p for p in (f["location"], f["employment_type"]) if p]
    if meta_parts:
        header_parts.append(" · ".join(meta_parts))
    if header_parts:
        sections.append("\n".join(header_parts))

    highlights: list[str] = []
    if f["salary"]:
        highlights.append(f"💰 Salary / Terms: {f['salary']}")
    if f["experience"]:
        highlights.append(f"🎯 Experience: {f['experience']}")
    if highlights:
        sections.append("\n".join(highlights))

    body_sections = (
        ("description", ""),
        ("requirements", "📋 Requirements"),
        ("benefits", "✨ What you get / Benefits"),
        ("dates", "📅 Key dates"),
        ("how_to_apply", "📝 How to apply"),
        ("contact", "📞 Contact"),
    )
    for key, heading in body_sections:
        val = f[key]
        if not val:
            continue
        sections.append(f"{heading}\n{val}" if heading else val)

    return "\n\n".join(sections).strip()


def derive_job_title(fields: dict[str, str] | None, description: str, fallback: str = "Untitled Job") -> str:
    if fields:
        explicit = str(fields.get("title", "") or "").strip()
        if explicit:
            return explicit[:80]
    for line in (description or "").splitlines():
        cleaned = line.strip().lstrip("🚀✨📋📅📝📞💰🎯•-* ").strip()
        if cleaned:
            return cleaned[:80]
    return fallback


def empty_faq_data() -> dict:
    return {
        "fields": {k: "" for k in FAQ_FIELD_KEYS},
        "items": [],
    }


def normalize_faq_data(raw: object) -> dict:
    data = raw if isinstance(raw, dict) else {}
    raw_fields = data.get("fields") if isinstance(data.get("fields"), dict) else {}
    fields = {
        k: str(raw_fields.get(k, "") or "").replace("\r\n", "\n").strip()
        for k in FAQ_FIELD_KEYS
    }
    items = []
    raw_items = data.get("items") if isinstance(data.get("items"), list) else []
    for entry in raw_items:
        if not isinstance(entry, dict):
            continue
        q = str(entry.get("q", "") or "").replace("\r\n", "\n").strip()
        a = str(entry.get("a", "") or "").replace("\r\n", "\n").strip()
        if q or a:
            items.append({"q": q, "a": a})
    return {"fields": fields, "items": items}


def parse_faq_text_to_data(text: str) -> dict:
    """Best-effort parser for legacy flat key:value faq.md files."""
    data = empty_faq_data()
    leftover: list[str] = []
    for raw_line in (text or "").replace("\r\n", "\n").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "Replace with the official FAQ" in line:
            continue
        cleaned = line.lstrip("-* ").strip()
        if ":" in cleaned:
            key, val = cleaned.split(":", 1)
            mapped = _FAQ_LABEL_MAP.get(key.strip().lower())
            if mapped:
                if val.strip():
                    existing = data["fields"][mapped]
                    data["fields"][mapped] = f"{existing}\n{val.strip()}" if existing else val.strip()
                continue
        leftover.append(raw_line)
    if leftover:
        data["fields"]["notes"] = "\n".join(leftover).strip()
    return data


def format_faq_markdown(data: dict) -> str:
    """Compile structured FAQ fields and Q&A items into clean Markdown."""
    clean = normalize_faq_data(data)
    f = clean["fields"]
    sections: list[str] = []

    quick_labels = (
        ("cost", "Cost"),
        ("equity", "Equity / Terms"),
        ("schedule", "Schedule"),
        ("location", "Location"),
        ("eligibility", "Eligibility"),
        ("language", "Language"),
    )
    quick_lines = [f"- {label}: {f[key]}" for key, label in quick_labels if f[key]]
    if quick_lines:
        sections.append("## Quick Facts\n" + "\n".join(quick_lines))

    contact_labels = (
        ("phone", "Phone"),
        ("email", "Email"),
        ("telegram", "Telegram"),
        ("website", "Website"),
        ("support_hours", "Support hours"),
    )
    contact_lines = [f"- {label}: {f[key]}" for key, label in contact_labels if f[key]]
    if contact_lines:
        sections.append("## Contact\n" + "\n".join(contact_lines))

    qa_blocks = [
        f"### {item['q']}\n{item['a']}" if item["q"] else item["a"]
        for item in clean["items"]
        if item["q"] or item["a"]
    ]
    if qa_blocks:
        sections.append("## Questions & Answers\n\n" + "\n\n".join(qa_blocks))

    if f["notes"]:
        sections.append("## Additional Notes\n" + f["notes"])

    if not sections:
        return ""
    return "# Official FAQ\n\n" + "\n\n".join(sections)


def init_db(db_path: Path = DB_PATH, faq_path: Path | None = None) -> None:
    """Create tables if missing, enable WAL mode, and migrate legacy schemas."""
    with connect(db_path, direct=True) as conn:
        if getattr(conn, "is_postgres", False):
            # Serialize startup schema setup when both Render services start together.
            conn.execute("SELECT pg_advisory_xact_lock(7421)")
            conn.executescript(_pg_schema())
            _ensure_pg_bigint_chat_ids(conn)
        else:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript(SCHEMA_SQL)
            _ensure_apps_multi_job_schema(conn)
            _ensure_slots_multi_booking_schema(conn)
    migrate_jobs(db_path, faq_path=faq_path, direct=True)


def migrate_jobs(db_path: Path = DB_PATH, faq_path: Path | None = None, direct: bool = False) -> bool:
    """Promote legacy single-job settings + faq.md into Job #1 once."""
    with connect(db_path, direct=direct) as conn:
        count = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
        if count > 0:
            return False

        settings_rows = {
            r["key"]: r["value"] or ""
            for r in conn.execute("SELECT key, value FROM settings").fetchall()
        }
        description = settings_rows.get("job_description", "")
        raw_job_fields = settings_rows.get("job_fields", "")
        job_mode = settings_rows.get("job_mode", "")
        raw_faq_fields = settings_rows.get("faq_fields", "")
        faq_mode = settings_rows.get("faq_mode", "")
        faq_content = faq_path.read_text(encoding="utf-8") if faq_path and faq_path.exists() else ""

        if not description and not raw_job_fields and not faq_content and not raw_faq_fields:
            return False

        fields = empty_job_fields()
        has_job_fields = False
        if raw_job_fields:
            try:
                parsed = json.loads(raw_job_fields)
                if isinstance(parsed, dict):
                    fields = normalize_job_fields(parsed)
                    has_job_fields = True
            except Exception:
                pass
        if not has_job_fields and description:
            fields["description"] = description
        if job_mode not in ("structured", "raw"):
            job_mode = "structured" if has_job_fields else "raw"

        faq_data = empty_faq_data()
        has_faq_fields = False
        if raw_faq_fields:
            try:
                parsed = json.loads(raw_faq_fields)
                if isinstance(parsed, dict):
                    faq_data = normalize_faq_data(parsed)
                    has_faq_fields = True
            except Exception:
                pass
        if not has_faq_fields and faq_content:
            faq_data = parse_faq_text_to_data(faq_content)
        if faq_mode not in ("structured", "raw"):
            faq_mode = "structured"

        title = derive_job_title(fields, description, fallback="ARC Solopreneurship Program")
        now = _now_iso()
        job_id = conn.execute(
            "INSERT INTO jobs(title, is_active, job_mode, job_fields, description, "
            "faq_mode, faq_fields, faq_content, created_at, updated_at) "
            "VALUES(?, 1, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                title,
                job_mode,
                json.dumps(fields, ensure_ascii=False) if has_job_fields else "{}",
                description,
                faq_mode,
                json.dumps(faq_data, ensure_ascii=False) if has_faq_fields else "{}",
                faq_content,
                now,
                now,
            ),
        ).lastrowid

        conn.execute(
            "UPDATE apps SET job_id=?, job_title=? WHERE job_id IS NULL",
            (job_id, title),
        )
        log.info("migrated legacy job and FAQ into jobs #%s (%s)", job_id, title)
        return True


def migrate_answers(db_path: Path = DB_PATH) -> int:
    """Convert legacy list-style answers JSON into a dict keyed by field name."""
    fixed = 0
    with connect(db_path) as conn:
        for row in conn.execute("SELECT id, answers FROM apps").fetchall():
            try:
                answers = json.loads(row["answers"]) if row["answers"] else None
            except Exception:
                continue
            if isinstance(answers, list):
                mapped = {
                    "full_name": answers[0] if len(answers) > 0 else "",
                    "source": answers[1] if len(answers) > 1 else "",
                    "idea": answers[2] if len(answers) > 2 else "",
                    "why_now": answers[3] if len(answers) > 3 else "",
                    "past_projects": answers[4] if len(answers) > 4 else "",
                }
                conn.execute(
                    "UPDATE apps SET answers=? WHERE id=?",
                    (json.dumps(mapped, ensure_ascii=False), row["id"]),
                )
                fixed += 1
    if fixed:
        log.info("migrated %s application(s) to field-name answers", fixed)
    return fixed


def import_people(path: Path = PREREG_PATH, db_path: Path = DB_PATH) -> int:
    """Import pre-registered contacts from CSV (ignores duplicate emails)."""
    if not path.exists():
        return 0
    inserted = 0
    with path.open(encoding="utf-8-sig") as f, connect(db_path) as conn:
        for row in csv.DictReader(f):
            cur = conn.execute(
                "INSERT OR IGNORE INTO people(token, name, email, source) VALUES(?, ?, ?, ?)",
                (
                    secrets.token_urlsafe(12),
                    row["name"],
                    row["email"].strip().lower(),
                    row.get("source", ""),
                ),
            )
            inserted += cur.rowcount
    return inserted


def get_setting(key: str, db_path: Path = DB_PATH) -> str:
    with connect(db_path) as conn:
        row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row and row["value"] else ""


def set_setting(key: str, value: str, db_path: Path = DB_PATH) -> None:
    with connect(db_path) as conn:
        conn.execute(
            "INSERT INTO settings(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )


def _serialize_job_row(row: sqlite3.Row, app_count: int = 0) -> dict:
    raw_job_fields = row["job_fields"] or ""
    has_job_fields = False
    job_fields = empty_job_fields()
    if raw_job_fields and raw_job_fields != "{}":
        try:
            parsed = json.loads(raw_job_fields)
            if isinstance(parsed, dict):
                job_fields = normalize_job_fields(parsed)
                has_job_fields = True
        except Exception:
            pass
    description = row["description"] or ""
    if not has_job_fields and description:
        job_fields["description"] = description

    raw_faq_fields = row["faq_fields"] or ""
    has_faq_fields = False
    faq_data = empty_faq_data()
    if raw_faq_fields and raw_faq_fields != "{}":
        try:
            parsed = json.loads(raw_faq_fields)
            if isinstance(parsed, dict):
                faq_data = normalize_faq_data(parsed)
                has_faq_fields = True
        except Exception:
            pass
    faq_content = row["faq_content"] or ""
    if not has_faq_fields and faq_content:
        faq_data = parse_faq_text_to_data(faq_content)

    title = row["title"] or derive_job_title(job_fields, description)
    warnings = faq_warnings(faq_content)
    return {
        "id": row["id"],
        "title": title,
        "is_active": bool(row["is_active"]),
        "job_mode": row["job_mode"] if row["job_mode"] in ("structured", "raw") else "structured",
        "fields": job_fields,
        "has_fields": has_job_fields,
        "description": description,
        "faq_mode": row["faq_mode"] if row["faq_mode"] in ("structured", "raw") else "structured",
        "faq_fields": faq_data["fields"],
        "faq_items": faq_data["items"],
        "has_faq_fields": has_faq_fields,
        "faq_content": faq_content,
        "faq_warnings": warnings,
        "app_count": app_count,
        "created_at": row["created_at"] or "",
        "updated_at": row["updated_at"] or "",
    }


def list_jobs(db_path: Path = DB_PATH, active_only: bool = False) -> list[dict]:
    sql = "SELECT * FROM jobs"
    if active_only:
        sql += " WHERE is_active=1"
    sql += " ORDER BY id ASC"
    with connect(db_path) as conn:
        rows = conn.execute(sql).fetchall()
        counts = {
            r["job_id"]: r["cnt"]
            for r in conn.execute(
                "SELECT job_id, COUNT(*) AS cnt FROM apps WHERE job_id IS NOT NULL GROUP BY job_id"
            ).fetchall()
        }
    return [_serialize_job_row(r, counts.get(r["id"], 0)) for r in rows]


def get_job(job_id: int, db_path: Path = DB_PATH) -> dict | None:
    with connect(db_path) as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        if not row:
            return None
        cnt = conn.execute("SELECT COUNT(*) FROM apps WHERE job_id=?", (job_id,)).fetchone()[0]
    return _serialize_job_row(row, cnt)


def _mirror_primary_job(db_path: Path, job: dict, mirror_faq_path: Path | None = None) -> None:
    """Keep legacy settings['job_description'] and data/faq.md mirrored to the primary job."""
    jobs = list_jobs(db_path, active_only=True) or list_jobs(db_path)
    if not jobs or jobs[0]["id"] != job["id"]:
        return
    if job["description"]:
        set_setting("job_description", job["description"], db_path)
    if mirror_faq_path is not None:
        write_text_atomic(mirror_faq_path, job["faq_content"] + ("\n" if job["faq_content"] else ""))


def create_job(
    db_path: Path = DB_PATH,
    title: str = "",
    mode: str = "structured",
    fields: dict[str, str] | None = None,
    description: str = "",
    is_active: bool = True,
    max_len: int = 3800,
    mirror_faq_path: Path | None = None,
) -> tuple[dict | None, str]:
    clean_fields = normalize_job_fields(fields)
    if title.strip() and not clean_fields["title"]:
        clean_fields["title"] = title.strip()
    if mode == "structured":
        compiled = format_job_description(clean_fields)
        if len(compiled) > max_len:
            return None, f"Formatted description is too long ({len(compiled)} / {max_len} characters)."
        stored_fields = json.dumps(clean_fields, ensure_ascii=False)
    else:
        compiled = description.replace("\r\n", "\n").strip()
        if len(compiled) > max_len:
            return None, f"Too long. Max {max_len} characters."
        stored_fields = "{}"
    final_title = title.strip()[:80] or derive_job_title(clean_fields, compiled, fallback="New Job Position")
    now = _now_iso()
    with connect(db_path) as conn:
        dup = conn.execute(
            "SELECT id FROM jobs WHERE LOWER(TRIM(title))=LOWER(TRIM(?))", (final_title,)
        ).fetchone()
        if dup:
            return None, f'Another job already uses the title "{final_title}". Use a different title.'
        job_id = conn.execute(
            "INSERT INTO jobs(title, is_active, job_mode, job_fields, description, "
            "faq_mode, faq_fields, faq_content, created_at, updated_at) "
            "VALUES(?, ?, ?, ?, ?, 'structured', '{}', '', ?, ?)",
            (final_title, 1 if is_active else 0, mode, stored_fields, compiled, now, now),
        ).lastrowid
    job = get_job(job_id, db_path)
    if job:
        _mirror_primary_job(db_path, job, mirror_faq_path=mirror_faq_path)
    return job, ""


def update_job(
    job_id: int,
    db_path: Path = DB_PATH,
    mode: str = "structured",
    description: str = "",
    fields: dict[str, str] | None = None,
    title: str | None = None,
    is_active: bool | None = None,
    max_len: int = 3800,
    mirror_faq_path: Path | None = None,
) -> tuple[dict | None, str]:
    with connect(db_path) as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        if not row:
            return None, "not_found"
        current_active = bool(row["is_active"])
        if mode == "structured":
            clean_fields = normalize_job_fields(fields)
            if title is not None and title.strip() and not clean_fields["title"]:
                clean_fields["title"] = title.strip()
            compiled = format_job_description(clean_fields)
            if not compiled:
                return None, "Fill in at least one job field before saving."
            if len(compiled) > max_len:
                return None, f"Formatted description is too long ({len(compiled)} / {max_len} characters)."
            stored_fields = json.dumps(clean_fields, ensure_ascii=False)
            new_title = (title.strip()[:80] if title and title.strip() else "") or derive_job_title(
                clean_fields, compiled, fallback=row["title"] or "Untitled Job"
            )
        else:
            compiled = description.replace("\r\n", "\n").strip()
            if not compiled:
                return None, "Description cannot be empty."
            if len(compiled) > max_len:
                return None, f"Too long. Max {max_len} characters."
            stored_fields = row["job_fields"] or "{}"
            new_title = (title.strip()[:80] if title and title.strip() else "") or row["title"] or derive_job_title(
                None, compiled
            )
        dup = conn.execute(
            "SELECT id FROM jobs WHERE id<>? AND LOWER(TRIM(title))=LOWER(TRIM(?))",
            (job_id, new_title),
        ).fetchone()
        if dup:
            return None, f'Another job already uses the title "{new_title}". Use a different title.'
        next_active = current_active if is_active is None else bool(is_active)
        conn.execute(
            "UPDATE jobs SET title=?, is_active=?, job_mode=?, job_fields=?, description=?, updated_at=? WHERE id=?",
            (new_title, 1 if next_active else 0, mode, stored_fields, compiled, _now_iso(), job_id),
        )
    job = get_job(job_id, db_path)
    if job:
        _mirror_primary_job(db_path, job, mirror_faq_path=mirror_faq_path)
    return job, ""


def set_job_active(job_id: int, is_active: bool, db_path: Path = DB_PATH) -> tuple[dict | None, str]:
    with connect(db_path) as conn:
        row = conn.execute("SELECT id FROM jobs WHERE id=?", (job_id,)).fetchone()
        if not row:
            return None, "not_found"
        conn.execute(
            "UPDATE jobs SET is_active=?, updated_at=? WHERE id=?",
            (1 if is_active else 0, _now_iso(), job_id),
        )
    return get_job(job_id, db_path), ""


def update_job_faq(
    job_id: int,
    db_path: Path = DB_PATH,
    mode: str = "structured",
    content: str = "",
    fields: dict[str, str] | None = None,
    items: list[dict] | None = None,
    max_len: int = 20000,
    mirror_faq_path: Path | None = None,
) -> tuple[dict | None, str]:
    with connect(db_path) as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        if not row:
            return None, "not_found"
        if mode == "structured":
            data = normalize_faq_data({"fields": fields, "items": items})
            compiled = format_faq_markdown(data)
            if len(compiled) > max_len:
                return None, f"Too long. Max {max_len} characters."
            stored_fields = json.dumps(data, ensure_ascii=False)
        else:
            compiled = content.replace("\r\n", "\n").strip()
            if len(compiled) > max_len:
                return None, f"Too long. Max {max_len} characters."
            stored_fields = row["faq_fields"] or "{}"
        conn.execute(
            "UPDATE jobs SET faq_mode=?, faq_fields=?, faq_content=?, updated_at=? WHERE id=?",
            (mode, stored_fields, compiled, _now_iso(), job_id),
        )
    job = get_job(job_id, db_path)
    if job:
        _mirror_primary_job(db_path, job, mirror_faq_path=mirror_faq_path)
    return job, ""


def delete_job(job_id: int, db_path: Path = DB_PATH) -> tuple[bool, str]:
    with connect(db_path) as conn:
        row = conn.execute("SELECT id FROM jobs WHERE id=?", (job_id,)).fetchone()
        if not row:
            return False, "not_found"
        app_cnt = conn.execute("SELECT COUNT(*) FROM apps WHERE job_id=?", (job_id,)).fetchone()[0]
        if app_cnt > 0:
            return False, "has_apps"
        conn.execute("DELETE FROM jobs WHERE id=?", (job_id,))
    return True, ""


# ---- Compatibility helpers for legacy single-job callers & endpoints ----

def get_job_description(db_path: Path = DB_PATH, fallback_default: bool = True, job_id: int | None = None) -> str:
    if job_id is not None:
        job = get_job(job_id, db_path)
        if job and job["description"]:
            return job["description"]
    active = list_jobs(db_path, active_only=True)
    if active and active[0]["description"]:
        return active[0]["description"]
    value = get_setting("job_description", db_path)
    if value:
        return value
    return DEFAULT_JOB if fallback_default else ""


def set_job_description(text: str, db_path: Path = DB_PATH) -> None:
    set_setting("job_description", text, db_path)
    jobs = list_jobs(db_path)
    if jobs:
        with connect(db_path) as conn:
            conn.execute(
                "UPDATE jobs SET description=?, job_mode='raw', updated_at=? WHERE id=?",
                (text, _now_iso(), jobs[0]["id"]),
            )


def get_job_payload(db_path: Path = DB_PATH) -> dict:
    jobs = list_jobs(db_path)
    if jobs:
        j = jobs[0]
        return {
            "id": j["id"],
            "title": j["title"],
            "is_active": j["is_active"],
            "description": j["description"],
            "fields": j["fields"],
            "mode": j["job_mode"],
            "has_fields": j["has_fields"],
        }
    description = get_setting("job_description", db_path)
    fields = empty_job_fields()
    if description:
        fields["description"] = description
    return {
        "description": description,
        "fields": fields,
        "mode": "raw",
        "has_fields": False,
    }


def save_job_payload(
    mode: str,
    description: str,
    fields: dict[str, str] | None,
    max_len: int,
    db_path: Path = DB_PATH,
) -> tuple[dict | None, str]:
    jobs = list_jobs(db_path)
    if jobs:
        updated, err = update_job(
            jobs[0]["id"],
            db_path=db_path,
            mode=mode,
            description=description,
            fields=fields,
            max_len=max_len,
        )
        if err:
            return None, err
        return {
            "id": updated["id"],
            "title": updated["title"],
            "is_active": updated["is_active"],
            "description": updated["description"],
            "fields": updated["fields"],
            "mode": updated["job_mode"],
            "has_fields": updated["has_fields"],
        }, ""
    created, err = create_job(
        db_path=db_path,
        mode=mode,
        fields=fields,
        description=description,
        max_len=max_len,
    )
    if err:
        return None, err
    if not created["description"]:
        return None, "Description cannot be empty."
    return {
        "id": created["id"],
        "title": created["title"],
        "is_active": created["is_active"],
        "description": created["description"],
        "fields": created["fields"],
        "mode": created["job_mode"],
        "has_fields": created["has_fields"],
    }, ""


def get_faq_payload(faq_path: Path, db_path: Path = DB_PATH) -> dict:
    jobs = list_jobs(db_path)
    if jobs:
        j = jobs[0]
        return {
            "id": j["id"],
            "content": j["faq_content"],
            "fields": j["faq_fields"],
            "items": j["faq_items"],
            "mode": j["faq_mode"],
            "has_fields": j["has_faq_fields"],
        }
    content = faq_path.read_text(encoding="utf-8") if faq_path.exists() else ""
    data = parse_faq_text_to_data(content)
    has_fields = False
    raw_fields = get_setting("faq_fields", db_path)
    if raw_fields:
        try:
            parsed = json.loads(raw_fields)
            if isinstance(parsed, dict):
                data = normalize_faq_data(parsed)
                has_fields = True
        except Exception:
            pass
    mode = get_setting("faq_mode", db_path) or "structured"
    return {
        "content": content,
        "fields": data["fields"],
        "items": data["items"],
        "mode": mode if mode in ("structured", "raw") else "structured",
        "has_fields": has_fields,
    }


def save_faq_meta(mode: str, data: dict | None, db_path: Path = DB_PATH) -> None:
    set_setting("faq_mode", mode, db_path)
    if data is not None:
        set_setting("faq_fields", json.dumps(normalize_faq_data(data), ensure_ascii=False), db_path)


# ---- Applications & overview ----

def _parse_app_row(row: sqlite3.Row) -> dict:
    try:
        answers = json.loads(row["answers"]) if row["answers"] else {}
    except Exception:
        answers = {}
    if not isinstance(answers, dict):
        answers = {}
    keys = row.keys()
    return {
        "id": row["id"],
        "chat_id": row["chat_id"],
        "job_id": row["job_id"] if "job_id" in keys else None,
        "job_title": (row["job_title"] if "job_title" in keys else "") or "",
        "name": row["name"] or answers.get("full_name", "") or "",
        "source": row["source"] or answers.get("source", "") or "",
        "status": row["status"] or "new",
        "created": row["created"] or "",
        "review": row["review"] or "",
        "answers": answers,
    }


def list_slots(db_path: Path = DB_PATH) -> list[dict]:
    """Return every interview slot with booking details (joined to the latest app)."""
    with connect(db_path) as conn:
        rows = conn.execute(
            "SELECT s.id, s.at, s.chat_id, s.reminded, "
            "a.id AS app_id, a.name AS applicant, a.job_title AS job_title "
            "FROM slots s LEFT JOIN apps a ON a.id = ("
            "SELECT MAX(id) FROM apps WHERE chat_id = s.chat_id) "
            "ORDER BY s.at ASC, s.id ASC"
        ).fetchall()
    return [
        {
            "id": r["id"],
            "at": r["at"],
            "booked": r["chat_id"] is not None,
            "chat_id": r["chat_id"],
            "reminded": bool(r["reminded"]),
            "application_id": r["app_id"],
            "applicant": r["applicant"] or "",
            "job_title": r["job_title"] or "",
        }
        for r in rows
    ]


def add_slot(at: str, db_path: Path = DB_PATH) -> tuple[dict | None, str]:
    with connect(db_path) as conn:
        existing = conn.execute("SELECT id FROM slots WHERE at=?", (at,)).fetchone()
        if existing:
            return None, "exists"
        slot_id = conn.execute("INSERT INTO slots(at) VALUES(?)", (at,)).lastrowid
    return {"id": slot_id, "at": at}, ""


def list_slot_candidates(db_path: Path = DB_PATH) -> list[dict]:
    """Applications that can be invited to an interview, with current booking info."""
    with connect(db_path) as conn:
        rows = conn.execute(
            "SELECT a.*, s.id AS slot_id, s.at AS slot_at "
            "FROM apps a LEFT JOIN slots s ON s.chat_id = a.chat_id "
            "ORDER BY a.id DESC"
        ).fetchall()
    out = []
    for r in rows:
        try:
            answers = json.loads(r["answers"]) if r["answers"] else {}
        except Exception:
            answers = {}
        if not isinstance(answers, dict):
            answers = {}
        out.append(
            {
                "id": r["id"],
                "chat_id": r["chat_id"],
                "name": r["name"] or answers.get("full_name", "") or "",
                "email": str(answers.get("email", "") or "").strip(),
                "job_title": r["job_title"] or "",
                "status": r["status"] or "new",
                "slot_id": r["slot_id"],
                "slot_at": r["slot_at"] or "",
            }
        )
    return out


def schedule_interview(app_id: int, at: str, db_path: Path = DB_PATH) -> tuple[dict | None, str]:
    """Book or reschedule one interview for an applicant. Returns info for alerts."""
    with connect(db_path) as conn:
        app_row = conn.execute("SELECT * FROM apps WHERE id=?", (app_id,)).fetchone()
        if not app_row:
            return None, "not_found"
        chat_id = app_row["chat_id"]
        if chat_id is None:
            return None, "no_chat"
        try:
            answers = json.loads(app_row["answers"]) if app_row["answers"] else {}
        except Exception:
            answers = {}
        if not isinstance(answers, dict):
            answers = {}
        booked = conn.execute("SELECT id FROM slots WHERE chat_id=?", (chat_id,)).fetchone()
        if booked:
            conn.execute("UPDATE slots SET at=?, reminded=0 WHERE id=?", (at, booked["id"]))
            slot_id = booked["id"]
        else:
            free = conn.execute(
                "SELECT id FROM slots WHERE at=? AND chat_id IS NULL ORDER BY id LIMIT 1", (at,)
            ).fetchone()
            if free:
                conn.execute(
                    "UPDATE slots SET chat_id=?, reminded=0 WHERE id=?", (chat_id, free["id"])
                )
                slot_id = free["id"]
            else:
                slot_id = conn.execute(
                    "INSERT INTO slots(at, chat_id, reminded) VALUES(?, ?, 0)", (at, chat_id)
                ).lastrowid
        return {
            "app_id": app_row["id"],
            "slot_id": slot_id,
            "chat_id": chat_id,
            "name": app_row["name"] or answers.get("full_name", "") or "",
            "email": str(answers.get("email", "") or "").strip(),
            "job_title": app_row["job_title"] or "",
            "at": at,
        }, ""


def delete_slot(slot_id: int, db_path: Path = DB_PATH) -> tuple[bool, str]:
    with connect(db_path) as conn:
        row = conn.execute("SELECT chat_id FROM slots WHERE id=?", (slot_id,)).fetchone()
        if not row:
            return False, "not_found"
        if row["chat_id"] is not None:
            return False, "booked"
        conn.execute("DELETE FROM slots WHERE id=?", (slot_id,))
    return True, ""


def get_open_slots(db_path: Path = DB_PATH, limit: int = 20) -> list[dict]:
    now_str = datetime.now(TZ).strftime("%Y-%m-%d %H:%M")
    with connect(db_path) as conn:
        rows = conn.execute(
            "SELECT id, at FROM slots WHERE chat_id IS NULL AND at>? ORDER BY at LIMIT ?",
            (now_str, limit),
        ).fetchall()
    return [{"id": r["id"], "at": r["at"]} for r in rows]


def list_apps(
    db_path: Path = DB_PATH,
    status: str = "",
    source: str = "",
    query: str = "",
    job_id: int | None = None,
) -> list[dict]:
    clauses, params = [], []
    if status in ("new", "shortlisted", "rejected"):
        clauses.append("status=?")
        params.append(status)
    if source:
        clauses.append("LOWER(source)=LOWER(?)")
        params.append(source)
    if job_id is not None:
        clauses.append("job_id=?")
        params.append(job_id)
    sql = "SELECT * FROM apps"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY id DESC"

    with connect(db_path) as conn:
        rows = conn.execute(sql, tuple(params)).fetchall()

    items = [_parse_app_row(r) for r in rows]
    needle = query.strip().lower()
    if needle:
        filtered = []
        for item in items:
            haystack = " ".join(
                [
                    str(item["id"]),
                    item["name"],
                    item["job_title"],
                    item["source"],
                    str(item["answers"].get("email", "")),
                    str(item["answers"].get("username", "")),
                    str(item["answers"].get("university", "")),
                    str(item["answers"].get("idea", "")),
                ]
            ).lower()
            if needle in haystack:
                filtered.append(item)
        return filtered
    return items


def decide_app(db_path: Path = DB_PATH, app_id: int = 0, choice: str = "") -> tuple[dict | None, str]:
    """Atomically transition an application from 'new' to shortlisted/rejected."""
    if choice not in ("yes", "no"):
        return None, "invalid_choice"
    target_status = "shortlisted" if choice == "yes" else "rejected"
    with connect(db_path) as conn:
        row = conn.execute("SELECT * FROM apps WHERE id=?", (app_id,)).fetchone()
        if not row:
            return None, "not_found"
        if row["status"] != "new":
            return _parse_app_row(row), "already_decided"
        conn.execute("UPDATE apps SET status=? WHERE id=? AND status='new'", (target_status, app_id))
        updated = conn.execute("SELECT * FROM apps WHERE id=?", (app_id,)).fetchone()
    return _parse_app_row(updated), ""


def get_overview(
    db_path: Path = DB_PATH,
    open_date: date | None = None,
    deadline: date | None = None,
) -> dict:
    now_local = datetime.now(TZ)
    now_str = now_local.strftime("%Y-%m-%d %H:%M")
    today_local = now_local.date()

    with connect(db_path) as conn:
        counts = conn.execute(
            "SELECT "
            "COUNT(*) AS total, "
            "COUNT(*) FILTER (WHERE status='new') AS new_count, "
            "COUNT(*) FILTER (WHERE status='shortlisted') AS shortlisted, "
            "COUNT(*) FILTER (WHERE status='rejected') AS rejected "
            "FROM apps"
        ).fetchone()
        by_source_rows = conn.execute(
            "SELECT COALESCE(NULLIF(TRIM(source), ''), 'Unknown') AS source, "
            "COUNT(*) AS count, "
            "COUNT(*) FILTER (WHERE status='shortlisted') AS shortlisted "
            "FROM apps GROUP BY source ORDER BY count DESC, source ASC"
        ).fetchall()
        open_slots = conn.execute(
            "SELECT COUNT(*) FROM slots WHERE chat_id IS NULL AND at>?", (now_str,)
        ).fetchone()[0]
        booked_slots = conn.execute(
            "SELECT COUNT(*) FROM slots WHERE chat_id IS NOT NULL"
        ).fetchone()[0]
        handoff_count = conn.execute("SELECT COUNT(*) FROM handoff").fetchone()[0]
        people_count = conn.execute("SELECT COUNT(*) FROM people").fetchone()[0]
        recent_rows = conn.execute("SELECT * FROM apps ORDER BY id DESC LIMIT 5").fetchall()

    jobs = list_jobs(db_path)
    active_jobs = [j for j in jobs if j["is_active"]]
    job_warnings = [
        {"job_id": j["id"], "title": j["title"], "warnings": j["faq_warnings"]}
        for j in active_jobs
        if j["faq_warnings"]
    ]

    window_state = "unknown"
    days_left = None
    if open_date and deadline:
        if today_local < open_date:
            window_state = "upcoming"
            days_left = (open_date - today_local).days
        elif today_local > deadline:
            window_state = "closed"
            days_left = 0
        else:
            window_state = "open"
            days_left = (deadline - today_local).days

    return {
        "counts": {
            "total": counts["total"],
            "new": counts["new_count"],
            "shortlisted": counts["shortlisted"],
            "rejected": counts["rejected"],
            "open_slots": open_slots,
            "booked_slots": booked_slots,
            "handoff": handoff_count,
            "people": people_count,
            "active_jobs": len(active_jobs),
            "total_jobs": len(jobs),
        },
        "by_source": [
            {
                "source": r["source"],
                "count": r["count"],
                "shortlisted": r["shortlisted"],
            }
            for r in by_source_rows
        ],
        "recent": [_parse_app_row(r) for r in recent_rows],
        "job_warnings": job_warnings,
        "window": {
            "state": window_state,
            "open_date": open_date.isoformat() if open_date else "",
            "deadline": deadline.isoformat() if deadline else "",
            "days_left": days_left,
        },
    }


# ---- Messages (admin inbox / chat threads) ----

def get_applicant_name(chat_id: int, db_path: Path = DB_PATH) -> str:
    """Return the most recent application name for a chat, or an empty string."""
    if chat_id is None:
        return ""
    with connect(db_path) as conn:
        row = conn.execute(
            "SELECT name, answers FROM apps WHERE chat_id=? ORDER BY id DESC LIMIT 1",
            (int(chat_id),),
        ).fetchone()
    if not row:
        return ""
    name = (row["name"] or "").strip()
    if name:
        return name
    try:
        import json
        answers = json.loads(row["answers"]) if row["answers"] else {}
        if isinstance(answers, dict):
            return str(answers.get("full_name", "") or "").strip()
    except Exception:
        pass
    return ""


def _now_iso_messages() -> str:
    return datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")


def log_message(
    db_path: Path = DB_PATH,
    chat_id: int | None = None,
    direction: str = "in",
    text: str = "",
    user_name: str = "",
    job_title: str = "",
) -> int | None:
    if chat_id is None:
        return None
    clean = (text or "").strip()
    if not clean:
        return None
    with connect(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO messages(chat_id, direction, text, user_name, job_title, created_at, read) "
            "VALUES(?, ?, ?, ?, ?, ?, ?)",
            (int(chat_id), direction, clean[:4000], user_name or "", job_title or "", _now_iso_messages(), 0),
        )
        return cur.lastrowid


def list_message_threads(db_path: Path = DB_PATH) -> list[dict]:
    with connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM messages ORDER BY id ASC"
        ).fetchall()
    threads: dict[int, dict] = {}
    for r in rows:
        cid = r["chat_id"]
        th = threads.get(cid)
        if th is None:
            th = {
                "chat_id": cid,
                "user_name": r["user_name"] or "",
                "messages": [],
                "unread": 0,
                "last_text": "",
                "last_at": "",
            }
            threads[cid] = th
        if r["direction"] == "in" and r["user_name"]:
            th["user_name"] = r["user_name"]
        msg = {
            "id": r["id"],
            "direction": r["direction"],
            "text": r["text"],
            "user_name": r["user_name"] or "",
            "job_title": r["job_title"] or "",
            "created_at": r["created_at"] or "",
            "read": bool(r["read"]),
        }
        th["messages"].append(msg)
        th["last_text"] = msg["text"]
        th["last_at"] = msg["created_at"]
        if r["direction"] == "in" and not r["read"]:
            th["unread"] += 1
    out = sorted(threads.values(), key=lambda t: t["last_at"], reverse=True)
    return out


def mark_messages_read(db_path: Path = DB_PATH, chat_id: int | None = None) -> None:
    if chat_id is None:
        return
    with connect(db_path) as conn:
        conn.execute(
            "UPDATE messages SET read=1 WHERE chat_id=? AND direction='in'", (int(chat_id),)
        )


def queue_email(
    recipient: str, subject: str, body: str, db_path: Path = DB_PATH
) -> int:
    """Queue an email for the bot process to deliver over SMTP."""
    with connect(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO email_outbox(recipient, subject, body, status, error, created_at, sent_at) "
            "VALUES(?,?,?,?,?,?,?)",
            (recipient, subject, body, "pending", "", _now_iso(), ""),
        )
        return int(cur.lastrowid)


def get_queued_email(email_id: int, db_path: Path = DB_PATH) -> dict | None:
    with connect(db_path) as conn:
        row = conn.execute("SELECT * FROM email_outbox WHERE id=?", (int(email_id),)).fetchone()
    return dict(row) if row else None


def claim_pending_email(db_path: Path = DB_PATH) -> dict | None:
    """Atomically claim the oldest pending email, returning it or None."""
    with connect(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM email_outbox WHERE status='pending' ORDER BY id LIMIT 1"
        ).fetchone()
        if not row:
            return None
        item = dict(row)
        cur = conn.execute(
            "UPDATE email_outbox SET status='sending' WHERE id=? AND status='pending'",
            (item["id"],),
        )
        if cur.rowcount == 0:
            return None
        return item


def finish_queued_email(
    email_id: int, ok: bool, error: str = "", db_path: Path = DB_PATH
) -> None:
    with connect(db_path) as conn:
        conn.execute(
            "UPDATE email_outbox SET status=?, error=?, sent_at=? WHERE id=?",
            (
                "sent" if ok else "failed",
                "" if ok else error[:500],
                _now_iso() if ok else "",
                int(email_id),
            ),
        )


def reset_stale_emails(db_path: Path = DB_PATH) -> int:
    """Return interrupted 'sending' emails to pending so they are retried."""
    with connect(db_path) as conn:
        cur = conn.execute(
            "UPDATE email_outbox SET status='pending' WHERE status='sending'"
        )
        return int(cur.rowcount or 0)
