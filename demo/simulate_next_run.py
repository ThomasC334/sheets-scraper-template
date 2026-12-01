"""Make a 'next day' copy of a real scrape with a few changes, so the dashboard has something to show.

books.toscrape.com is a static sandbox: its prices never change. On a real store the second run comes
from running the scraper again; here we simulate it. Deterministic, so the demo output is reproducible.
"""
import csv
import sys

src, dst = sys.argv[1], sys.argv[2]
with open(src, encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

drops = {2: 0.75, 7: 0.85, 13: 0.9}   # row index -> price multiplier
rises = {4: 1.12, 18: 1.2}
for i, m in {**drops, **rises}.items():
    rows[i]["price"] = f"{float(rows[i]['price']) * m:.2f}"
rows[10]["in_stock"] = "False"            # sells out
gone = rows.pop(25)                         # delisted
rows.append({**rows[0], "title": "The Lantern Keeper's Map", "price": "17.99",
             "rating": "5", "url": rows[0]["url"].replace("a-light-in-the-attic_1000", "the-lantern-keepers-map_1001")})

with open(dst, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys())
    w.writeheader()
    w.writerows(rows)
print(f"wrote {dst}: {len(rows)} rows (removed: {gone['title']})")
