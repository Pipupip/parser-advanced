# Advanced Data Parser

A professional, modular, async-ready data parsing framework built for Python developers.  
Designed to showcase clean architecture, error resilience, and multi-format storage.

---

## Features

- **Async by default** — built on `aiohttp` + `asyncio` for high throughput
- **Smart retry** — exponential backoff on HTTP failures
- **Proxy rotation** — round-robin proxy switching
- **User-Agent rotation** — realistic UA via `fake-useragent`
- **Rate limiting** — configurable delay between requests
- **Multi-format storage** — SQLite, CSV, JSON Lines, Excel (`.xlsx`)
- **Deduplication** — SHA-256 hashing prevents duplicate records
- **Telegram parser** — Telethon-powered channel scraping with keyword filtering
- **Beautiful console output** — Rich tables & logging
- **Fully configurable** — `.env` / environment variables
- **Extensible** — inherit `BaseParser` and implement `parse()`

---

## Project Structure

```
parser_advanced/
├── config.py                  # App settings from .env
├── requirements.txt           # Dependencies
├── .env.example               # Environment template
├── .gitignore
├── parsers/
│   ├── __init__.py
│   ├── base.py                # Abstract async parser
│   ├── marketplace.py         # Wildberries & Ozon parsers
│   └── telegram.py            # Telegram channel parser (Telethon)
├── storage/
│   ├── __init__.py
│   └── database.py            # SQLite + CSV + JSON + Excel
├── utils/
│   ├── __init__.py
│   ├── proxy.py               # Proxy rotator
│   └── notify.py              # Telegram & Email notifications
├── examples/
│   ├── example_wildberries.py # Search WB by keyword
│   └── example_avito.py       # Search Avito by keyword
└── README.md
```

---

## Installation

```bash
# 1. Clone / enter the project
cd parser_advanced

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate      # Linux / macOS
venv\Scripts\activate          # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env with your tokens / credentials
```

---

## Quick Start

### Parse Wildberries

```bash
python examples/example_wildberries.py "ноутбук" 3
```

### Parse Avito

```bash
python examples/example_avito.py "iphone" 2
```

### Parse Telegram channels

```python
import asyncio
from parsers import TelegramParser
from storage import StorageManager

async def main():
    async with TelegramParser() as parser:
        messages = await parser.parse_channel(
            channel="@some_public_channel",
            keywords=["python", "джун"],
            limit=100,
            hours_back=48,
        )
    store = StorageManager("output")
    store.save_json(messages, source="telegram")

asyncio.run(main())
```

### Export all data to Excel

```python
from storage import StorageManager
store = StorageManager("output")
store.export_excel("report.xlsx")
```

---

## Configuration

All settings are read from environment variables (`.env`):

| Variable           | Description                        | Default               |
|--------------------|------------------------------------|-----------------------|
| `TELEGRAM_BOT_TOKEN` | Telegram bot token for notifications | —                     |
| `TELEGRAM_CHAT_ID` | Chat / channel ID to send to        | —                     |
| `TG_API_ID`        | Telegram API ID (Telethon)          | —                     |
| `TG_API_HASH`      | Telegram API hash                   | —                     |
| `TG_PHONE`         | Phone for Telethon auth             | —                     |
| `SMTP_HOST`        | SMTP server                         | `smtp.gmail.com`      |
| `SMTP_PORT`        | SMTP port                           | `587`                 |
| `SMTP_USER`        | SMTP login                          | —                     |
| `SMTP_PASSWORD`    | SMTP password / app password        | —                     |
| `NOTIFY_EMAIL_TO`   | Recipient for email alerts          | —                     |
| `PROXY_LIST`       | Comma-separated proxy URLs          | —                     |
| `REQUEST_DELAY`    | Delay between requests (seconds)    | `1.0`                 |
| `MAX_RETRIES`      | HTTP retry count                    | `3`                   |
| `REQUEST_TIMEOUT`  | HTTP timeout (seconds)              | `30`                  |

---

## Extending

Create a new parser by inheriting `BaseParser`:

```python
from parsers.base import BaseParser
from typing import Any, Dict, List

class MyParser(BaseParser):
    BASE_URL = "https://example.com"

    async def parse(self, **kwargs) -> List[Dict[str, Any]]:
        html = await self._request(f"{self.BASE_URL}/items")
        # … parse with BeautifulSoup …
        return items
```

---

## Requirements

- Python 3.9+
- Dependencies listed in `requirements.txt`

---

## License

MIT — free to use, modify, and share.
