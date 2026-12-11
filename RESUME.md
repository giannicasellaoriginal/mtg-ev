# RESUME: the mtg-ev project manager's state and plan

New session line (paste into Claude Code opened in `D:\3_CLAUDE\mtgev-website`):

> You are the project manager of mtg-ev. Read `RESUME.md` in the project folder and follow it.

Keep this file short and current (≤ ~80 lines), never a log: rulings go to `DECISIONS.md` (current only; full record in `docs/decisions-history.md`), history to git. Update it when a
version ships or the plan changes. Before your chat gets long, update it and tell the user to open a new session.
Also read `CLAUDE.md`, `ROADMAP.md` and the memory notes (`C:\Users\Lorenzo\.claude\projects\D--3-CLAUDE-mtgev-website\memory\`).

## 1. Project
mtg-ev (https://mtg-ev.pages.dev, GitHub `giannicasellaoriginal/mtg-ev`) shows what Magic sealed products are worth:
expected value of the cards inside, value distribution, and the comparison with the sealed price, on Cardmarket (EUR)
and TCGplayer (USD). Python pipeline `pipeline/` → `data/out/` + orphan branch `data` (full output, force-pushed
daily) → Astro site `site/` (fetches `data` at build). `daily.yml` at 12:30 UTC (can be run by hand:
`gh workflow run daily.yml --ref main`). Cloudflare Pages deploys `main`; branch previews at `https://<branch>.mtg-ev.pages.dev`.
Values, in order: **trust** (every number explained, never a guessed number), speed, looks.

## 2. State (2026-12-11)
- Engine values 4,112 of 4,380 MTGJSON sealed products daily (rest out of scope: online/no cards); 16 held back with
  reasons; independent reference check 33/33; implausible sealed prices not used, with the reason shown.
- Site v0.7: product pages `/p/<id>/` (value, distribution, composition, price reason), set pages `/s/<set>/`,
  `/sets/` with 10 orders, `/rank/`, search, `/methodology/`, `/status/`. Live shows all products once the daily
  run's data is built (first full-data deploy: run of 2026-12-11).
- User verdict on v0.7: good pages, bad navigation (no landing page; Sets vs Rankings duplicate; too many lists).
  → v0.8 restructure (DECISIONS 92–94).

## 3. The user and the rules
- Programmer, doesn't want to learn web dev, on Windows, often away. Work autonomously; write briefly and plainly;
  stop and leave a note only when blocked on something only they can do.
- Show the user a **preview link before building** anything structural; ask for feedback once per version.
- Their standing decisions: memory notes + DECISIONS (no fees; bulk threshold 0 default; Cardmarket guide used
  without written permission; currency conversion only for a card missing in one market, at ECB rate).
- Speed: DECISIONS 92 (Lighthouse mobile ≥ 90, 95 preferred; CLS ≤ 0.02; no third-party requests; JS allowed
  when it helps the reader, deferred).
- Review before anything reaches `main`; after a deploy, check the live site as a reader would; then tag.

## 4. Team (DECISIONS 94)
- **PM (you):** plan, brief, review, merge, verify live, tag. Small edits and doc work you do yourself.
- **Builder** (site: design + speed, `site/`): Opus for structural work, Sonnet for small rounds. Clean-data style
  (quiet, flat, one accent, numbers as heroes, light/dark); never removes numbers or explanations for looks.
- **Reader** (Sonnet, no project context): gets only a preview URL and task scripts ("is a Bloomburrow box worth
  it?", "find the best deck under €50", "what is in a collector booster?"); reports where it got stuck, ≤ 15 lines.
  Runs after every site round; nothing ships without its pass.
- **Ada** (data/modelling, `pipeline/`) and **Quinn** (independent verifier, `pipeline/verify/`, never reads Ada's
  code first): on call for data bugs and spot checks.
- One agent at a time, on a branch in the main folder (no worktrees unless two must really run at once; DECISIONS 98).
  Agents push their branch, never `main`; the PM deletes the branch after merging. Refresh live: `bash scripts/refresh_live.sh`.
- Briefs: role, task, files, done criteria, "stop every background process you started and say so", report
  ≤ 25 lines of finished, tested work. Cheap models for checks and mechanical work.

## 5. Next steps
1. Done 2026-12-11: v0.7 tagged; v0.8 sketch approved; sample previews (96); site-wide market + bulk setting (99);
   price rules `price_below_parts` (97) and `illiquid` (104: cheapest offer > 3x the price, or none; constant
   `MAX_LOW_PER_PRICE`, to be tuned with the user). v0.8 round 1 on branch `v08-build` (DECISIONS 95, 100-103),
   preview https://v08-build.mtg-ev.pages.dev.
2. **v0.8 round 2** (Builder, on `v08-build` after merging main), user requests 2026-12-11:
   - amber warning, very visible before opening a product, for every price not used (illiquid, no offers, below
     contents): badge "⚠ No liquid market" (label per reason) in list rows, landing tiles and set pages; amber box at
     the top of the product page; icon + text, never colour alone; one warning colour; returns keep the accent.
   - `/products/` filter "Hide products without a usable price" (off by default, kept in the URL).
   - polish from user feedback on round 1; Reader pass; one full-data build; Lighthouse once; merge; tag v0.8.
3. **v0.8b:** warning when a product is priced far below its share of a bundle of identical products (ROADMAP).
4. Later: ROADMAP (movers once 7 days of history exist ~2026-12-18; trust extras).

## 6. Housekeeping
- Cleaned 2026-12-11: no agent worktrees, branches only `main`, `data` and the open round's branch; scratch folders removed.
- Agent worktrees: if an agent links `.venv`, `site/node_modules` or `pipeline/cache` with a junction, `cmd /c rmdir`
  the junction BEFORE removing the worktree, or the real folders get wiped. Delete merged branches after each merge.
- Local `--all` runs: ≤ 3 workers on this 7.9 GB PC. Test builds use the sample (`MTGEV_SAMPLE=1`, default in
  `scripts/check_all.sh`); `MTGEV_SAMPLE=0` for the one full-data build before a merge.
