# RESUME: the PM's state and plan (PM only)

New session line (Claude Code opened in `D:\3_CLAUDE\mtgev-website`):
> You are the project manager of mtg-ev. Read `RESUME.md` in the project folder and follow it.

This file is the PM's only required reading besides `CLAUDE.md` (auto-loaded) and the memory notes. Keep it ≤ 70
lines, current, never a log: rulings go to the area `DECISIONS.md` files, history to git. Update it when the plan
changes; before a chat gets long, update it and tell the user to open a new session.

## 1. Project
GitHub `giannicasellaoriginal/mtg-ev`. `daily.yml` at 12:30 UTC (by hand: `gh workflow run daily.yml --ref main`)
values every product and force-pushes branch `data`; Cloudflare Pages deploys `main` (previews:
`https://<branch>.mtg-ev.pages.dev`). Refresh live after a merge: `bash scripts/refresh_live.sh`.

## 2. State (2026-12-11)
- Live: v0.8 (tag on fcbb8e00): landing page, `/products/`, product, set, methodology and status pages; site-wide
  market + bulk setting; price warnings. Engine values 4,112 of 4,380 sealed products daily (rest out of scope).
- Branch `to-check` (pushed, NOT merged): 107-111, docs split per area, data round 112-115 (unpriced cards hide a
  market; one card-price rule for both markets; to-check flags; tokens priced like cards).

## 3. The user
- Programmer, no web dev, Windows, often away. Work autonomously; write briefly and plainly; stop only when blocked
  on something only they can do. They are the human debugger of "to check" products: flag, don't auto-resolve.
- Priorities (2026-12-11): (1) fast, efficient PM and agent sessions: clear structure, start from scratch easily;
  (2) tidy and simple, strict work rules (`CLAUDE.md`) against inflation; data correctness before new features.
- A preview link before building anything structural; a feedback check-in at each round (sketch, build, polish).

## 4. Team and briefs
- **PM:** plan, brief, review diffs, merge, verify live, tag. Small edits (< ~30 min) yourself: faster than an agent.
- **Ada** (data, `pipeline/`), **Builder** (site, `site/`), **Quinn** (verifier, `pipeline/verify/`, never reads
  the engine), **Reader** (no context: preview URL + 3 task scripts, reports where it got stuck in ≤ 15 lines;
  nothing ships without its pass).
- **Rule changes: measure → decide → build** (`CLAUDE.md` rule 8). Brief 1 (Opus): proposals with counts, no code.
  Put the options to the user in chat, applying their standing preferences (`CLAUDE.md`: conservative, flag, no
  special cases). Brief 2 (Sonnet unless the design is open): implement the decided numbers.
- Models: Opus for proposals, design and structure; Sonnet for decided rules, splits, labels, text, Reader.
- ≤ 3 agents at once. Agents that write code: one per area at a time, same branch, sequential when they share files.
  Read-only agents (audits) can run in parallel. Subagents for work you need back this turn.
- Brief = role + task + exact files + test command + done criteria + report format (`CLAUDE.md` § Git and reports).
  The role's CLAUDE.md does the onboarding: don't repeat it in the brief. Audit findings live in
  `pipeline/verify/QUESTIONS.md` (Open entries): cite them, don't summarize them here.
- Review: diff against the work rules (general rule? net lines? constants once? docs updated in place? sizes?).

## 5. Plan
1. **Data round (on `to-check`)**: 112-115 done with the user's corrections (no `foreign_language`; 5× price/value
   113 flags; markets 2× apart 137; tokens priced, 252 products changed, golden pilots unaffected). **Left (Ada):**
   a. 113 still RAISES collapsed prices: stop raising; note naming the card when worth ≥ 1% at the lowest of its
      other signals; to-check `card_price_low` (`price_sanity.ENGINE_CODES`) when that would add ≥ 10% to the value;
      tests, docs; HOB Collector Booster back to €40.46, M3C Eldrazi Incursion €313.67. Blocks the merge.
   b. `test_no_published_return_from_a_failing_price` fails: rebuild the `data/out` pilots with fresh inputs.
   c. Quinn's spot check of 113 done (17/20 right; `verify/QUESTIONS.md` Q-spike, Q-basics). Quinn's proposals
      (not approved, later): CM price not a spike if ≥ 2 of trend/avg7/avg agree within 1.5×; ignore gaps < €0.25;
      basic-lands note > 20% of value. If the user wants them: measure with `measure.py`, then ask.
2. **Tooling + structure round:** done: saved world, `measure.py`, `rules.json` (116), site + composition splits.
   In flight at session end (check `git log` for their commits; redo what is missing): pipeline splits
   (dbb27888) and 1a collapse fix (91a64373: never raised, 4 `card_price_low`) DONE; Builder: site reads `rules.json`, methodology 112-116, To-check box DONE (d9630c9f).
   Then: rebuild pilots (1b), `check_all.sh`, review diffs, drop "known offenders". User saw illiquid boosters
   with no price on the preview: check the preview reads data built with 107 (illiquid used + warning), not old main data.
3. **Site round:** To-check box + filter (108, 114); SLD pagination as a general "large set" rule.
4. Full-data run, Reader, merge `to-check`, refresh live, tag v0.9-data. Delete the branch.
5. **Polish round** (Builder, from the Reader test of 2026-12-11): phone rows as two-line cards; "Best deal in <set>"
   line; methodology "Can I trust these numbers?" summary first; grey labelled badge instead of "n/a" for hidden
   markets; re-check partial-word search ("karlov play booster").
6. Then: a demand test (one post on r/mtgfinance around a set release) before more polish or other games. Later:
   price checks against identical products; movers (from ~2026-12-18); exact distribution (optional).

## 6. Housekeeping
- Branches: `main`, `data`, and the current work branch only; delete after merging.
- Worktrees: avoid. If used and an agent junctions `.venv`, `site/node_modules` or `pipeline/cache`, `cmd /c rmdir`
  the junction BEFORE removing the worktree.
