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
`floor-sales` (15 Dec): DECISIONS 126, the Cardmarket card floor ignores a listing ≥ 10× both avg7 and avg30
(placeholder; `PLACEHOLDER_SALES` in rules.json): 106 of 3,516 lifts dropped, 66 CM / 44 TCG products fall, none rise.

## Done (2026-12-15, `fixes-a` merged into `main`)
Round A of the fixes: search (?q= opens All, no-match line, no flash), set pages per market, one column order
(Sealed · Value · Return), 2-decimal money, top cards Adds/Share per bulk threshold, collector number on repeated
names, Scryfall card links + market ↗ (DECISIONS 111), noreferrer, /status/ names, release date, methodology notes;
CLAUDE.md rule 9. History clean-up on `data` (7,814 stale Cardmarket entries).

## Next (start here): code health, from the antigravity code review (15 Dec), checked against the code
**Approved by the user 15 Dec, in work on branch `code-health`.** One commit per step, in the order H1, H2, H4, H3. No published
number changes. After the merge: test H1 on `main`.
- **H1 Daily run collisions (S).** `daily.yml` checks out the commit it was queued on, so a queued run conflicts on
  `data/out/` at "push to main" (run 49562261093, 15 Dec). Check out the branch's tip instead.
  Done: two runs started back to back both pass.
- **H2 Site size (M, before ~24 Dec).** 411 MB (11 Dec) → 672 MB (15 Dec); `check.mjs` fails at 700 and blocks merges.
  Without any new feature it grows ~3 MB a day (estimate: chart points ~2, history files ~1).
  (a) Stop copying `products/`, `cards/`, `sets/`, `history/` of the data branch into the site: −121 MB, −8,800 of 13,357
  files. Only download links on product and set pages use them: they go to the `data` branch on GitHub, old URLs redirect;
  `docs/methodology.md` § check it yourself follows.
  (b) Value-over-time dots: one path per line, not one element per day (they are ~70 bytes per day, threshold and market).
  User: (a) yes, (b) without any hover value.
  Done: full site < 570 MB, guard lowered to 650; daily growth re-measured (PM, after a few daily runs).
- **H3 One list renderer (M-L).** `public/products.js` repeats by hand the rows, badges, money format and ranking of
  `plist.ts`, `cells.ts`, `badge.ts`, `format.ts`: 12 of the 13 commits to `plist.ts` had to change both. Shared functions in
  `src/lib/` working on a `list.json` row, used by the build and by a script compiled by Astro.
  Done: `products.js` gone, same rows with and without JS on both markets and all four thresholds, script ≤ 16 KB.
- **H4 Small clean-ups (S, with H3).** Delete `fixText` (the pipeline already repairs the text: 0 damaged in 4,112 product
  files and the card table). Site address and repository address in one file (now in 6 site files, plus `robots.txt`).
### Only when its trigger comes
- **Third price source:** first a rule 8 proposal (which source, currency, how a missing price converts, "markets disagree"
  with three). Then a market table in the pipeline and market-keyed site rows. Needs H2 (a market adds a panel × 4
  thresholds to every page) and H3.
- **Next rule comparing products:** apply such rules before files are written (`build_rules.py` rewrites them today, two
  rules). Done: output identical byte for byte.
- **Second official-price store:** source label and market per row in `official_prices.csv`, not "Secret Lair store" in code.
- **First outside contributor:** Linux/macOS paths in the two scripts; data branch and project names as settings.
### Rejected (reason)
- `index.json` so lists skip the product files: reading them all takes ~1 s of a 130 s build.
- Merging `verify/` helpers with the engine's: the duplication is Quinn's independence.
- Rule registry, typed world, packaging: large rewrites of code that makes numbers, no fault found. `test_rules.py` works.
- Loosening `check*.mjs`: those text checks are the trust gate. Merging Upcoming and Product panels: they say different things.
- Valuing "just released" products twice: no product is in that state today.

## Fixes from the antigravity report (14 Dec) and the user's notes (15 Dec)
**Status 15 Dec (evening):** merged and live: `fixes-b` (30-day roof, phone layout, figures per threshold, unusable prices
hidden at first) and `methodology` (page cut to 6 sections, detail in `docs/methodology.md`; testing process, CLAUDE.md § Testing).
The order of struck returns in the list will be solved "in another way" (user).
Sources: `antigravityreport.md`, `humannotes.md` (repo root, untracked; delete both when this plan is done).
### Research results (15 Dec): decisions for the user
- **R1 done:** chart vs page mismatch = history lines from before DECISIONS 120 dated after the market's price date
  (today 1,239 products on Cardmarket differ ≥ 1 cent; TCGplayer fixed itself) + permanent 1-cent rounding (history
  stores 3 dp). Options: (a) one-off clean-up of the data branch, (b) `merge` drops a market's entries dated after its
  price date, (c) site takes the chart's last point from the product file; plus full-precision history. User: (a).
- **R3 done (user note 3):** 52 of 70 `no_card_contents` are 2027 sets (fill in by themselves); 6 Land Stations need
  a basics rule; 35 old decks (Urza Enhanced, Tempest Advanced, Clash Packs) have MTGJSON decklists no product uses (a
  mtg-sealed-content PR could add them); most `too_many_unpriced` are price gaps, not contents. Secret Lair: the engine
  already values the bonus card (485 of 991 drops, community weights, not official); without it 215 / 424 drops (CM / TCG)
  still return > 0, so the fixed cards cause it. User: Secret Lair part dropped. User: skip Land Stations and the 35
  decks (no MTGJSON PR).
- **R5 done (can a holder tell what's inside?):** mostly forum evidence, no Wizards statement. Strongest case: loose
  packs ~1993-95 (Alpha–Fallen Empires, Revised) readable through the wrapper with a light; single packs from the
  box-mapping era (~1995 to early 2010s) may come from mapped boxes; sealed boxes are safe; fixed-content products (decks,
  Secret Lair cards) have nothing hidden; 2027 Booster Packs may become weighable (rumour). Options: (A) methodology
  note only, (B) "to check" flag by type = single pack + release date before a cutoff (cutoff to measure), (C) watch
  2027 packs. User (15 Dec): (A) as a product-page note only, single booster packs by set release date:
  case 1 "readable wrapper" before 1995-04-01 (13 packs), case 2 "mapped boxes" from then to 2013-12-31 (~130 packs).
  Dates and both sentences in rules.json; no flag, no number changes → C3.

- **R6 decided (user, 15 Dec) -> batch 1.** Measured (7- and 30-day roof, with and without 113): a 30-day roof with 113 on
  TCGplayer only lets 3 CM / 2 TCG products rise (max +11% / +0.8%); without 113 on TCGplayer 767 rise (max +133%). Typical CM
  booster -28.9% -> -34.2%; 3,883 CM products change, median -6.5%.

### Batch on `fixes-b` (user OK 15 Dec). Done: 1-3, data of 4, 8 (Quinn: 4,020 of 4,044
products agree, the rest is 113's wording, fixed), 4-7 and the Reader
1. Card price roof: Cardmarket card price = max(min(trend, avg30), cheapest listing) (126 kept); rule 113 only on TCGplayer.
2. Undated prices (old C1): a market whose price file has no date is not used that day, with a reason; no run-date fallback.
3. Collector's note (R5): single booster packs of sets released before 1995-04-01 (readable wrapper) and until 2013-12-31
   (mapped boxes); dates and sentences in rules.json; note only.
4. Every value figure follows the bulk threshold (user: no exceptions): foil value, top-10 chase weight, slots Cards / Avg card.
5. `/products/`: opens on All; first result higher on a phone; the price sort says its direction.
6. Home: never an unusable or struck-through price (user), with a check in `check.mjs`.
7. "bulk threshold 0" gets its currency; set pages: order of "Not shown" rows.
8. Quinn: `verify/sample_check.py` to the market files (120), floors (124-126) and the roof; re-audit.
Dropped (user): odd products leading lists, struck returns ranking (old D8, D10 first part); the user will raise them if seen.

### Watch (each daily run)
- W1 Price floors (124/125/126): after each run, the biggest lifts left for the user; placeholders ≥ 10× sales no
  longer lift (126). No caps or warnings unless the user asks.
- W2 Upcoming: Star Trek drops on 16 Dec turn "Just released"; Assimilation drops move to the regular list. New Secret
  Lair drops need rows in `pipeline/official_prices.csv` (Claude drafts, user checks).

## C. Carried over from the old plan
- "Best deal in <set>" line on set pages.
- Demand test: one post on r/mtgfinance around a set release, before more polish or other games.
- Later: price checks against identical products; movers (from ~2026-12-18); exact distribution (optional).
- After the splits: re-measure file sizes and drop the "known offenders" list in `CLAUDE.md` rule 5.

## D. Later (from the 2026-12-14 review)
- D4 rest. Product page in two levels (summary on top, details folded). Jargon to fix: "sheet with unequal weights",
  "Rare mythic with showcase", "The list".
- D7. Reader test (fresh agent, 3 tasks) on the live site.
- D9. Not checked: a product page with a To check box (needs a full build of this branch), Lighthouse speed.

## Known issues
- `rules.json`: the `price_below_parts` "why" leaves out that the price must also be under the cards' value (pipeline text).
- TCGplayer: the "cards without a price" count and its tip also include cards whose too-high price was replaced (113).
- Simulated chances of large cases (Quinn, `verify/QUESTIONS.md` Q-sim-pool): bro-collector-booster-box-case on TCGplayer says
  1.74% "worth more than the price", Quinn's own runs 2.1-2.3%; the average value agrees. Cause to confirm (pooled draws?).
- Search dropdown does not match set codes ("MKM" finds no products there; /products/?q= does).
- Preview data rebuilds on push need two repo secrets the user adds: `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`
  ("Cloudflare Pages: Edit"). Until then, after `preview-data.yml` finishes, push an empty commit to the branch to rebuild the preview.
- Cloudflare caps the site at 20,000 files (13,357 today). Total size: H2.
