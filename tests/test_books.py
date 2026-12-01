import csv
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError, URLError

from scraper import books
from scraper.books import Book, parse_page, parse_price, scrape, write_csv

FIX = Path(__file__).parent / "fixtures"
P1 = (FIX / "books_page1.html").read_text(encoding="utf-8")
P50 = (FIX / "books_page50.html").read_text(encoding="utf-8")
URL1 = books.BASE + "page-1.html"


class ParseTests(unittest.TestCase):
    def test_first_page_has_20_books(self):
        items, nxt = parse_page(P1, URL1)
        self.assertEqual(len(items), 20)
        self.assertEqual(nxt, books.BASE + "page-2.html")

    def test_first_book_fields(self):
        b = parse_page(P1, URL1)[0][0]
        self.assertEqual(b.title, "A Light in the Attic")
        self.assertEqual((b.price, b.currency, b.rating, b.in_stock), (51.77, "GBP", 3, True))
        self.assertEqual(b.url, books.BASE + "a-light-in-the-attic_1000/index.html")

    def test_full_title_not_truncated_link_text(self):
        titles = [b.title for b in parse_page(P1, URL1)[0]]
        self.assertFalse(any(t.endswith("...") for t in titles))

    def test_last_page_has_no_next(self):
        items, nxt = parse_page(P50, books.BASE + "page-50.html")
        self.assertEqual(len(items), 20)
        self.assertIsNone(nxt)

    def test_prices(self):
        self.assertEqual(parse_price("£51.77"), (51.77, "GBP"))
        self.assertEqual(parse_price("Â£1,051.00"), (1051.0, "GBP"))
        self.assertEqual(parse_price("$9.5"), (9.5, "USD"))
        with self.assertRaises(ValueError):
            parse_price("free")

    def test_empty_page(self):
        self.assertEqual(parse_page("<html></html>", URL1), ([], None))


class ScrapeTests(unittest.TestCase):
    def test_follows_next_until_last_page(self):
        pages = {URL1: P1.replace('href="page-2.html"', 'href="page-50.html"'), books.BASE + "page-50.html": P50}
        waits = []
        out = scrape(URL1, get=pages.__getitem__, sleep=waits.append)
        self.assertEqual(len(out), 40)
        self.assertEqual(waits, [1.0])  # polite pause between pages, none after the last

    def test_max_pages_limit(self):
        calls = []
        out = scrape(URL1, max_pages=1, get=lambda u: calls.append(u) or P1, sleep=lambda s: None)
        self.assertEqual((len(calls), len(out)), (1, 20))

    def test_duplicates_removed(self):
        loop = P1.replace('href="page-2.html"', 'href="page-1.html"')
        out = scrape(URL1, max_pages=3, get=lambda u: loop, sleep=lambda s: None)
        self.assertEqual(len(out), 20)


class FetchTests(unittest.TestCase):
    def _resp(self, body):
        r = mock.MagicMock()
        r.__enter__.return_value.read.return_value = body.encode()
        return r

    def test_retries_then_succeeds(self):
        errs = [URLError("down"), HTTPError(URL1, 503, "busy", {}, None), self._resp("ok")]
        waits = []
        with mock.patch.object(books, "urlopen", side_effect=errs):
            self.assertEqual(books.fetch(URL1, sleep=waits.append), "ok")
        self.assertEqual(waits, [2.0, 4.0])

    def test_gives_up_after_retries(self):
        with mock.patch.object(books, "urlopen", side_effect=URLError("down")):
            with self.assertRaises(RuntimeError):
                books.fetch(URL1, retries=2, sleep=lambda s: None)

    def test_404_is_not_retried(self):
        with mock.patch.object(books, "urlopen", side_effect=HTTPError(URL1, 404, "nf", {}, None)) as m:
            with self.assertRaises(HTTPError):
                books.fetch(URL1, sleep=lambda s: None)
        self.assertEqual(m.call_count, 1)


class CurrencyTests(unittest.TestCase):
    def test_converts_to_usd(self):
        out = books.to_usd([Book("A", 10.0, "GBP", 3, True, "u")], 1.27)
        self.assertEqual((out[0].price, out[0].currency), (12.7, "USD"))

    def test_usd_left_alone(self):
        b = Book("A", 10.0, "USD", 3, True, "u")
        self.assertIs(books.to_usd([b], 1.27)[0], b)

    def test_cli_saves_dollars_by_default(self):
        with mock.patch.object(books, "allowed_by_robots", return_value=True),              mock.patch.object(books, "scrape", return_value=[Book("A", 10.0, "GBP", 3, True, "u")]),              tempfile.TemporaryDirectory() as d, mock.patch("builtins.print"):
            p = Path(d) / "o.csv"
            books.main(["--csv", str(p)])
            row = next(csv.DictReader(open(p, encoding="utf-8-sig", newline="")))
        self.assertEqual((row["price"], row["currency"]), ("12.7", "USD"))


class OutputTests(unittest.TestCase):
    def test_csv_round_trip_keeps_symbols(self):
        rows = [Book("Café £ Guide", 1.5, "GBP", 5, False, "http://x/1")]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "out.csv"
            self.assertEqual(write_csv(rows, p), 1)
            with open(p, encoding="utf-8-sig", newline="") as f:
                got = list(csv.DictReader(f))
        self.assertEqual(got[0]["title"], "Café £ Guide")
        self.assertEqual(got[0]["in_stock"], "False")

    def test_sheet_url_requires_creds(self):
        with mock.patch.object(books, "allowed_by_robots", return_value=True), \
             mock.patch.object(books, "scrape", return_value=[]), \
             tempfile.TemporaryDirectory() as d, \
             mock.patch("sys.stderr"), mock.patch("builtins.print"):
            with self.assertRaises(SystemExit):
                books.main(["--csv", str(Path(d) / "o.csv"), "--sheet-url", "https://docs.google.com/x"])

    def test_robots_block_stops_run(self):
        with mock.patch.object(books, "allowed_by_robots", return_value=False), mock.patch("builtins.print"):
            self.assertEqual(books.main([]), 2)


if __name__ == "__main__":
    unittest.main()
