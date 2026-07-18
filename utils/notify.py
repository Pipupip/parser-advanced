"""
Notification sender — Telegram bot & SMTP email.
"""

import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any, Dict, List, Optional

import aiohttp

from config import settings

log = logging.getLogger("parser")


class Notifier:
    """
    Send notifications via Telegram Bot and/or Email.

    Usage::

        n = Notifier()
        await n.telegram("Hello from parser!")
        n.email("Subject", "Body text")
    """

    def __init__(
        self,
        bot_token: Optional[str] = None,
        chat_id: Optional[str] = None,
    ):
        self.bot_token = bot_token or settings.telegram_bot_token
        self.chat_id = chat_id or settings.telegram_chat_id

    # ── Telegram ────────────────────────────────────────────

    async def telegram(
        self,
        text: str,
        parse_mode: str = "HTML",
    ) -> bool:
        """Send a message to the configured Telegram chat."""
        if not self.bot_token or not self.chat_id:
            log.warning("Telegram not configured — skip notification")
            return False

        url = (
            f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        )
        payload: Dict[str, Any] = {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": parse_mode,
            "disable_web_page_preview": False,
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                    resp.raise_for_status()
                    result = await resp.json()
                    if result.get("ok"):
                        log.info("Telegram notification sent")
                        return True
                    log.error("Telegram API error: %s", result)
                    return False
        except Exception as exc:
            log.error("Failed to send Telegram: %s", exc)
            return False

    async def telegram_item(self, item: Dict[str, Any]) -> bool:
        """Format and send a single parsed item."""
        text = (
            "<b>New item found!</b>\n\n"
            f"<b>Title:</b> {item.get('title', 'N/A')}\n"
            f"<b>Price:</b> {item.get('price', '—')}\n"
            f"<b>Rating:</b> {item.get('rating', '—')} ⭐\n"
            f"<b>URL:</b> {item.get('url', '—')}"
        )
        return await self.telegram(text)

    async def telegram_bulk(
        self,
        items: List[Dict[str, Any]],
        header: str = "New items found:",
    ) -> int:
        """Send multiple items (one message per item). Returns sent count."""
        sent = 0
        for item in items:
            if await self.telegram_item(item):
                sent += 1
        return sent

    # ── Email ───────────────────────────────────────────────

    def email(
        self,
        subject: str,
        body: str,
        to: Optional[str] = None,
    ) -> bool:
        """Send an email via SMTP."""
        to = to or settings.notify_email_to
        if not all([settings.smtp_host, settings.smtp_user, settings.smtp_password, to]):
            log.warning("SMTP not fully configured — skip email")
            return False

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = settings.smtp_user
        msg["To"] = to
        msg.attach(MIMEText(body, "html", "utf-8"))

        try:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
                server.starttls()
                server.login(settings.smtp_user, settings.smtp_password)
                server.send_message(msg)
            log.info("Email sent to %s", to)
            return True
        except Exception as exc:
            log.error("Failed to send email: %s", exc)
            return False
