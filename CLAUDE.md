# mtg-ev: read this first (every session)

Static site (https://mtg-ev.pages.dev) showing what Magic sealed products are worth: expected card value vs sealed
price, on Cardmarket (EUR) and TCGplayer (USD). Python pipeline `pipeline/` → data branch `data` → Astro site `site/`.
GitHub `giannicasellaoriginal/mtg-ev`. `daily.yml` (12:30 UTC; by hand: `gh workflow run daily.yml --ref main`) values
every product with `main`'s pipeline and force-pushes `data`. Cloudflare Pages deploys `main`; branch previews at
`https://<branch>.mtg-ev.pages.dev` use the `data` branch in sample mode. Checks and merges: § Testing.
Values, in order: **trust** (every number explained, never a guessed number), speed, looks.
**Conservative by default:** never raise a price on a guess (err low); when unsure, keep the number and flag it
"to check" for the user, who is the human debugger; no special cases (a token is a card like any other).

## Start here: read only what your role needs
| role | read | do not read |
|---|---|---|
| PM | § PM below, `PLAN.md` (the plan), then the area files a decision needs | code, unless reviewing a diff |
| Data (Ada) | `pipeline/CLAUDE.md`, `pipeline/DECISIONS.md` | `site/`, `PLAN.md` |
| Site (Builder) | `site/CLAUDE.md`, `site/DECISIONS.md` | `pipeline/`, `PLAN.md` |
| Verifier (Quinn) | `pipeline/verify/CLAUDE.md`, `pipeline/DECISIONS.md` | the engine's code |
| Reader (tester) | nothing: only the preview URL and the task in the brief | everything |
`docs/product-schema.md` is the data format between pipeline and site. `docs/decisions-history.md` is the archive
of every ruling's reasons: open it only to learn why a rule exists. A brief names the files to touch; start there.

## Environment (Windows)
- Python: `.venv/Scripts/python.exe`. Bash: `export PATH="/c/Program Files/nodejs:/c/Program Files/GitHub CLI:$PATH"`.
- PowerShell: `$env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')`
- Quick check: `bash scripts/check_all.sh` (pytest + sample site build + `npm run check`, ~1 min); with `site` after it
  when no Python file changed (no pytest). When to run what: § Testing. Area-only loops: in each area's CLAUDE.md.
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
   offenders, functions: `product._value`, `montecarlo.Simulator.run`).
6. **Fixed docs.** No new `.md` files without the PM. Rulings: one bullet each in the area's `DECISIONS.md`, edited in
   place; long form in the history file. Trust first: never publish a number we cannot explain.
7. **Tests per rule.** Each data rule has its test file; fix a test's cause, never loosen it to pass without saying why.
8. **Measure, decide, build.** A new or changed rule starts as a proposal with no code: per rule ≤ 10 lines with
   counts on the full data, 2-3 real examples and the options. The user decides in chat; then it is implemented with
   the decided numbers. An implementer never picks a threshold or a direction on its own.
9. **Methodology follows every fix.** A change to how a number is made updates `docs/methodology.md` in the same
   change, and `/methodology/` only when what that page says is no longer true.

## Testing (user, 15 Dec 2026: no check twice)
1. **Before a push:** the quick check, once, when the work is ready, not after every edit. A tiny change (a word, a
   default) skips it: push and let GitHub check.
2. **On push:** GitHub's "Site check" runs all Python tests and builds and checks every product (~3 min). Do not run the
   full check (`MTGEV_SAMPLE=0`) on the PC, except to look into a failure there.
3. **Quinn** only when a rule that makes a number changes; **Reader** only when layout or navigation changes.
4. **Merge** when "Site check" passed on that commit and the user has seen the preview. Nothing else.
5. **After a merge:** `bash scripts/refresh_live.sh` only if the pipeline changed; else check the live page once deployed.

## Git and reports
- Agents work on the branch the brief names, in this folder; never push `main` (the PM reviews and merges).
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Never put the user's email in
  external requests.
- Never print big JSON (extract a few fields). Read page text, not screenshots, unless judging looks.
- Report ≤ 20 lines: what changed, before → after for any published number, check results, net lines. Stop every
  background process you started (runs, servers, watchers) and say so.

## PM (project manager only)
- **The user:** programmer, no web dev, Windows, often away. Write briefly and plainly; stop only when blocked on
  something only they can do. Priorities: fast, lean sessions; tidy and strict rules; data correctness before new
  features. A preview link before anything structural; a feedback check-in at each round (sketch, build, polish).
- **Plan:** `PLAN.md` is the only planning file; update it when the plan changes, delete what is done. Before a
  chat gets long, update it and tell the user to open a new session.
- **Team:** PM (plan, brief, review diffs, merge, verify live, tag; small edits < ~30 min yourself). **Ada**
  (data), **Builder** (site), **Quinn** (verifier, never reads the engine; audit findings in
  `pipeline/verify/QUESTIONS.md`, cite them), **Reader** (no context: preview URL + 3 task scripts, reports where it
  got stuck in ≤ 15 lines). When Quinn and the Reader run: § Testing.
- **Models:** Opus for rule proposals (rule 8), design and structure; Sonnet for decided rules, splits, labels,
  text, Reader.
- **Agents:** ≤ 3 at once. Code writers: one per area, same branch, sequential when they share files. Read-only
  audits may run in parallel. Subagents for work you need back this turn.
- **Brief** = role + task + exact files + test command + done criteria + report format (§ Git and reports). The
  role's CLAUDE.md does the onboarding: don't repeat it.
- **Review** a diff against the work rules: general rule? net lines? constants once? docs updated in place? sizes?
- **Housekeeping:** branches `main`, `data` and the current work branch only; delete after merging. Avoid
  worktrees; if an agent junctions `.venv`, `site/node_modules` or `pipeline/cache`, `cmd /c rmdir` the junction
  BEFORE removing the worktree.
