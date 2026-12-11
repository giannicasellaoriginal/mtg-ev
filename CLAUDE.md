# mtg-ev: stable facts for every session

Static site (https://mtg-ev.pages.dev) valuing MTG sealed products. Python pipeline in `pipeline/`, data in
`data/out/`, Astro site in `site/`. The PM's state and plan live in `RESUME.md`; current rulings in `DECISIONS.md` (full record: `docs/decisions-history.md`).

## Environment (Windows)
- Python: `.venv/Scripts/python.exe` (plain `python` may not exist).
- Bash: prefix PATH: `export PATH="/c/Program Files/nodejs:/c/Program Files/GitHub CLI:$PATH"`.
- PowerShell: refresh PATH first:
  `$env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')`

## Commands
- Everything at once: `bash scripts/check_all.sh` (pytest + site build on ~220 sample products + `npm run check`, ~45 s). Full data: `MTGEV_SAMPLE=0 bash scripts/check_all.sh`.
- Tests: `.venv/Scripts/python.exe -m pytest -q` (paths in `pytest.ini`; golden reference in `pipeline/verify/`).
- Site: `cd site && npm run build` then `npm run check` (budget checks, `site/scripts/check.mjs`).

## Budgets (DECISIONS 62)
Lighthouse mobile ≥ 95 (one page may drop to 90 for a major documented gain), A11y/BP/SEO 100, CLS ≤ 0.02;
≤ 1 KB inline JS, one `<script>` max, no third-party requests, at most one font (woff2 ≤ 35 KB), no raster images
except the favicon. Page size budgets are in `check.mjs`.

## Rules
- Never push to `main` without PM review. Agents push to their own branch.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Never print big JSON (use `jq`/python to extract a few fields). Read page text, not screenshots, unless visual.
- Every assumption or ruling goes into `DECISIONS.md`. Trust first: never publish a number we can't explain.
- Never put the user's email in external requests.
- Agents: before reporting, stop every background process you started (long --all runs, servers, watchers) and say so in the report.
