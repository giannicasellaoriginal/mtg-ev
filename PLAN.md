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

## U. Next: upcoming products (top priority)
Planned in `docs/upcoming-products-plan.md` (decisions, facts check, manual products, look and feel). Nothing built.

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
- D10. Chart label "Average €4.14" is the sellable value, while the "Average value" box says €5.92 (CHK): one name per
  number.
- D9. Not checked: a product page with a To check box (needs a full build of this branch), Lighthouse speed.

## Known issues
- Search dropdown does not match set codes ("MKM" finds no products there; /products/?q= does).
- Preview data rebuilds on push need two repo secrets the user adds: `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`
  ("Cloudflare Pages: Edit"). Until then, rebuild a preview by hand (Cloudflare dashboard, retry deployment).
- Quinn's `verify/sample_check.py` still reads MTGJSON prices, so it disagrees with the engine since DECISIONS 120.
- Full site is 571 MB; own guard raised to 700 MB (warn 600) in `check.mjs`; Cloudflare caps 20,000 files (13,303).
