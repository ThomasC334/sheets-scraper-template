"""Scrape product listings into CSV or Google Sheets.

Demo target: https://books.toscrape.com, a public sandbox built for scraping practice.
Swap `parse_page` for any other site's listing layout; the fetch, retry, pagination and output
code stays the same.
"""
from __future__ import annotations

import argparse
import csv
import time
import urllib.robotparser
from dataclasses import asdict, dataclass, fields
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable, Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import Request, urlopen

BASE = "https://books.toscrape.com/catalogue/"
USER_AGENT = "ScoutStudios-ScraperTemplate/1.0 (+demo; respects robots.txt)"
RATINGS = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}


@dataclass
class Book:
    title: str
    price: float
    currency: str
    rating: int
    in_stock: bool
    url: str


class _ListingParser(HTMLParser):
    """Collects one dict per <article class="product_pod"> plus the next-page link."""

    def __init__(self) -> None:
        super().__init__()
        self.items: list[dict] = []
        self.next_href: str | None = None
        self._cur: dict | None = None
        self._field: str | None = None
        self._in_next = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        if tag == "article" and "product_pod" in classes:
            self._cur = {"availability": ""}
        elif tag == "li" and "next" in classes:
            self._in_next = True
        elif tag == "a" and self._in_next:
            self.next_href = a.get("href")
        if self._cur is None:
            return
        if tag == "p" and "star-rating" in classes:
            self._cur["rating"] = next((c for c in classes if c in RATINGS), "")
        elif tag == "h3":
            self._field = "h3"
        elif tag == "a" and self._field == "h3":
            self._cur["title"] = a.get("title", "")
            self._cur["href"] = a.get("href", "")
        elif tag == "p" and "price_color" in classes:
            self._field = "price"
        elif tag == "p" and "availability" in classes:
            self._field = "availability"

    def handle_endtag(self, tag):
        if tag == "article" and self._cur is not None:
            self.items.append(self._cur)
            self._cur = None
        elif tag == "li":
            self._in_next = False
        if tag in ("h3", "p"):
            self._field = None

    def handle_data(self, data):
        if self._cur is None or self._field is None:
            return
        if self._field == "price":
            self._cur["price"] = self._cur.get("price", "") + data.strip()
        elif self._field == "availability":
            self._cur["availability"] += data.strip()


def parse_price(text: str) -> tuple[float, str]:
    """'£51.77' -> (51.77, 'GBP'). Raises ValueError on anything else."""
    symbols = {"£": "GBP", "$": "USD", "€": "EUR"}
    text = text.strip().replace("Â", "")  # tolerate pages decoded with the wrong charset
    if not text or text[0] not in symbols:
        raise ValueError(f"unrecognised price: {text!r}")
    return round(float(text[1:].replace(",", "")), 2), symbols[text[0]]


def parse_page(html: str, page_url: str) -> tuple[list[Book], str | None]:
    """Return the books on one listing page and the absolute URL of the next page (or None)."""
    p = _ListingParser()
    p.feed(html)
    books = []
    for it in p.items:
        price, cur = parse_price(it.get("price", ""))
        books.append(
            Book(
                title=it.get("title", "").strip(),
                price=price,
                currency=cur,
                rating=RATINGS.get(it.get("rating", ""), 0),
                in_stock="in stock" in it["availability"].lower(),
                url=urljoin(page_url, it.get("href", "")),
            )
        )
    next_url = urljoin(page_url, p.next_href) if p.next_href else None
    return books, next_url


def fetch(url: str, retries: int = 3, backoff: float = 2.0, sleep: Callable[[float], None] = time.sleep) -> str:
    """GET a page as text, retrying network errors and 429/5xx responses with growing waits."""
    last: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            with urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=20) as r:
                return r.read().decode("utf-8")
        except HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                raise
            last = e
        except URLError as e:
            last = e
        if attempt < retries:
            sleep(backoff * attempt)
    raise RuntimeError(f"giving up on {url} after {retries} tries: {last}")


def allowed_by_robots(url: str) -> bool:
    rp = urllib.robotparser.RobotFileParser(urljoin(url, "/robots.txt"))
    try:
        rp.read()
    except (URLError, OSError):
        return True  # no robots.txt reachable: treat as allowed, like browsers and crawlers do
    return rp.can_fetch(USER_AGENT, url)


def scrape(
    start_url: str,
    max_pages: int = 50,
    delay: float = 1.0,
    get: Callable[[str], str] = fetch,
    sleep: Callable[[float], None] = time.sleep,
) -> list[Book]:
    """Follow 'next' links from start_url, politely, and return unique books in page order."""
    seen: set[str] = set()
    out: list[Book] = []
    url: str | None = start_url
    pages = 0
    while url and pages < max_pages:
        books, url = parse_page(get(url), url)
        pages += 1
        for b in books:
            if b.url not in seen:
                seen.add(b.url)
                out.append(b)
        if url:
            sleep(delay)
    return out


DEFAULT_USD_RATE = 1.27  # example GBP -> USD rate for the demo site; pass today's rate with --usd-rate


def to_usd(books: Iterable[Book], rate: float) -> list[Book]:
    """Convert prices to US dollars. Books already in USD are left alone."""
    out = []
    for b in books:
        if b.currency != "USD":
            b = Book(b.title, round(b.price * rate, 2), "USD", b.rating, b.in_stock, b.url)
        out.append(b)
    return out


def write_csv(books: Iterable[Book], path: Path) -> int:
    rows = [asdict(b) for b in books]
    with open(path, "w", newline="", encoding="utf-8-sig") as f:  # BOM so Excel shows £ and accents
        w = csv.DictWriter(f, fieldnames=[fl.name for fl in fields(Book)])
        w.writeheader()
        w.writerows(rows)
    return len(rows)


def write_sheet(books: list[Book], sheet_url: str, creds_file: str, tab: str = "Books") -> int:
    """Replace a Google Sheet tab with the results. Needs `pip install gspread` and a service account."""
    import gspread  # optional dependency, only needed for Sheets output

    ws_book = gspread.service_account(filename=creds_file).open_by_url(sheet_url)
    try:
        ws = ws_book.worksheet(tab)
    except gspread.WorksheetNotFound:
        ws = ws_book.add_worksheet(tab, rows=len(books) + 1, cols=len(fields(Book)))
    header = [fl.name for fl in fields(Book)]
    ws.clear()
    ws.update([header] + [[getattr(b, h) for h in header] for b in books])
    return len(books)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--start", default=BASE + "page-1.html")
    ap.add_argument("--pages", type=int, default=3, help="max listing pages to read (default 3)")
    ap.add_argument("--delay", type=float, default=1.0, help="seconds between pages (default 1)")
    ap.add_argument("--csv", default="books.csv")
    ap.add_argument("--sheet-url", help="Google Sheet URL to write to instead of only CSV")
    ap.add_argument("--creds", help="service account JSON file (keep it out of git)")
    ap.add_argument("--usd-rate", type=float, default=DEFAULT_USD_RATE,
                    help=f"convert prices to US dollars at this rate (default {DEFAULT_USD_RATE})")
    a = ap.parse_args(argv)

    if not allowed_by_robots(a.start):
        print(f"robots.txt disallows {a.start}; stopping.")
        return 2
    books = to_usd(scrape(a.start, max_pages=a.pages, delay=a.delay), a.usd_rate)
    n = write_csv(books, Path(a.csv))
    print(f"saved {n} books to {a.csv}")
    if a.sheet_url:
        if not a.creds:
            ap.error("--sheet-url needs --creds")
        write_sheet(books, a.sheet_url, a.creds)
        print("updated Google Sheet")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
