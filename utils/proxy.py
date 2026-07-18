"""
Proxy rotator — cycles through a list of proxies.
"""

import logging
import random
from typing import List, Optional

from config import settings

log = logging.getLogger("parser")


class ProxyRotator:
    """
    Round-robin proxy selector.

    Proxies are loaded from settings (``PROXY_LIST`` env var) or
    passed directly.  Format: ``protocol://user:pass@host:port``.

    Usage::

        rotator = ProxyRotator()
        proxy = rotator.get_proxy()   # None if no proxies configured
    """

    def __init__(self, proxies: Optional[List[str]] = None):
        self._proxies = proxies if proxies is not None else settings.proxy_list
        self._index = 0

    @property
    def count(self) -> int:
        return len(self._proxies)

    @property
    def has_proxies(self) -> bool:
        return len(self._proxies) > 0

    def get_proxy(self) -> Optional[str]:
        """
        Return next proxy URL or ``None`` if no proxies configured.
        Uses round-robin strategy.
        """
        if not self._proxies:
            return None
        proxy = self._proxies[self._index % len(self._proxies)]
        self._index += 1
        return proxy

    def get_random(self) -> Optional[str]:
        """Return a random proxy from the list."""
        if not self._proxies:
            return None
        return random.choice(self._proxies)

    def add_proxy(self, proxy: str) -> None:
        """Add a proxy at runtime."""
        self._proxies.append(proxy)

    def remove_proxy(self, proxy: str) -> bool:
        """Remove a proxy. Returns True if found."""
        try:
            self._proxies.remove(proxy)
            return True
        except ValueError:
            return False
