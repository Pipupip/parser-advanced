"""
Storage manager – saves parsed data to SQLite, CSV, JSON, Excel.
Provides deduplication via a unique hash (article/id + source).
"""

import csv
import hashlib
import json
import logging
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

log = logging.getLogger("parser")


class StorageManager:
    """
    Thread-safe persistence layer.
    All files are placed under ``output_dir``.

    Usage::

        store = StorageManager("output")
        store.save(items, source="wildberries")
        store.export_excel("report.xlsx")
    """

    def __init__(self, output_dir: str = "output"):
        self._dir = Path(output_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._db_path = self._dir / "storage.db"
        self._init_db()

    # ── SQLite ──────────────────────────────────────────────

    def _init_db(self) -> None:
        conn = sqlite3.connect(str(self._db_path))
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS items (
                id TEXT PRIMARY KEY,
                source TEXT NOT NULL,
                title TEXT,
                price TEXT,
                article TEXT,
                url TEXT,
                rating REAL DEFAULT 0,
                reviews INTEGER DEFAULT 0,
                raw_json TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_source ON items(source)
            """
        )
        conn.commit()
        conn.close()

    def _item_hash(self, item: Dict[str, Any], source: str) -> str:
        """Generate unique ID for deduplication."""
        article = item.get("article", "") or item.get("id", "")
        url = item.get("url", "")
        raw = f"{source}:{article}:{url}"
        return hashlib.sha256(raw.encode()).hexdigest()[:24]

    def save_sqlite(
        self,
        items: List[Dict[str, Any]],
        source: str,
    ) -> int:
        """Insert items, skip duplicates. Returns count of new rows."""
        conn = sqlite3.connect(str(self._db_path))
        new_count = 0

        for item in items:
            uid = self._item_hash(item, source)
            try:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO items
                        (id, source, title, price, article, url, rating, reviews, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        uid,
                        source,
                        item.get("title", ""),
                        item.get("price", ""),
                        str(item.get("article", "")),
                        item.get("url", ""),
                        float(item.get("rating", 0)),
                        int(item.get("reviews", 0)),
                        json.dumps(item, ensure_ascii=False),
                    ),
                )
                if conn.total_changes > 0:
                    new_count += 1
            except sqlite3.IntegrityError:
                pass

        conn.commit()
        conn.close()
        log.info("SQLite: %d new / %d total from %s", new_count, len(items), source)
        return new_count

    # ── JSON ────────────────────────────────────────────────

    def save_json(
        self,
        items: List[Dict[str, Any]],
        source: str,
        filename: Optional[str] = None,
    ) -> Path:
        """Append or create a JSON Lines file (one object per line)."""
        if not filename:
            filename = f"{source}_{datetime.now():%Y%m%d}.jsonl"
        path = self._dir / filename

        existing_ids: set = set()
        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            existing_ids.add(
                                json.loads(line).get("_uid", "")
                            )
                        except json.JSONDecodeError:
                            pass

        new_count = 0
        with open(path, "a", encoding="utf-8") as f:
            for item in items:
                uid = self._item_hash(item, source)
                if uid in existing_ids:
                    continue
                existing_ids.add(uid)
                record = {"_uid": uid, "_source": source, **item}
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
                new_count += 1

        log.info("JSON: %d new written to %s", new_count, path)
        return path

    # ── CSV ─────────────────────────────────────────────────

    def save_csv(
        self,
        items: List[Dict[str, Any]],
        source: str,
        filename: Optional[str] = None,
    ) -> Path:
        """Append to a CSV file with deduplication."""
        if not filename:
            filename = f"{source}_{datetime.now():%Y%m%d}.csv"
        path = self._dir / filename

        fieldnames = [
            "article", "title", "price", "old_price",
            "rating", "reviews", "url", "query", "source",
        ]
        existing_articles: set = set()

        if path.exists():
            with open(path, "r", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    art = row.get("article", "")
                    if art:
                        existing_articles.add(art)

        with open(path, "a", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            if path.stat().st_size == 0:
                writer.writeheader()

            new_count = 0
            for item in items:
                art = str(item.get("article", ""))
                if art in existing_articles:
                    continue
                existing_articles.add(art)
                row = {
                    "article": art,
                    "title": item.get("title", ""),
                    "price": item.get("price", ""),
                    "old_price": item.get("old_price", ""),
                    "rating": item.get("rating", 0),
                    "reviews": item.get("reviews", 0),
                    "url": item.get("url", ""),
                    "query": item.get("query", ""),
                    "source": source,
                }
                writer.writerow(row)
                new_count += 1

        log.info("CSV: %d new written to %s", new_count, path)
        return path

    # ── Excel ───────────────────────────────────────────────

    def export_excel(
        self,
        filename: str = "report.xlsx",
    ) -> Path:
        """Export all SQLite data to an Excel workbook."""
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill
        except ImportError:
            log.error("openpyxl not installed — can't export Excel")
            raise

        conn = sqlite3.connect(str(self._db_path))
        rows = conn.execute(
            "SELECT source, title, price, article, rating, reviews, url, created_at "
            "FROM items ORDER BY created_at DESC"
        ).fetchall()
        conn.close()

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Parsed Data"

        headers = [
            "Source", "Title", "Price", "Article",
            "Rating", "Reviews", "URL", "Parsed At",
        ]
        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")

        for col, h in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=h)
            cell.font = header_font
            cell.fill = header_fill

        for r_idx, row in enumerate(rows, 2):
            for c_idx, val in enumerate(row, 1):
                ws.cell(row=r_idx, column=c_idx, value=val)

        ws.auto_filter.ref = ws.dimensions
        for col in ws.columns:
            max_len = max(len(str(c.value or "")) for c in col)
            ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 60)

        path = self._dir / filename
        wb.save(str(path))
        log.info("Excel exported: %s", path)
        return path

    # ── Convenience ─────────────────────────────────────────

    def save(
        self,
        items: List[Dict[str, Any]],
        source: str,
        formats: Optional[List[str]] = None,
    ) -> Dict[str, Path]:
        """
        Save items in multiple formats at once.

        Args:
            items: List of parsed item dicts.
            source: Data source label (e.g. 'wildberries').
            formats: List of formats — default is ['sqlite', 'csv', 'json'].

        Returns:
            Dict mapping format -> file Path.
        """
        formats = formats or ["sqlite", "csv", "json"]
        result: Dict[str, Path] = {}

        for fmt in formats:
            if fmt == "sqlite":
                self.save_sqlite(items, source)
            elif fmt == "csv":
                result["csv"] = self.save_csv(items, source)
            elif fmt == "json":
                result["json"] = self.save_json(items, source)

        return result
