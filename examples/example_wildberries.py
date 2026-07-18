"""
Example: parse Wildberries products by keyword and save to CSV + JSON.
"""

import asyncio
import logging
import sys

from rich.console import Console
from rich.logging import RichHandler
from rich.table import Table

from parsers import WildberriesParser
from storage import StorageManager

console = Console()


async def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(message)s",
        datefmt="[%H:%M:%S]",
        handlers=[RichHandler(console=console, rich_tracebacks=True)],
    )

    keyword = sys.argv[1] if len(sys.argv) > 1 else "ноутбук"
    max_pages = int(sys.argv[2]) if len(sys.argv) > 2 else 3

    console.print(f"[bold cyan]🔍 Searching Wildberries for:[/] {keyword}")

    async with WildberriesParser() as parser:
        items = await parser.search(query=keyword, max_pages=max_pages)

    if not items:
        console.print("[red]No items found.[/]")
        return

    table = Table(title=f"Wildberries — {keyword}")
    table.add_column("Article", style="dim")
    table.add_column("Title")
    table.add_column("Price", justify="right")
    table.add_column("Rating")
    table.add_column("Reviews", justify="right")

    for item in items[:15]:
        table.add_row(
            item["article"],
            item["title"][:60],
            item["price"],
            str(item["rating"]),
            str(item["reviews"]),
        )

    console.print(table)
    console.print(f"\n[green]Total items parsed: {len(items)}[/]")

    store = StorageManager("output")
    paths = store.save(items, source="wildberries")
    console.print(f"[green]✓ Saved:[/] {', '.join(paths.values()) if paths else 'SQLite'}")


if __name__ == "__main__":
    asyncio.run(main())
