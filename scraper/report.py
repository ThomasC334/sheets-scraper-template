"""Compare two scraper runs and build a one-page HTML dashboard.

    python -m scraper.report --old docs/run-monday.csv --new docs/run-tuesday.csv --html docs/report.html
"""
from __future__ import annotations

import argparse
import csv
import html
from dataclasses import dataclass, field
from pathlib import Path


SYMBOLS = {"GBP": "£", "USD": "$", "EUR": "€"}


def load(path: Path, usd_rate: float | None = None) -> dict[str, dict]:
    """Read a scraper CSV into {url: row}, with numbers converted.

    usd_rate converts every price to US dollars (e.g. 1.27 for GBP -> USD).
    """
    with open(path, encoding="utf-8-sig", newline="") as f:
        out = {}
        for r in csv.DictReader(f):
            r["price"] = float(r["price"])
            if usd_rate:
                r["price"] = round(r["price"] * usd_rate, 2)
                r["currency"] = "USD"
            r["rating"] = int(r["rating"])
            r["in_stock"] = r["in_stock"] == "True"
            out[r["url"]] = r
    return out


@dataclass
class Changes:
    added: list[dict] = field(default_factory=list)
    removed: list[dict] = field(default_factory=list)
    price_changes: list[tuple[dict, float, float]] = field(default_factory=list)  # (row, old, new)
    stock_changes: list[tuple[dict, bool]] = field(default_factory=list)  # (row, now_in_stock)

    @property
    def total(self) -> int:
        return len(self.added) + len(self.removed) + len(self.price_changes) + len(self.stock_changes)


def compare(old: dict[str, dict], new: dict[str, dict]) -> Changes:
    c = Changes()
    for url, row in new.items():
        before = old.get(url)
        if before is None:
            c.added.append(row)
            continue
        if abs(before["price"] - row["price"]) >= 0.01:
            c.price_changes.append((row, before["price"], row["price"]))
        if before["in_stock"] != row["in_stock"]:
            c.stock_changes.append((row, row["in_stock"]))
    c.removed = [row for url, row in old.items() if url not in new]
    c.price_changes.sort(key=lambda t: t[2] - t[1])  # biggest drops first
    return c


def summary_text(c: Changes, symbol: str = "") -> str:
    lines = [f"{c.total} changes: {len(c.added)} new, {len(c.removed)} gone, "
             f"{len(c.price_changes)} price changes, {len(c.stock_changes)} stock changes"]
    for row, old, new in c.price_changes:
        pct = (new - old) / old * 100
        lines.append(f"  {'DOWN' if new < old else 'UP  '} {pct:+.0f}%  {symbol}{old:.2f} -> {symbol}{new:.2f}  {row['title']}")
    return "\n".join(lines)


def _bar_chart(rows: dict[str, dict]) -> str:
    """Inline SVG: number of products per star rating."""
    counts = [sum(1 for r in rows.values() if r["rating"] == s) for s in range(1, 6)]
    top = max(counts) or 1
    bars = []
    for i, n in enumerate(counts):
        h = round(n / top * 120)
        x = 20 + i * 62
        bars.append(
            f'<rect x="{x}" y="{140 - h}" width="44" height="{h}" rx="6" fill="#F2A93B"/>'
            f'<text x="{x + 22}" y="{132 - h}" text-anchor="middle" class="v">{n}</text>'
            f'<text x="{x + 22}" y="160" text-anchor="middle" class="l">{"★" * (i + 1)}</text>'
        )
    return f'<svg viewBox="0 0 330 170" role="img" aria-label="Products by star rating">{"".join(bars)}</svg>'


def render_html(new: dict[str, dict], c: Changes, title: str = "Price watch") -> str:
    e = html.escape
    first = next(iter(new.values()), {})
    cur = SYMBOLS.get(first.get("currency", "USD"), "")
    prices = [r["price"] for r in new.values()]
    avg = sum(prices) / len(prices) if prices else 0
    in_stock = sum(r["in_stock"] for r in new.values())
    tiles = [
        ("Products tracked", f"{len(new)}"),
        ("Average price", f"{cur}{avg:.2f}"),
        ("In stock", f"{in_stock}/{len(new)}"),
        ("Changes since last run", f"{c.total}"),
    ]
    tile_html = "".join(f'<div class="tile"><div class="k">{e(k)}</div><div class="n">{e(v)}</div></div>' for k, v in tiles)
    change_rows = "".join(
        f'<tr><td>{e(r["title"])}</td><td class="num">{cur}{o:.2f}</td><td class="num">{cur}{n:.2f}</td>'
        f'<td class="num {"down" if n < o else "up"}">{(n - o) / o * 100:+.0f}%</td></tr>'
        for r, o, n in c.price_changes
    ) or '<tr><td colspan="4" class="muted">No price changes</td></tr>'
    events = (
        [f'<li><span class="pill new">NEW</span>{e(r["title"])} <b>{cur}{r["price"]:.2f}</b></li>' for r in c.added]
        + [f'<li><span class="pill gone">GONE</span>{e(r["title"])}</li>' for r in c.removed]
        + [f'<li><span class="pill {"new" if s else "gone"}">{"BACK" if s else "SOLD OUT"}</span>{e(r["title"])}</li>' for r, s in c.stock_changes]
    )
    event_html = "".join(events) or '<li class="muted">Nothing new or removed</li>'
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>{e(title)}</title><style>
body{{margin:0;font-family:"Segoe UI",sans-serif;background:#0B1626;color:#FBF3E4;padding:36px 44px}}
h1{{font-family:Bahnschrift,sans-serif;font-size:30px;margin:0 0 4px}} .sub{{color:#A9B6C8;margin-bottom:24px}}
.tiles{{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:22px}}
.tile{{background:#12233A;border:1px solid #24405F;border-radius:14px;padding:16px 18px}}
.k{{color:#A9B6C8;font-size:13px}} .n{{font-family:Bahnschrift,sans-serif;font-size:30px;color:#F2A93B;margin-top:4px}}
.grid{{display:grid;grid-template-columns:1.5fr 1fr;gap:16px}}
.card{{background:#12233A;border:1px solid #24405F;border-radius:14px;padding:18px 20px}}
.card h2{{font-family:Bahnschrift,sans-serif;font-size:15px;letter-spacing:.12em;color:#F2A93B;margin:0 0 12px}}
table{{width:100%;border-collapse:collapse;font-size:14px}} td,th{{padding:7px 6px;border-bottom:1px solid #24405F;text-align:left}}
th{{color:#A9B6C8;font-weight:600}} .num{{text-align:right;white-space:nowrap}} .down{{color:#4ADE80}} .up{{color:#F87171}}
ul{{list-style:none;margin:0;padding:0;font-size:14px}} li{{padding:6px 0;border-bottom:1px solid #24405F}}
.pill{{display:inline-block;font-size:11px;font-weight:700;border-radius:999px;padding:2px 8px;margin-right:8px}}
.pill.new{{background:rgba(74,222,128,.15);color:#4ADE80}} .pill.gone{{background:rgba(248,113,113,.15);color:#F87171}}
svg{{width:100%}} svg .v{{fill:#FBF3E4;font-size:12px}} svg .l{{fill:#A9B6C8;font-size:10px}} .muted{{color:#A9B6C8}}
</style></head><body>
<h1>{e(title)}</h1><div class="sub">Generated by the Scout Studios scraper template</div>
<div class="tiles">{tile_html}</div>
<div class="grid">
 <div class="card"><h2>PRICE CHANGES</h2><table><tr><th>Product</th><th class="num">Was</th><th class="num">Now</th><th class="num">Change</th></tr>{change_rows}</table></div>
 <div><div class="card" style="margin-bottom:16px"><h2>NEW, GONE AND STOCK</h2><ul>{event_html}</ul></div>
 <div class="card"><h2>PRODUCTS BY RATING</h2>{_bar_chart(new)}</div></div>
</div></body></html>"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Compare two scraper runs.")
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--html", help="write a dashboard to this file")
    ap.add_argument("--usd-rate", type=float, help="convert prices to US dollars at this rate, e.g. 1.27 for GBP")
    a = ap.parse_args(argv)
    old, new = load(Path(a.old), a.usd_rate), load(Path(a.new), a.usd_rate)
    c = compare(old, new)
    first = next(iter(new.values()), {})
    print(summary_text(c, SYMBOLS.get(first.get("currency", ""), "")))
    if a.html:
        Path(a.html).write_text(render_html(new, c), encoding="utf-8")
        print(f"dashboard written to {a.html}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
