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

## Next (start here): fixes from the antigravity report (14 Dec) and the user's notes (15 Dec)
**Status 15 Dec:** round B built on `fixes-b` (4232b8c12), reviewed, Reader passed; not merged, waiting for the user's
layout feedback. R6 measured (below), waiting for the user. Round C not started.
Sources: `antigravityreport.md`, `humannotes.md` (repo root, untracked; delete both when this plan is done).
**Every fix updates `/methodology/`** (CLAUDE.md work rule 9); the PM checks it on every diff.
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

- **R6 measured (15 Dec), user decides → C5.** Rule: CM card price = max(min(trend, avg7), cheapest listing) (126 kept;
  113 runs after). Cards: 74,030 of 156,037 CM card prices capped (47%); median drop €0.05 / 10.9%, max €7,763 / 97.6%;
  4,555 drop ≥ €1. Examples: Rot Hulk SLD 851 foil €121.44 → €85.71; Sauron LTR 744z foil €15,512.75 → €7,749.79; Mox
  Sapphire LEA €20,089.89 → €12,378.57. Products: 3,882 of 3,917 CM values change, median −4.5%, max −36.4%, max +5.2%.
  Home best returns: boxes and bundles each swap one product. Typical booster median −28.9% → −32.9%. Risks: no sale
  counts in the guide (avg7 = avg1 on 2,764 capped cards, maybe one sale); 61 prices rise via rule 113 interplay
  (breaks "never raise on a guess"). Options: (1) cap by avg7, (2) by min(avg7, avg30), (3) only when avg7 and avg30
  are both under trend, (4) any cap + take the lower of the cap and 113's price (no rises), (5) no change.

- **R6 + removing rule 113 measured (15 Dec, user's idea), user decides.** Products rising vs today (CM / TCG): 7-day roof
  without 113: 26 (max +50%) / 775 (max +133%); 30-day roof without 113: 3 (max +11%) / 767 (max +133%); 30-day roof, 113
  kept on TCG only: 3 / 2 (max +0.8%); 7-day roof + 113, no rises (option 4): 0 / 0. Typical CM booster -28.9% -> -32.9% (7-day),
  -34.2% (30-day). TCG has no sale averages, so no roof can replace 113 there. PM recommends: 30-day roof, 113 on TCG only.

### Round B: branch `fixes-b`, layout: built, waiting for the user's feedback, then merge
Preview https://fixes-b.mtg-ev.pages.dev. Open points for the user: on a phone the first result of `/products/` is ~700 px
down, below tabs and sort; `/products/` opens on Packs, so the filter searches only that tab (Reader had to tap All);
Price sorts cheapest first and only Reverse tells.

### Round C: branch `fixes-c`, data (after A). Ada, then Builder, one after the other
- C1 Price dates (user, 15 Dec): a price is used only when its source states its date; a value is dated by that date,
  never the run date. (1) Done 15 Dec: one-off clean-up of `data` history (7,814 stale Cardmarket entries dropped,
  `data` bd93d80; live with the next main build). (2) Pipeline: a market whose price file has no date (Cardmarket
  guide without `createdAt`, tcgcsv `last-updated.txt` failing) is not used that day (market not shown, with a reason),
  and the run-date fallback in `history_line` goes. Edit DECISIONS 120 in place; methodology (rule 9). S-M.
- C2 Per-threshold data for figures still at bulk 0: foil value and share, top-10 chase weight, slots Cards / Avg card;
  then Builder shows them (old Next 2 minus the top-cards part done in A7). Measure → decide → build. M.
- C3 R5 collector's note (decided above): Ada adds the eras and texts to rules.json, Builder shows the note on
  matching product pages only, methodology one line. S.
- C4 Quinn: update `verify/sample_check.py` to the market files (120) and the floors (124/125/126), re-audit. M.

### Watch (each daily run)
- W1 Price floors (124/125/126): after each run, the biggest lifts left for the user; placeholders ≥ 10× sales no
  longer lift (126). No caps or warnings unless the user asks.
- W2 Upcoming: Star Trek drops on 16 Dec turn "Just released"; Assimilation drops move to the regular list. New Secret
  Lair drops need rows in `pipeline/official_prices.csv` (Claude drafts, user checks).

### Agents and branches
≤ 3 agents at once; one code writer per area; same folder, no worktrees; a writer commits only its own files. Order:
A (Builder) with R1, R3 alongside → merge A → B (Builder) and C (Ada) in sequence on their own
branches (B and C touch different areas, but one checkout: one at a time) → C's site part after B. Delete each branch
after its merge.

## C. Carried over from the old plan
- "Best deal in <set>" line on set pages.
- Demand test: one post on r/mtgfinance around a set release, before more polish or other games.
- Later: price checks against identical products; movers (from ~2026-12-18); exact distribution (optional).
- After the splits: re-measure file sizes and drop the "known offenders" list in `CLAUDE.md` rule 5.

## D. Later (from the 2026-12-14 review)
- D4 rest. Product page in two levels (summary on top, details folded). Jargon to fix: "sheet with unequal weights",
  "Rare mythic with showcase", "The list".
- D5. Methodology: 5,761 words, 26 sections, ~34 phone screens. Put a "Can I trust these numbers?" summary and a
  glossary first; developer material (repo file names) last.
- D7. Reader test (fresh agent, 3 tasks) on the live site.
- D8. Data rule: the home "Best returns" boxes open with unusual products (Nightmare Bundle Booster, Collector
  Booster Sample Pack, Starter Collection +178%). B5's field rule may help. Measure → decide → build.
- D10. Reader 15 Dec: struck "not used" returns lead lists (Alpha Booster Box +12,897%, DECISIONS 117 ranks them);
  set page puts "Not shown" rows between priced and no-price rows; "bulk threshold 0" has no currency; methodology
  example uses 1-decimal percents. Small; the first is a ranking rule (measure → decide).
- D9. Not checked: a product page with a To check box (needs a full build of this branch), Lighthouse speed.

## Known issues
- Search dropdown does not match set codes ("MKM" finds no products there; /products/?q= does).
- Preview data rebuilds on push need two repo secrets the user adds: `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`
  ("Cloudflare Pages: Edit"). Until then, after `preview-data.yml` finishes, push an empty commit to the branch to rebuild the preview.
- Full site is 571 MB; own guard raised to 700 MB (warn 600) in `check.mjs`; Cloudflare caps 20,000 files (13,303).
