# PLAN: what to do next (PM)

The only planning file. Rulings go to the area `DECISIONS.md` files and history to git, not here. Keep it current
and short: delete an item when it is done.
Effort is for one AI agent: S < 1 h, M = one session, L = several sessions.

## Done (2026-12-14, merged into `main`)
DECISIONS 107-119; docs per area, RESUME folded into CLAUDE.md; accessibility; value-over-time axes; verdict-first
product page; one badge for "no number" with struck unused prices ranked in the list (not on the home page);
finish + frame card tags; quick filters (Main boosters, Secret Lair, To check); per-threshold simulation data;
strict spike support rule (avg7 AND avg within 1.5×) and the €0.25 gap rule; links open new tabs to the market;
DECISIONS 119 on the product page; branch previews on their own pipeline (`preview-data.yml`, `data-<branch>`);
DECISIONS 120: prices only from each market's own file, dates per market, hourly `probe.yml` (merged + live 14 Dec).
Section B (`site-b`, 14 Dec): bulk reminder line, home Main boosters tile, quick tabs (Main boosters, Secret Lair,
To check) on /products/, sort and filter always visible, per-market price dates, search Enter, value-over-time dots,
chart labels on separate rows, `status_all.json` from the data dir.

## Done (2026-12-15, `upcoming` merged into `main`)
Upcoming products (pipeline DECISIONS 121-122, site DECISIONS): own page `/upcoming/` (Upcoming / Just released
tags, official Secret Lair price as Sealed, "≥" values and returns, store links, home "Coming soon", set-page line),
methodology section. Price rules: no current offer → sealed price not used (123); sealed and card prices never below
the market's cheapest listing, no exceptions (124, 125; `illiquid` warning removed). Product page: average value and
slot Adds follow the bulk threshold, one "Average value" (no separate sellable value), 10%/90% lines on the chart.
`check.mjs` split by job. Hotfix on main: the usable-price checkbox.

## Next (start here)
1. **Watch the price floors (DECISIONS 124/125), user = debugger.** Live since 15 Dec. Cardmarket sellers list cards
   at €1,000+ as placeholders; the floor lifts those cards (e.g. Exocomp €0.40 → €1,000, TRK Welcome Deck Blue
   €21 → €2,021; 20 card prices lifted > 100×). The user accepted this; report the biggest jumps after each daily run
   and let the user decide. No caps or warnings unless the user asks.
2. **Figures still at bulk 0 only** (product page; data has no per-threshold value): foil value and its share,
   top-10 chase weight, top-cards Adds and Share, slots table Cards and Avg card (shown next to a per-threshold Adds).
   Ada adds per-threshold data, then Builder. Measure → decide → build.
3. **Quinn:** `verify/sample_check.py` predates DECISIONS 120 and the floors; update it to the market files and
   floors, then re-audit.
4. **Upcoming:** watch the Star Trek drops on release (16 Dec): 10 should turn "Just released"; both Assimilation
   drops move to the regular list on day one (TCGplayer listings $149.99 / $199.99). New Secret Lair drops need
   rows in `pipeline/official_prices.csv` (Claude drafts, user checks).

## C. Carried over from the old plan
- "Best deal in <set>" line on set pages.
- Demand test: one post on r/mtgfinance around a set release, before more polish or other games.
- Later: price checks against identical products; movers (from ~2026-12-18); exact distribution (optional).
- After the splits: re-measure file sizes and drop the "known offenders" list in `CLAUDE.md` rule 5.

## D. Later (from the 2026-12-14 review)
- D2. Phone product list: Value and Return are off the right edge; rows as two-line cards.
- D3. Text that ignores the chosen market: set page "by Cardmarket sealed price" with TCGplayer picked; the product
  intro names both markets.
- D4. Product page in two levels (summary on top, details folded). Jargon to fix: "sheet with unequal weights",
  "Rare mythic with showcase", "The list". "€9.970" has 3 decimals.
- D5. Methodology: 5,761 words, 26 sections, ~34 phone screens. Put a "Can I trust these numbers?" summary and a
  glossary first; developer material (repo file names) last.
- D6. Product list tidy: two search boxes on one page, wordy status line, sort options look like links, column
  order differs from the set page.
- D7. Reader test (fresh agent, 3 tasks) on the live site.
- D8. Data rule: the home "Best returns" boxes open with unusual products (Nightmare Bundle Booster, Collector
  Booster Sample Pack, Starter Collection +178%). B5's field rule may help. Measure → decide → build.
- D9. Not checked: a product page with a To check box (needs a full build of this branch), Lighthouse speed.

## Known issues
- Search dropdown does not match set codes ("MKM" finds no products there; /products/?q= does).
- Preview data rebuilds on push need two repo secrets the user adds: `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`
  ("Cloudflare Pages: Edit"). Until then, after `preview-data.yml` finishes, push an empty commit to the branch to rebuild the preview.
- Full site is 571 MB; own guard raised to 700 MB (warn 600) in `check.mjs`; Cloudflare caps 20,000 files (13,303).
