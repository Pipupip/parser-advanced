"""
Base parser — abstract async class providing:
- aiohttp / httpx HTTP clients
- automatic retry with exponential backoff
- User-Agent rotation
- optional proxy support
- rate limiting (delay between requests)
- structured logging via Rich
- CSS-selector & XPath extraction
"""

import asyncio
import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple

import aiohttp
from aiohttp import ClientTimeout, ClientSession, TCPConnector
from fake_useragent import UserAgent

from config import settings
from utils.proxy import ProxyRotator

log = logging.getLogger("parser")


class BaseParser(ABC):
    """
    Abstract async parser. Subclass and implement ``parse()``.
    """

    BASE_URL: str = ""
    DEFAULT_HEADERS: Dict[str, str] = {
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
    }

    def __init__(
        self,
        delay: Optional[float] = None,
        max_retries: Optional[int] = None,
        timeout: Optional[int] = None,
        proxy_rotator: Optional[ProxyRotator] = None,
    ):
        self.delay = delay or settings.request_delay
        self.max_retries = max_retries or settings.max_retries
        self.timeout = timeout or settings.request_timeout
        self.proxy_rotator = proxy_rotator or ProxyRotator()
        self._ua = UserAgent(browsers=["chrome", "firefox", "edge"])
        self._session: Optional[ClientSession] = None

    # ── Session management ─────────────────────────────────

    async def __aenter__(self) -> "BaseParser":
        connector = TCPConnector(ssl=False, limit=10)
        self._session = ClientSession(
            connector=connector,
            timeout=ClientTimeout(total=self.timeout),
        )
        return self

    async def __aexit__(self, *_: Any) -> None:
        if self._session:
            await self._session.close()

    # ── HTTP helpers ───────────────────────────────────────

    def _headers(self) -> Dict[str, str]:
        return {**self.DEFAULT_HEADERS, "User-Agent": self._ua.random}

    def _proxy(self) -> Optional[str]:
        return self.proxy_rotator.get_proxy()

    async def _request(
        self,
        url: str,
        method: str = "GET",
        retries: Optional[int] = None,
        **kwargs: Any,
    ) -> Optional[str]:
        """GET / POST with retry + backoff."""
        retries = retries if retries is not None else self.max_retries
        last_exc: Optional[Exception] = None

        for attempt in range(1, retries + 1):
            try:
                headers = kwargs.pop("headers", self._headers())
                proxy = kwargs.pop("proxy", self._proxy())

                async with self._session.request(
                    method,
                    url,
                    headers=headers,
                    proxy=proxy,
                    **kwargs,
                ) as resp:
                    resp.raise_for_status()
                    text = await resp.text()
                    log.info("Fetched %s – %s", url, resp.status)
                    return text

            except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
                last_exc = exc
                log.warning(
                    "Attempt %d/%d failed for %s: %s",
                    attempt,
                    retries,
                    url,
                    exc,
                )
                if attempt < retries:
                    backoff = 2 ** attempt
                    log.info("Retrying in %ds…", backoff)
                    await asyncio.sleep(backoff)

        log.error("All %d retries exhausted for %s", retries, url)
        raise RuntimeError(f"Failed after {retries} retries") from last_exc

    # ── Rate limiting ──────────────────────────────────────

    async def _wait(self) -> None:
        """Respect rate limit between requests."""
        await asyncio.sleep(self.delay)

    # ── Abstract ───────────────────────────────────────────

    @abstractmethod
    async def parse(self, *args: Any, **kwargs: Any) -> List[Dict[str, Any]]:
        """Override with actual parsing logic."""
