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
- Branch `to-check` (pushed, NOT merged): 107/108 pipeline, 109 sale spikes, cleanup, legacy CHK pipeline retired
  (110), shop links on product titles and cards (111), docs split per area (this structure).

## 3. The user
- Programmer, no web dev, Windows, often away. Work autonomously; write briefly and plainly; stop only when blocked
  on something only they can do. They are the human debugger of "to check" products: flag, don't auto-resolve.
- Priorities (2026-12-11): (1) fast, efficient PM and agent sessions: clear structure, start from scratch easily;
  (2) tidy and simple, strict work rules (`CLAUDE.md`) against inflation; data correctness before new features.
- A preview link before building anything structural; a feedback check-in at each round (sketch, build, polish).

## 4. Team and briefs
- **PM:** plan, brief, review diffs, merge, verify live, tag. Small edits (< ~30 min) yourself: faster than an agent.
- **Ada** (data, `pipeline/`), **Builder** (site, `site/`; Opus for structure, Sonnet for small rounds), **Quinn**
  (verifier, `pipeline/verify/`, never reads the engine), **Reader** (Sonnet, no context: preview URL + 3 task
  scripts, reports where it got stuck in ≤ 15 lines; nothing ships without its pass).
- ≤ 3 agents at once. Agents that write code: one per area at a time, same branch, sequential when they share files.
  Read-only agents (audits) can run in parallel. Subagents for work you need back this turn.
- Brief = role + task + exact files + test command + done criteria + report format (`CLAUDE.md` § Git and reports).
  The role's CLAUDE.md does the onboarding: don't repeat it in the brief. Cheap models for checks and mechanical work.
- Review: diff against the work rules (general rule? net lines? constants once? docs updated in place?).

## 5. Plan
1. **Data round (on `to-check`)**, from Quinn's audit of 2026-12-11 (general rules only):
   a. unpriced coverage also by card count (cards with no price anywhere: 40 products, 6 shown at value 0);
   b. one "price disagrees with its own market" rule: old CM spikes, CM trend collapse, TCG Market spikes (~450 prices);
   c. then measure basic-land art cost (57 markets) before any rule;
   d. "to check" flags: foreign-language products at English prices, sealed > 10× value, markets 3–10× apart;
   e. token-only products held back (`nothing_to_value`).
2. **Site round:** site side of 107/108 (To-check box + filter); SLD pagination as a general "large set" rule;
   labels/thresholds for `products.js` generated once; split `ProductPanel.astro`.
3. Full-data run, Reader, merge `to-check`, refresh live, tag v0.9-data. Delete the branch.
4. **Polish round** (Builder, from the Reader test of 2026-12-11): phone rows as two-line cards; "Best deal in <set>"
   line; methodology "Can I trust these numbers?" summary first; grey labelled badge instead of "n/a" for hidden
   markets; re-check partial-word search ("karlov play booster").
5. Later: price checks against identical products (one deck vs display ÷ n; pack vs box ÷ packs); movers (needs 7
   days of history, from ~2026-12-18); trust extras: thin-price indicator, cross-market flag (TCG ≈ 1.5–2× CM);
   exact distribution by convolution (optional). Out of scope: online-only and no-card products.

## 6. Housekeeping
- Branches: `main`, `data`, and the current work branch only; delete after merging.
- Worktrees: avoid. If used and an agent junctions `.venv`, `site/node_modules` or `pipeline/cache`, `cmd /c rmdir`
  the junction BEFORE removing the worktree.
