# mtg-ev: read this first (every session)

Static site (https://mtg-ev.pages.dev) showing what Magic sealed products are worth: expected card value vs sealed
price, on Cardmarket (EUR) and TCGplayer (USD). Python pipeline `pipeline/` → data branch `data` → Astro site `site/`.
Values, in order: **trust** (every number explained, never a guessed number), speed, looks.
**Conservative by default:** never raise a price on a guess (err low); when unsure, keep the number and flag it
"to check" for the user, who is the human debugger; no special cases (a token is a card like any other).

## Start here: read only what your role needs
| role | read | do not read |
|---|---|---|
| PM | `RESUME.md` (state, plan, team), then the area files a decision needs | code, unless reviewing a diff |
| Data (Ada) | `pipeline/CLAUDE.md`, `pipeline/DECISIONS.md` | `site/`, `RESUME.md` |
| Site (Builder) | `site/CLAUDE.md`, `site/DECISIONS.md` | `pipeline/`, `RESUME.md` |
| Verifier (Quinn) | `pipeline/verify/CLAUDE.md`, `pipeline/DECISIONS.md` | the engine's code |
| Reader (tester) | nothing: only the preview URL and the task in the brief | everything |
`docs/product-schema.md` is the data format between pipeline and site. `docs/decisions-history.md` is the archive
of every ruling's reasons: open it only to learn why a rule exists. A brief names the files to touch; start there.

## Environment (Windows)
- Python: `.venv/Scripts/python.exe`. Bash: `export PATH="/c/Program Files/nodejs:/c/Program Files/GitHub CLI:$PATH"`.
- PowerShell: `$env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')`
- Everything at once: `bash scripts/check_all.sh` (pytest + sample site build + `npm run check`, ~45 s);
  `MTGEV_SAMPLE=0` for full data (once per round, before a merge). Area-only loops: in each area's CLAUDE.md.
- 7.9 GB PC: ≤ 3 workers for `--all`; scratch files in your session scratchpad, never in the repo.

## Work rules (strict: they keep the project small)
1. **General rules only.** No set codes, product names or ids in code (exceptions: `verify/` pilots, tests). Drive
   every rule by data fields; if the data cannot express it, stop and ask the PM.
2. **One source of truth.** Every constant, label and threshold is defined once; the site reads what it needs from the
   pipeline's output (rule thresholds and labels: `rules.json`, never restated in `site/`). Before adding a helper,
   grep for an existing one.
3. **Leave it smaller.** Delete what your change makes unused (code, tests, CSS, docs); no commented-out code, no
   unused exports, no "kept for later". Report the net line change of code (excluding data files).
4. **Short comments.** A comment says what and why in ≤ 2 lines, citing "DECISIONS N" for a ruling. No dates, quotes,
   measurements or stories in code: those go to `docs/decisions-history.md`.
5. **Size limits.** A file over 400 lines or a function over 60: split it by job before adding to it (known
   offenders: `build_products.py`, `ProductPanel.astro`, `methodology.astro`).
6. **Fixed docs.** No new `.md` files without the PM. Rulings: one bullet each in the area's `DECISIONS.md`, edited in
   place; long form in the history file. Trust first: never publish a number we cannot explain.
7. **Tests per rule.** Each data rule has its test file; fix a test's cause, never loosen it to pass without saying why.
8. **Measure, decide, build.** A new or changed rule starts as a proposal with no code: per rule ≤ 10 lines with
   counts on the full data, 2-3 real examples and the options. The user decides in chat; then it is implemented with
   the decided numbers. An implementer never picks a threshold or a direction on its own.

## Git and reports
- Agents work on the branch the brief names, in this folder; never push `main` (the PM reviews and merges).
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Never put the user's email in
  external requests.
- Never print big JSON (extract a few fields). Read page text, not screenshots, unless judging looks.
- Report ≤ 20 lines: what changed, before → after for any published number, check results, net lines. Stop every
  background process you started (runs, servers, watchers) and say so.
