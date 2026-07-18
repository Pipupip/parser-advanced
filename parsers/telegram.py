"""
Telegram channel parser using Telethon.
Collects messages: text, date, media, sender, filters by keywords.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError
from telethon.tl.types import Message

from config import settings

log = logging.getLogger("parser")


class TelegramParser:
    """
    Async parser for public Telegram channels via Telethon.
    Manages its own TelegramClient lifecycle.
    """

    def __init__(
        self,
        api_id: Optional[int] = None,
        api_hash: Optional[str] = None,
        phone: Optional[str] = None,
        session_name: str = "parser_session",
    ):
        self.api_id = api_id or settings.tg_api_id
        self.api_hash = api_hash or settings.tg_api_hash
        self.phone = phone or settings.tg_phone
        self.session_name = session_name
        self._client: Optional[TelegramClient] = None

    async def __aenter__(self) -> "TelegramParser":
        self._client = TelegramClient(
            self.session_name, self.api_id, self.api_hash
        )
        await self._client.connect()

        if not await self._client.is_user_authorized():
            if not self.phone:
                raise RuntimeError(
                    "Telegram phone not set — provide TG_PHONE in .env"
                )
            await self._client.send_code_request(self.phone)
            log.info("Auth code sent to %s", self.phone)
            try:
                await self._client.sign_in(self.phone)
            except SessionPasswordNeededError:
                pwd = input("2FA password required: ")
                await self._client.sign_in(password=pwd)

        return self

    async def __aexit__(self, *_: Any) -> None:
        if self._client:
            await self._client.disconnect()

    async def parse_channel(
        self,
        channel: str,
        keywords: Optional[List[str]] = None,
        limit: int = 50,
        hours_back: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        Parse messages from a public channel.

        Args:
            channel: Channel username (@channel) or invite link.
            keywords: If set, only messages containing any keyword are returned.
            limit: Max messages to fetch.
            hours_back: Only messages newer than this many hours.

        Returns:
            List of message dicts with keys:
              id, date, text, sender, media_path, channel
        """
        if not self._client:
            raise RuntimeError("Use 'async with TelegramParser()'")

        entity = await self._client.get_entity(channel)
        entity_name = getattr(entity, "title", None) or str(entity.id)

        messages: List[Message] = []
        async for msg in self._client.iter_messages(
            entity, limit=limit
        ):
            if hours_back:
                cutoff = datetime.now() - timedelta(hours=hours_back)
                if msg.date.replace(tzinfo=None) < cutoff:
                    break
            messages.append(msg)

        results = []
        for msg in messages:
            text = msg.text or msg.message or ""
            sender = await self._get_sender(msg)

            if keywords and not any(
                kw.lower() in text.lower() for kw in keywords
            ):
                continue

            result = {
                "id": msg.id,
                "date": msg.date.isoformat() if msg.date else "",
                "text": text.strip(),
                "sender": sender,
                "channel": entity_name,
                "has_media": bool(msg.media),
            }
            results.append(result)

        log.info(
            "Fetched %d messages from %s (matched keywords: %s)",
            len(results),
            channel,
            bool(keywords),
        )
        return results

    async def _get_sender(self, msg: Message) -> str:
        try:
            if msg.sender_id:
                sender = await self._client.get_entity(msg.sender_id)
                return (
                    getattr(sender, "first_name", "") or ""
                ) + " " + (
                    getattr(sender, "last_name", "") or ""
                ).strip() or getattr(
                    sender, "username", ""
                ) or str(
                    sender.id
                )
        except Exception:
            pass
        return ""

    async def parse_multiple(
        self,
        channels: List[str],
        keywords: Optional[List[str]] = None,
        limit: int = 30,
        hours_back: Optional[int] = 24,
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Parse multiple channels. Returns dict channel_name -> [messages]."""
        result = {}
        for ch in channels:
            try:
                msgs = await self.parse_channel(
                    ch, keywords=keywords, limit=limit, hours_back=hours_back
                )
                if msgs:
                    result[ch] = msgs
            except Exception as exc:
                log.error("Failed to parse channel %s: %s", ch, exc)
        return result
