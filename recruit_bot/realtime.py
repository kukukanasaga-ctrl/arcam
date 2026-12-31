"""Supabase Realtime helpers.

The browser subscribes to Postgres changes on ``apps`` and ``messages`` with
@supabase/supabase-js. This module prepares the database (publication, RLS
read policy) and reports the service status.
"""

import logging
import os

log = logging.getLogger("recruit.realtime")

REALTIME_TABLES = ("apps", "messages")

_SETUP_SQL = """
ALTER PUBLICATION supabase_realtime ADD TABLE public.{table};
ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS recruit_admin_read ON public.{table};
CREATE POLICY recruit_admin_read ON public.{table}
  FOR SELECT TO authenticated USING (true);
GRANT SELECT ON public.{table} TO authenticated;
"""


def _env(name: str) -> str:
    return os.getenv(name, "").strip()


def _anon_key() -> str:
    return _env("SUPABASE_ANON_KEY") or _env("SUPABASE_PUBLISHABLE_KEY")


def is_configured() -> bool:
    return bool(_env("SUPABASE_URL") and _anon_key())


def ensure_setup(db_path=None) -> list[str]:
    """Add the live tables to the Realtime publication and allow signed-in reads.

    Only runs on Postgres. Returns a list of human-readable notes/errors.
    """
    from recruit_bot import db as db_mod

    notes: list[str] = []
    if not is_configured():
        return ["Supabase Realtime env vars are missing"]
    try:
        with db_mod.connect(db_path or db_mod.DB_PATH) as conn:
            if not getattr(conn, "is_postgres", False):
                return ["Supabase Realtime needs Postgres; local SQLite is skipped"]
            published = {
                r["tablename"]
                for r in conn.execute(
                    "SELECT tablename FROM pg_publication_tables "
                    "WHERE pubname='supabase_realtime' AND schemaname='public'"
                ).fetchall()
            }
            for table in REALTIME_TABLES:
                if table not in published:
                    conn.execute(f"ALTER PUBLICATION supabase_realtime ADD TABLE public.{table}")
                    notes.append(f"added {table} to supabase_realtime publication")
                conn.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
                conn.execute(f"DROP POLICY IF EXISTS recruit_admin_read ON public.{table}")
                conn.execute(
                    f"CREATE POLICY recruit_admin_read ON public.{table} "
                    "FOR SELECT TO authenticated USING (true)"
                )
                conn.execute(f"GRANT SELECT ON public.{table} TO authenticated")
    except Exception as exc:
        log.warning("Supabase Realtime setup failed: %s", exc)
        notes.append(str(exc)[:200])
    return notes


def status(db_path=None) -> dict:
    if not is_configured():
        return {
            "configured": False,
            "ok": False,
            "detail": "SUPABASE_URL or SUPABASE_ANON_KEY / SUPABASE_PUBLISHABLE_KEY is missing",
        }
    tables_ok = False
    detail = ""
    try:
        from recruit_bot import db as db_mod

        with db_mod.connect(db_path or db_mod.DB_PATH) as conn:
            if getattr(conn, "is_postgres", False):
                published = {
                    r["tablename"]
                    for r in conn.execute(
                        "SELECT tablename FROM pg_publication_tables "
                        "WHERE pubname='supabase_realtime' AND schemaname='public'"
                    ).fetchall()
                }
                missing = [t for t in REALTIME_TABLES if t not in published]
                if missing:
                    detail = f"Tables not in supabase_realtime publication: {', '.join(missing)}"
                else:
                    tables_ok = True
            else:
                detail = "Database is SQLite; Realtime works only with Supabase Postgres"
    except Exception as exc:
        detail = str(exc)[:200]
    return {
        "configured": True,
        "ok": tables_ok,
        "url": _env("SUPABASE_URL").rstrip("/"),
        "detail": detail,
    }
