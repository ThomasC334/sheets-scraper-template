import tempfile
import unittest
from pathlib import Path

from scraper.books import Book, write_csv
from scraper.report import compare, load, render_html, summary_text


def b(n, price, stock=True, rating=3):
    return Book(f"Book {n}", price, "GBP", rating, stock, f"http://x/{n}")


class CompareTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        write_csv([b(1, 10.0), b(2, 20.0), b(3, 30.0, stock=True), b(4, 40.0)], d / "old.csv")
        write_csv([b(1, 10.0), b(2, 15.0), b(3, 33.0, stock=False), b(5, 50.0, rating=5)], d / "new.csv")
        self.old, self.new = load(d / "old.csv"), load(d / "new.csv")
        self.c = compare(self.old, self.new)

    def tearDown(self):
        self.tmp.cleanup()

    def test_types_restored_from_csv(self):
        r = self.new["http://x/3"]
        self.assertEqual((r["price"], r["in_stock"], r["rating"]), (33.0, False, 3))

    def test_added_and_removed(self):
        self.assertEqual([r["title"] for r in self.c.added], ["Book 5"])
        self.assertEqual([r["title"] for r in self.c.removed], ["Book 4"])

    def test_price_changes_biggest_drop_first(self):
        moves = [(r["title"], o, n) for r, o, n in self.c.price_changes]
        self.assertEqual(moves, [("Book 2", 20.0, 15.0), ("Book 3", 30.0, 33.0)])

    def test_stock_change(self):
        self.assertEqual([(r["title"], s) for r, s in self.c.stock_changes], [("Book 3", False)])
        self.assertEqual(self.c.total, 5)

    def test_unchanged_runs_have_no_changes(self):
        self.assertEqual(compare(self.old, self.old).total, 0)

    def test_summary_text(self):
        s = summary_text(self.c)
        self.assertIn("5 changes: 1 new, 1 gone, 2 price changes, 1 stock changes", s)
        self.assertIn("DOWN -25%  20.00 -> 15.00  Book 2", s)

    def test_html_dashboard_escapes_titles(self):
        self.c.added[0]["title"] = "<script>alert(1)</script>"
        page = render_html(self.new, self.c)
        self.assertNotIn("<script>alert", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertIn("Products tracked", page)
        self.assertIn("<svg", page)

    def test_usd_conversion(self):
        usd = load(Path(self.tmp.name) / "new.csv", usd_rate=1.27)
        self.assertEqual((usd["http://x/2"]["price"], usd["http://x/2"]["currency"]), (19.05, "USD"))
        page = render_html(usd, compare(usd, usd))
        self.assertIn("$", page)
        self.assertNotIn("£", page)

    def test_summary_shows_dollar_sign(self):
        self.assertIn("$20.00 -> $15.00", summary_text(self.c, "$"))

    def test_empty_run_does_not_crash(self):
        page = render_html({}, compare({}, {}))
        self.assertIn("No price changes", page)


if __name__ == "__main__":
    unittest.main()
