"""Centralized paths and environment configuration."""

from dataclasses import dataclass
from datetime import date
import os
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "recruit.db"
FAQ_PATH = DATA_DIR / "faq.md"
PREREG_PATH = DATA_DIR / "preregistered.csv"
ADMIN_DIST = ROOT / "admin" / "dist"
ENV_PATH = ROOT / ".env"

TZ = ZoneInfo("Asia/Phnom_Penh")
MAX_JOB_DESCRIPTION_LEN = 3800  # Telegram message limit is 4096; leave margin
MAX_FAQ_LEN = 20000
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
DEFAULT_ADMIN_PORT = 8080


def load_env() -> None:
    """Load variables from the project root .env file without overriding existing env."""
    load_dotenv(ENV_PATH)


def _require_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise SystemExit(f"{name} is missing. Add it to .env")
    return value


def _optional_date(name: str) -> date | None:
    value = os.getenv(name, "").strip()
    return date.fromisoformat(value) if value else None


@dataclass(frozen=True)
class BotSettings:
    bot_token: str
    admin_chat_id: int
    open_date: date
    deadline: date
    cohorts_url: str
    groq_api_key: str
    groq_model: str
    smtp_host: str
    smtp_user: str
    smtp_pass: str
    db_path: Path = DB_PATH
    faq_path: Path = FAQ_PATH
    prereg_path: Path = PREREG_PATH


@dataclass(frozen=True)
class AdminSettings:
    password: str
    port: int
    admin_email: str = ""
    db_path: Path = DB_PATH
    dist_dir: Path = ADMIN_DIST
    faq_path: Path = FAQ_PATH
    max_job_len: int = MAX_JOB_DESCRIPTION_LEN
    max_faq_len: int = MAX_FAQ_LEN
    bot_token: str = ""
    open_date: date | None = None
    deadline: date | None = None
    cohorts_url: str = ""
    smtp_host: str = ""
    smtp_user: str = ""
    smtp_pass: str = ""
    env_path: Path = ENV_PATH


def update_env_file(values: dict[str, str], path: Path = ENV_PATH) -> None:
    """Update or append KEY=value lines in .env, and update the current process env."""
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    remaining = dict(values)
    out: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.split("=", 1)[0].strip()
            if key in remaining:
                out.append(f"{key}={remaining.pop(key)}")
                continue
        out.append(line)
    for key, value in remaining.items():
        out.append(f"{key}={value}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    for key, value in values.items():
        os.environ[key] = value


def load_bot_settings() -> BotSettings:
    """Load and validate environment settings required for the Telegram bot."""
    load_env()
    return BotSettings(
        bot_token=_require_env("BOT_TOKEN"),
        admin_chat_id=int(_require_env("ADMIN_CHAT_ID")),
        open_date=date.fromisoformat(_require_env("OPEN_DATE")),
        deadline=date.fromisoformat(_require_env("DEADLINE")),
        cohorts_url=os.getenv("COHORTS_URL", "").strip(),
        groq_api_key=_require_env("GROQ_API_KEY"),
        groq_model=os.getenv("GROQ_MODEL", DEFAULT_GROQ_MODEL).strip() or DEFAULT_GROQ_MODEL,
        smtp_host=os.getenv("SMTP_HOST", "").strip(),
        smtp_user=os.getenv("SMTP_USER", "").strip(),
        smtp_pass=os.getenv("SMTP_PASS", "").strip(),
    )


def load_admin_settings() -> AdminSettings:
    """Load and validate environment settings required for the admin web server."""
    load_env()
    port_raw = os.getenv("PORT", "").strip() or os.getenv("ADMIN_PORT", "").strip()
    password = os.getenv("ADMIN_PASSWORD", "").strip()
    if not password and not os.getenv("ALLOW_EMPTY_ADMIN_PASSWORD"):
        raise SystemExit(
            "ADMIN_PASSWORD is missing. Add it to the Render environment or to .env"
        )
    return AdminSettings(
        password=password,
        admin_email=os.getenv("ADMIN_EMAIL", "").strip().lower(),
        port=int(port_raw or str(DEFAULT_ADMIN_PORT)),
        bot_token=os.getenv("BOT_TOKEN", "").strip(),
        open_date=_optional_date("OPEN_DATE"),
        deadline=_optional_date("DEADLINE"),
        cohorts_url=os.getenv("COHORTS_URL", "").strip(),
        smtp_host=os.getenv("SMTP_HOST", "").strip(),
        smtp_user=os.getenv("SMTP_USER", "").strip(),
        smtp_pass=os.getenv("SMTP_PASS", "").strip(),
    )
