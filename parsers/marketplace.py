"""
Marketplace parser — extracts product data from Wildberries & Ozon.
"""

import json
import re
from typing import Any, Dict, List, Optional

from bs4 import BeautifulSoup

from parsers.base import BaseParser


class WildberriesParser(BaseParser):
    """
    Parse Wildberries search results by keyword.
    """

    BASE_URL = "https://www.wildberries.ru"

    SEARCH_URL = "https://search.wildberries.ru/catalog/0/search.aspx"

    async def search(
        self,
        query: str,
        max_pages: int = 5,
    ) -> List[Dict[str, Any]]:
        """
        Search for products by keyword.
        Returns list of dicts with keys:
          title, price, rating, reviews, article, url
        """
        results: List[Dict[str, Any]] = []
        seen_articles: set = set()

        for page in range(1, max_pages + 1):
            params = {
                "query": query,
                "sort": "popular",
                "page": page,
            }
            html = await self._request(
                self.SEARCH_URL, params=params
            )
            if not html:
                break

            items = self._extract_items(html, query)
            for item in items:
                art = item["article"]
                if art not in seen_articles:
                    seen_articles.add(art)
                    results.append(item)

            await self._wait()

            # WB returns empty result for pages beyond available
            if not items:
                break

        return results

    def _extract_items(
        self, html: str, query: str
    ) -> List[Dict[str, Any]]:
        soup = BeautifulSoup(html, "lxml")
        items: List[Dict[str, Any]] = []

        # WB stores product data in a JSON script tag
        script = soup.find("script", text=re.compile(r"window\.__NUXT__"))
        if script:
            items = self._parse_nuxt(script.string, query)
            if items:
                return items

        # Fallback: parse HTML cards
        for card in soup.select("article.product-card, div.product-card"):
            item = self._extract_from_card(card)
            if item and item["article"]:
                items.append(item)

        return items

    def _parse_nuxt(
        self, script_text: str, query: str
    ) -> List[Dict[str, Any]]:
        try:
            data = json.loads(
                re.search(r"window\.__NUXT__\s*=\s*({.*?});", script_text, re.DOTALL).group(1)
            )
        except (AttributeError, json.JSONDecodeError):
            return []

        products = []
        try:
            catalog = data.get("state", {}).get("catalog", {})
            for key in ("products", "list"):
                products = catalog.get(key, []) or catalog.get("list", [])
                if products:
                    break
        except AttributeError:
            return []

        results = []
        for p in products:
            title = p.get("name", "") or p.get("title", "")
            article = str(p.get("id", "") or p.get("nmId", ""))
            if not article:
                continue
            results.append(
                {
                    "title": title.strip(),
                    "price": self._format_price(p.get("salePrice") or p.get("price")),
                    "old_price": self._format_price(p.get("price")),
                    "rating": p.get("rating", 0),
                    "reviews": p.get("feedbacks", 0) or p.get("reviews", 0),
                    "article": article,
                    "url": f"{self.BASE_URL}/catalog/{article}/detail.aspx",
                    "query": query,
                }
            )
        return results

    def _extract_from_card(self, card) -> Optional[Dict[str, Any]]:
        title_el = card.select_one(
            "a.product-card__link, a.name, .product-card__name a"
        )
        title = title_el.get_text(strip=True) if title_el else ""

        price_el = card.select_one(
            ".price, .product-card__price, [class*=price]"
        )
        price = price_el.get_text(strip=True) if price_el else ""

        rating_el = card.select_one("[class*=rating], .star-rating")
        rating = rating_el.get_text(strip=True) if rating_el else "0"

        reviews_el = card.select_one(
            "[class*=review], [class*=feedback], .product-card__reviews"
        )
        reviews = reviews_el.get_text(strip=True) if reviews_el else "0"

        link_el = card.select_one("a[href*=catalog]")
        href = link_el.get("href", "") if link_el else ""
        article_match = re.search(r"catalog[/\\](\d+)", href)
        article = article_match.group(1) if article_match else ""

        return {
            "title": title,
            "price": price,
            "old_price": "",
            "rating": float(re.search(r"[\d.]+", str(rating)).group()) if re.search(r"[\d.]+", str(rating)) else 0.0,
            "reviews": int(re.search(r"\d+", str(reviews)).group()) if re.search(r"\d+", str(reviews)) else 0,
            "article": article,
            "url": f"{self.BASE_URL}/catalog/{article}/detail.aspx" if article else "",
            "query": "",
        }

    @staticmethod
    def _format_price(val) -> str:
        if not val:
            return ""
        try:
            return f"{float(val):,.0f}".replace(",", " ")
        except (ValueError, TypeError):
            return str(val)


class OzonParser(BaseParser):
    """
    Parse Ozon search results by keyword.
    """

    BASE_URL = "https://www.ozon.ru"
    SEARCH_URL = "https://www.ozon.ru/api/entrypoint/v2/entrypoint"

    async def search(
        self,
        query: str,
        max_pages: int = 5,
    ) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        seen_articles: set = set()

        for page in range(1, max_pages + 1):
            params = {
                "text": query,
                "page": page,
                "layout_container": "searchMegapagination",
                "layout_page_index": page,
            }
            headers = {
                **self._headers(),
                "X-O3-AppName": "dstr",
                "X-Ozone-Token": "",
            }
            html = await self._request(
                self.SEARCH_URL, params=params, headers=headers
            )
            if not html:
                break

            items = self._extract_items(html, query)
            for item in items:
                art = item["article"]
                if art not in seen_articles:
                    seen_articles.add(art)
                    results.append(item)

            await self._wait()
            if not items:
                break

        return results

    def _extract_items(
        self, html: str, query: str
    ) -> List[Dict[str, Any]]:
        soup = BeautifulSoup(html, "lxml")
        items = []

        for card in soup.select(
            "[data-widget=searchResultV2] a, "
            ".tile-hover-target, "
            "[class*=product-card]"
        ):
            link = card if card.name == "a" else card.find_parent("a")
            if not link:
                continue
            href = link.get("href", "")
            if not href.startswith("http"):
                href = "https://www.ozon.ru" + href

            article_match = re.search(r"/(\d+)/", href)
            article = article_match.group(1) if article_match else ""

            title_el = card.select_one(
                "[class*=name], [class*=title], [class*=product-name]"
            )
            title = title_el.get_text(strip=True) if title_el else ""

            price_el = card.select_one(
                "[class*=price], [class*=cost], [class*=current-price]"
            )
            price = price_el.get_text(strip=True) if price_el else ""

            rating_el = card.select_one("[class*=rating], [class*=star]")
            rating = rating_el.get_text(strip=True) if rating_el else "0"

            if article:
                items.append(
                    {
                        "title": title,
                        "price": price,
                        "old_price": "",
                        "rating": float(
                            re.search(r"[\d.]+", rating).group()
                        )
                        if re.search(r"[\d.]+", rating)
                        else 0.0,
                        "reviews": 0,
                        "article": article,
                        "url": href,
                        "query": query,
                    }
                )

        return items
