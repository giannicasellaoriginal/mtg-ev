# mtg-ev

Expected value and Monte Carlo value distribution of a Magic: The Gathering **Champions of Kamigawa** booster
pack, on Cardmarket (EUR) and TCGplayer (USD): full EV, EV excluding bulk (cards under 2.00 EUR / 2.00 USD count as 0),
and the simulated distribution of pack values. Static site, zero JavaScript. Live at https://mtg-ev.pages.dev/.

## How it updates

`.github/workflows/daily.yml` runs every day at 12:30 UTC (and on demand from the Actions tab, "Run workflow"):
tests, then `pipeline/build_data.py`, then it commits `data/out/` to `main` if anything changed. Cloudflare Pages
deploys every push to `main`. Each run also adds a line to `data/out/history/chk.jsonl` (one per day; re-runs on
the same date replace that date's line; lines are keyed by price date).

The first ~90 days of history were reconstructed once with `pipeline/backfill.py` (from MTGJSON's `AllPrices`
file, same calculation, each day's own prices). It doesn't need to run again; rerunning it never overwrites lines
written by the daily job.

## Regenerate data (Windows, from repo root)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r pipeline\requirements.txt
.venv\Scripts\python pipeline\build_data.py      # downloads MTGJSON, writes data/out/chk.json + history
.venv\Scripts\python pipeline\build_data.py --offline   # reuse pipeline/cache instead of downloading
.venv\Scripts\python -m pytest -q
```

## Build the site

```powershell
cd site
npm install
npm run build      # output in site/dist
npm run preview
```

Deployed on Cloudflare Pages: root directory `site`, build command `npm run build`, output `dist`.

Constants (bulk thresholds, simulation size, seed) are at the top of `pipeline/build_data.py`. See `DECISIONS.md`
for all assumptions and the methodology page for formulas and worked numbers. Planned features: `ROADMAP.md`.

The site also publishes the raw data at `/data/chk.json` and `/data/history/chk.jsonl`, and every card's numbers at `/cards/`. Data: MTGJSON (MIT). mtg-ev is unofficial Fan Content permitted under the Fan
Content Policy. Not approved/endorsed by Wizards.
