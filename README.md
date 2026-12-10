# mtg-ev

Expected value and Monte Carlo value distribution of a Magic: The Gathering **Champions of Kamigawa** booster
pack, on Cardmarket (EUR) and TCGplayer (USD). Static site, zero JavaScript.

## Regenerate data (Windows, from repo root)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r pipeline\requirements.txt
.venv\Scripts\python pipeline\build_data.py      # downloads MTGJSON, writes data/out/chk.json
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

See `DECISIONS.md` for all assumptions. Data: MTGJSON (MIT). mtg-ev is unofficial Fan Content permitted under the Fan
Content Policy. Not approved/endorsed by Wizards.
