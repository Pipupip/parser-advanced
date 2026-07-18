import os
from dataclasses import dataclass, field
from typing import List, Optional

from dotenv import load_dotenv

load_dotenv()


def _comma_list(value: Optional[str]) -> List[str]:
    if not value:
        return []
    return [p.strip() for p in value.split(",") if p.strip()]


@dataclass
class Settings:
    # ─── Telegram Bot ──────────────────────────────────────
    telegram_bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    telegram_chat_id: str = os.getenv("TELEGRAM_CHAT_ID", "")

    # ─── Telegram API (Telethon) ───────────────────────────
    tg_api_id: int = int(os.getenv("TG_API_ID", "0"))
    tg_api_hash: str = os.getenv("TG_API_HASH", "")
    tg_phone: str = os.getenv("TG_PHONE", "")

    # ─── SMTP ──────────────────────────────────────────────
    smtp_host: str = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
    smtp_user: str = os.getenv("SMTP_USER", "")
    smtp_password: str = os.getenv("SMTP_PASSWORD", "")
    notify_email_to: str = os.getenv("NOTIFY_EMAIL_TO", "")

    # ─── Proxy ─────────────────────────────────────────────
    proxy_list: List[str] = field(
        default_factory=lambda: _comma_list(os.getenv("PROXY_LIST"))
    )

    # ─── Parser ────────────────────────────────────────────
    request_delay: float = float(os.getenv("REQUEST_DELAY", "1.0"))
    max_retries: int = int(os.getenv("MAX_RETRIES", "3"))
    request_timeout: int = int(os.getenv("REQUEST_TIMEOUT", "30"))


settings = Settings()
