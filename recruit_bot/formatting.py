"""Message formatting, HTML escaping, reporting, and CSV export helpers."""

import csv
import html
import io
import json
from pathlib import Path
import re
from typing import Mapping

from recruit_bot.content import FIELD_LABELS
from recruit_bot.db import connect

_FORMULA_PREFIXES = ("=", "+", "-", "@")


def esc(value: object) -> str:
    return html.escape(str(value), quote=False)


def md_to_html(text: str) -> str:
    """Escape text and convert a safe subset of Markdown into Telegram HTML."""
    out = esc(text)
    out = re.sub(r"(?m)^\s*#{1,6}\s*(.+?)\s*$", r"<b>\1</b>", out)
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    out = re.sub(r"__(.+?)__", r"<b>\1</b>", out)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    out = re.sub(r"(?m)^\s*[-*]\s+", "• ", out)
    out = re.sub(r"\*(?!\*)([^*\n]+?)\*(?!\*)", r"<i>\1</i>", out)
    return out.strip()


def review_text(answers: Mapping[str, str]) -> str:
    lines = []
    for key, label in FIELD_LABELS:
        val = answers.get(key, "") or "-"
        if len(val) > 300:
            val = val[:300] + "…"
        lines.append(f"{label}:\n{val}")
    return "សូមពិនិត្យចម្លើយរបស់អ្នក។\nPlease check your answers:\n\n" + "\n\n".join(lines)


def screen_block(app_id: int, answers: Mapping[str, str], review: str, job_title: str = "") -> str:
    """Build the admin screening message within Telegram's 4096-character limit."""
    name = (answers.get("full_name") or "").strip()
    head = f"<b>Application #{app_id}</b>"
    if job_title:
        head += f" · {esc(job_title[:60])}"
    if name:
        head += f" · {esc(name[:80])}"
    ai = md_to_html(review[:1000].rstrip("*# `"))
    blocks = []
    for key, label in FIELD_LABELS:
        val = (answers.get(key) or "").strip()
        if not val:
            continue
        val = val[:300] + ("…" if len(val) > 300 else "")
        blocks.append(f"<b>{esc(label.split(' / ')[-1])}</b>\n{esc(val)}")
    body = head + "\n\n" + ai
    while blocks:
        tail = "\n\n<blockquote expandable>" + "\n\n".join(blocks) + "</blockquote>"
        if len(body) + len(tail) <= 4096:
            return body + tail
        blocks.pop()
    return body


def report_text(db_path: Path) -> str:
    with connect(db_path) as conn:
        total, short = conn.execute(
            "SELECT COUNT(*), COUNT(*) FILTER (WHERE status='shortlisted') FROM apps"
        ).fetchone()
        by_source = conn.execute(
            "SELECT source, COUNT(*) n, COUNT(*) FILTER (WHERE status='shortlisted') s "
            "FROM apps GROUP BY source ORDER BY n DESC"
        ).fetchall()
    details = "\n".join(f"{r['source'][:40]}: {r['n']} ({r['s']} shortlisted)" for r in by_source)
    return f"Applications: {total}\nShortlisted: {short}\n\n{details}"


def _neutralize_csv_cell(value: object) -> object:
    if isinstance(value, str) and value.startswith(_FORMULA_PREFIXES):
        return "'" + value
    return value


def export_csv_bytes(db_path: Path) -> bytes:
    """Export all applications as UTF-8-SIG CSV safe against spreadsheet formula injection."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["id", "job", "created", "status", "consent"] + [lbl for _, lbl in FIELD_LABELS] + ["review"])
    with connect(db_path) as conn:
        rows = conn.execute("SELECT * FROM apps").fetchall()
    for row in rows:
        try:
            data = json.loads(row["answers"]) if row["answers"] else {}
        except Exception:
            data = {}
        if not isinstance(data, dict):
            data = {}
        vals = [data.get(key, "") for key, _ in FIELD_LABELS]
        if not vals[0]:
            vals[0] = row["name"] or ""
        if not vals[-1]:
            vals[-1] = row["source"] or ""
        job_title = row["job_title"] if "job_title" in row.keys() else ""
        record = [row["id"], job_title or "", row["created"], row["status"], data.get("consent", "")] + vals + [row["review"] or ""]
        writer.writerow([_neutralize_csv_cell(v) for v in record])
    return out.getvalue().encode("utf-8-sig")
