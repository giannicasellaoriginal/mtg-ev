# mtg-ev

What a sealed Magic: The Gathering booster is worth: the expected value and the simulated value distribution of a
**Champions of Kamigawa** booster versus its sealed market price, on Cardmarket (EUR) and TCGplayer (USD). Static
site, one 300-byte script. Live at https://mtg-ev.pages.dev/. Next: every MTG product (`ROADMAP.md`).

- `pipeline/`: Python. Downloads MTGJSON, the Cardmarket price guide, tcgcsv and ECB rates, then writes
  `data/out/chk.json` and `data/out/history/*.jsonl`.
- `site/`: Astro. Reads `data/out/` at build time.
- `DECISIONS.md`: the rulings that apply today; `docs/decisions-history.md`: the full record. The methodology page has the formulas and worked numbers.

**Updates:** `.github/workflows/daily.yml` runs at 12:30 UTC: tests, build, then a commit of `data/out/` to `main`;
then every sealed product (`--all`), force-pushed as one commit to the orphan `data` branch (DECISIONS 78).
Cloudflare Pages deploys every push (root `site`, `npm run build`, output `dist`). `site-check.yml` builds the site
and runs `npm run check` (links, size and JavaScript budgets, legal text) on every push.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r pipeline\requirements.txt
.venv\Scripts\python pipeline\build_data.py           # add --offline to reuse pipeline/cache
.venv\Scripts\python -m pytest -q
```

```powershell
cd site; npm install; npm run build; npm run check; npm run preview
```

Raw data at `/data/chk.json` and `/data/history/`. Data: MTGJSON (MIT), Cardmarket, TCGplayer via tcgcsv.com, ECB.
mtg-ev is unofficial Fan Content permitted under the Fan Content Policy. Not approved/endorsed by Wizards.
