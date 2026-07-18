"""
Example: parse Avito listings by keyword and save results.
"""

import asyncio
import logging
import re
import sys
from typing import Any, Dict, List

from rich.console import Console
from rich.logging import RichHandler
from rich.table import Table

from parsers.base import BaseParser
from storage import StorageManager

console = Console()


class AvitoParser(BaseParser):
    """
    Parse Avito.ru search results.
    """

    BASE_URL = "https://www.avito.ru"
    SEARCH_URL = "https://www.avito.ru/all"

    async def search(
        self, query: str, max_pages: int = 3
    ) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        seen: set = set()

        for page in range(1, max_pages + 1):
            url = f"{self.SEARCH_URL}/{query}?p={page}"
            html = await self._request(url)
            if not html:
                break

            items = self._extract_items(html, query)
            for item in items:
                uid = item.get("url", "") or item.get("title", "")
                if uid not in seen:
                    seen.add(uid)
                    results.append(item)

            await self._wait()
            if not items:
                break

        return results

    def _extract_items(
        self, html: str, query: str
    ) -> List[Dict[str, Any]]:
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "lxml")
        items = []

        for card in soup.select(
            "[data-marker=catalog-serp] [data-marker=item], "
            ".iva-item-root, "
            "[class*=iva-item]"
        ):
            title_el = card.select_one(
                "[itemprop=name] a, "
                "[class*=title] a, "
                "a[class*=link]"
            )
            title = title_el.get_text(strip=True) if title_el else ""

            price_el = card.select_one(
                "[itemprop=price], "
                "[class*=price], "
                "[class*=price-value]"
            )
            price = price_el.get("content") if price_el and price_el.get("content") else (
                price_el.get_text(strip=True) if price_el else ""
            )

            link_el = card.select_one("a[href*=/items/], a[href*=/avito/]")
            href = link_el.get("href", "") if link_el else ""
            if href and not href.startswith("http"):
                href = "https://www.avito.ru" + href

            item_id = str(card.get("id", "") or card.get("data-item-id", ""))
            if not item_id:
                match = re.search(r"/items/(\d+)", href)
                item_id = match.group(1) if match else ""

            address_el = card.select_one(
                "[class*=address], [class*=geo], [itemprop=address]"
            )
            address = address_el.get_text(strip=True) if address_el else ""

            if title:
                items.append(
                    {
                        "title": title,
                        "price": price if isinstance(price, str) else str(price),
                        "url": href,
                        "item_id": item_id,
                        "address": address,
                        "query": query,
                    }
                )

        return items


async def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(message)s",
        datefmt="[%H:%M:%S]",
        handlers=[RichHandler(console=console, rich_tracebacks=True)],
    )

    keyword = sys.argv[1] if len(sys.argv) > 1 else "iphone"
    max_pages = int(sys.argv[2]) if len(sys.argv) > 2 else 2

    console.print(f"[bold cyan]🔍 Searching Avito for:[/] {keyword}")

    async with AvitoParser() as parser:
        items = await parser.search(query=keyword, max_pages=max_pages)

    if not items:
        console.print("[red]No items found (Avito may block automated requests).[/]")
        return

    table = Table(title=f"Avito — {keyword}")
    table.add_column("Title")
    table.add_column("Price", justify="right")
    table.add_column("Location")
    table.add_column("URL")

    for item in items[:15]:
        table.add_row(
            item["title"][:60],
            item["price"],
            item.get("address", "")[:30],
            item["url"],
        )

    console.print(table)
    console.print(f"\n[green]Total items parsed: {len(items)}[/]")

    store = StorageManager("output")
    store.save(items, source="avito")
    console.print("[green]✓ Saved to SQLite + CSV + JSON[/]")


if __name__ == "__main__":
    asyncio.run(main())
