<p align="center"><img src="docs/banner.png" alt="Website data, straight to your sheet" width="100%"></p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/dependencies-none-4ADE80?style=flat-square" alt="no dependencies">
  <img src="https://img.shields.io/badge/output-CSV%20%7C%20Google%20Sheets%20%7C%20Dashboard-F2A93B?style=flat-square" alt="outputs">
  <img src="https://img.shields.io/badge/tests-25%20passing-4ADE80?style=flat-square" alt="23 tests passing">
  <img src="https://img.shields.io/badge/license-MIT-blue?style=flat-square" alt="MIT">
</p>

> Somewhere, someone is opening 40 browser tabs every Monday to copy competitor prices into a spreadsheet. 😩
>
> This template does it for them: it collects the listings, spots what changed since last time, and draws a
> dashboard, politely, without hammering the website.

---

## 📊 The dashboard

One command turns two runs into this:

<p align="center"><img src="docs/dashboard.png" alt="Price watch dashboard" width="95%"></p>

Price drops in green, rises in red, new products, delisted products and sell-outs, all in one glance.

## ⚡ The whole thing in three commands

<p align="center"><img src="docs/terminal.png" alt="Scrape, compare, test" width="90%"></p>

```bash
python -m scraper.books --pages 3 --csv docs/run-1.csv      # 1. collect
python -m scraper.report --old docs/run-1.csv \
       --new docs/run-2.csv --usd-rate 1.27 --html docs/report.html  # 2. compare + dashboard
python -m unittest                                           # 3. prove it works
```

Demo target: [books.toscrape.com](https://books.toscrape.com), a public sandbox built for scraping practice. It lists
prices in British pounds, so the report converts them to **US dollars** with `--usd-rate` (1.27 used here as an example
rate; pass today's rate, or leave it off to keep the site's own currency).

## 🔁 How a run works

```mermaid
flowchart LR
    R{🤖 robots.txt<br>says OK?} -->|no| STOP([✋ Stop politely])
    R -->|yes| P[📄 Fetch page]
    P -->|429 / 5xx / network| W[⏳ Wait 2s, 4s…<br>retry]
    W --> P
    P --> X[🔍 Parse listings]
    X --> D[🧹 Drop duplicates]
    D -->|next page?| Z[😴 Pause 1s] --> P
    D -->|last page| O[(💾 CSV / Google Sheet)]
    O --> C[⚖️ Compare with last run]
    C --> H[📊 Dashboard]
```

## 🤝 A good citizen, built not to break

| | Feature | Why it matters |
|---|---|---|
| 🤖 | Checks `robots.txt` first | Stops if the site says no |
| 😴 | Pauses between pages and caps the page count | Never hammers anyone's server |
| 🔁 | Retries 429 / 5xx / network errors with growing waits | Survives a flaky afternoon |
| 🚫 | A 404 fails fast | Doesn't waste time retrying what's gone |
| ♻️ | De-duplicates by URL | Even if pagination loops back on itself |
| ✂️ | Full titles from the link, not the `"A Light in the ..."` text | Clean data, no truncation |
| 💵 | `--usd-rate` converts any currency to US dollars | Reports in the money you think in |
| 🔤 | UTF-8 with BOM | Excel shows $, €, £ and accents properly |
| 🔒 | HTML-escapes everything in the dashboard | A product called `<script>` can't hijack your report |

## 📗 Send it to Google Sheets

```bash
pip install gspread
python -m scraper.books --pages 5 \
  --sheet-url "https://docs.google.com/spreadsheets/d/..." --creds service-account.json
```

Share the sheet with the service account's email first. The key file stays out of git (`.gitignore` covers it).
Run it daily with Task Scheduler, cron or GitHub Actions and the sheet keeps itself up to date.

<details>
<summary><b>🔧 Point it at a different website</b></summary>

Only `parse_page()` knows the site's layout. Teach it the new listing markup and everything else keeps working:
fetching, retries, pagination, de-duplication, CSV, Sheets and the dashboard.

Only scrape public data, follow the site's terms, and never collect personal information.
</details>

<details>
<summary><b>🧪 What the 25 tests cover</b></summary>

Tests run against saved copies of real pages (first and last), so they're fast and never touch the site:

- parsing: 20 books per page, full titles, ratings, stock, absolute URLs, the last page has no "next"
- prices in £, $ and € (and the classic `Â£` encoding glitch)
- pagination, page limits and loops, polite pauses
- retries with backoff, giving up, 404s not retried
- CSV round-trips with symbols, Sheets needing credentials, robots.txt blocking
- comparisons: new, gone, price up/down, sold out, unchanged runs, empty runs
- converting prices to US dollars, dashboard escaping and rendering
</details>

<sub>About the demo data: the sandbox's prices never change, so `docs/run-2.csv` is made by
[`demo/simulate_next_run.py`](demo/simulate_next_run.py) from a real run, with a few deterministic changes. On a real
store, the second run is simply tomorrow's scrape.</sub>

---

<p align="center">
<b>Need data collected for your business?</b><br>
A sample build by <b>Scout Studios</b>, made with Claude Code. I build scrapers that feed Google Sheets,<br>
CSV or a dashboard, on a schedule, with alerts when something changes.<br>
<b>Find Scout Studios on Upwork or Fiverr.</b>
</p>

<p align="center"><sub>MIT licensed</sub></p>
