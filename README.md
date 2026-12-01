# Scraper to Google Sheets (template)

Collect product listings from a website into a CSV file or a Google Sheet, politely and reliably.
Pure Python standard library; Google Sheets output is optional.

Demo target: [books.toscrape.com](https://books.toscrape.com), a public sandbox made for scraping practice.

## Run it

```bash
python -m scraper.books --pages 2 --csv books.csv
# saved 40 books to books.csv
```

Sample output ([docs/sample-output.csv](docs/sample-output.csv)):

| title | price | currency | rating | in_stock |
|---|---|---|---|---|
| A Light in the Attic | 51.77 | GBP | 3 | True |
| Tipping the Velvet | 53.74 | GBP | 1 | True |
| Soumission | 50.1 | GBP | 1 | True |

### Send it to Google Sheets

```bash
pip install gspread
python -m scraper.books --pages 5 --sheet-url "https://docs.google.com/spreadsheets/d/..." --creds service-account.json
```

Share the sheet with the service account's email first. Keep the JSON key out of git (`.gitignore` covers it).
Run it on a schedule with Windows Task Scheduler, cron or GitHub Actions for a sheet that stays up to date.

## Built to be a good citizen and not to break

- **Checks robots.txt** before starting, and stops if the site says no.
- **Polite pacing**: a pause between pages (default 1 second), and a page limit.
- **Retries** network errors and 429/5xx responses with growing waits; a 404 fails fast instead.
- **No duplicates**, even if pagination loops back.
- **Full titles** taken from the link attribute, not the truncated text on the page.
- **Excel-friendly CSV**: UTF-8 with BOM, so £, € and accents display correctly.

## Adapt it to another site

Only `parse_page()` knows the site's layout. Point it at the new listing markup and keep everything else:
fetching, retries, pagination, de-duplication and output. Only scrape public data, follow the site's terms, and
never collect personal information.

## Tested

```bash
python -m unittest   # 15 tests
```

Runs against saved copies of real pages (first and last page), so tests are fast and don't hit the site:
parsing, prices in several currencies, pagination to the last page, page limits, duplicate loops, retry and
give-up behavior, 404 handling, CSV symbols, robots.txt blocking and missing Sheets credentials.

## Need data collected for your business?

A sample build by **Scout Studios**, made with Claude Code. I build scrapers that feed Google Sheets, CSV or a
dashboard, on a schedule, with alerts when something changes. Find Scout Studios on Upwork or Fiverr.

## License

MIT
