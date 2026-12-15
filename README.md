# mtg-ev

What Magic: The Gathering sealed products are worth: expected value and value distribution of the cards inside every
MTGJSON paper sealed product, compared with its sealed price, on Cardmarket (EUR) and TCGplayer (USD).
Live at https://mtg-ev.pages.dev/.

- `pipeline/`: Python. `build_products.py` values the products (engine in `pipeline/products/`); the independent
  check lives in `pipeline/verify/`. Inputs: MTGJSON, Cardmarket price guide, tcgcsv, ECB rates.
- `site/`: Astro. Reads the pipeline output at build time.
- `docs/methodology.md`: how a number is made, in full (the short version: https://mtg-ev.pages.dev/methodology/).
- `CLAUDE.md`: where to start and the work rules; `pipeline/DECISIONS.md` and `site/DECISIONS.md`: rulings in force;
  `docs/decisions-history.md`: their full record; `PLAN.md`: the plan.

**Updates:** `.github/workflows/daily.yml` (12:30 UTC) values every product and force-pushes the output to the orphan
`data` branch; Cloudflare Pages builds `main` from it.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r pipeline\requirements.txt
bash scripts/check_all.sh          # tests + site build on a sample + site checks
```

Data: MTGJSON (MIT), Cardmarket, TCGplayer via tcgcsv.com, ECB. mtg-ev is unofficial Fan Content permitted under the
Fan Content Policy. Not approved/endorsed by Wizards.
