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

## Next (start here): fixes from the antigravity report (14 Dec) and the user's notes (15 Dec)
Sources: `antigravityreport.md`, `humannotes.md` (repo root, untracked; delete both when this plan is done).
**Every fix updates `/methodology/`** (CLAUDE.md work rule 9); the PM checks it on every diff.
### Round A: branch `fixes-a`, site only, decided fixes. Builder (Sonnet), one writer
| # | fix | file(s) | size |
|---|---|---|---|
| A1 | Header search Enter / `?q=` without `type` opens the All tab, not Packs | `public/products.js` | S |
| A2 | Search dropdown says "No matching sets or products" on 0 matches | `lib/pagejs.ts` | S |
| A3 | No flash of the Packs first view when the URL holds a view: hide the list until products.js applies it | `products/index.astro`, `products.js`, `site.css` | S |
| A4 | Set page sorts and says "by <market> sealed price" for the chosen market (`.mk-<k>` variants, no JS) (= old D3) | `SetPage.astro`, `lib/sets.ts` | M |
| A5 | One column order everywhere: Product · (Set) · Sealed · Value · Return (set pages, "Also in") | `SetPage.astro`, `p/[id].astro`, `ProductRow.astro` | S |
| A6 | Money in tables always 2 decimals (top cards Adds "$9.212", "€9.970") (part of old D4) | `ProductPanel.astro` | S |
| A7 | Top cards Adds and Share follow the bulk threshold: Adds 0 under it, Share = Adds ÷ value at the threshold, `.bk-<t>` variants (user note 1; data is enough) | `ProductPanel.astro`, `lib/panel.ts` | S |
| A8 | Card names that repeat in a table show "#number"; a rarity the letter map lacks (token) shows "T"/"–", not blank | `ProductPanel.astro`, `lib/format.ts` | S |
| A9 | Card names link to the exact Scryfall printing (`/card/<set>/<number>`), the chosen market as a small ↗ icon after it; sealed "See on <market>" button unchanged (user: yes; edit site DECISIONS 111 in place) | `ProductPanel.astro`, `UpcomingPanel.astro`, `lib/panel.ts` | S-M |
| A10 | External links `rel="noopener noreferrer"` | every `target="_blank"` | S |
| A11 | `/status/` "Sealed prices not used" shows product names, not ids | `status.astro` | S |
| A12 | Product page: release date under the name (set's date; user: fine for now) | `p/[id].astro` | S |
| A13 | `/methodology/`: a line by the worked example saying it is fixed and ignores the Market/Bulk settings | `methodology.astro` | S |
| A14 | Home ⓘ after "… are worth more." never wraps alone; check live first: "valued ." space and the "Collections 1,544" heading name (source looks right) | `index.astro`, `ProductList.astro` | S |
Then: `check_all.sh` (+ `MTGEV_SAMPLE=0` once) → push → preview → Reader (3 tasks: search a set, compare a set on
TCGplayer, read a product's top cards at bulk €1) → PM review → merge → `refresh_live.sh`. ~1 Builder session.

### Read-only, Opus, started 15 Dec (no builds, no branch switch)
- **R1 done:** chart vs page mismatch = history lines from before DECISIONS 120 dated after the market's price date
  (today 1,239 products on Cardmarket differ ≥ 1 cent; TCGplayer fixed itself) + permanent 1-cent rounding (history
  stores 3 dp). Options: (a) one-off clean-up of the data branch, (b) `merge` drops a market's entries dated after its
  price date, (c) site takes the chart's last point from the product file; plus full-precision history. User: (a).
- **R3 done (user note 3):** 52 of 70 `no_card_contents` are 2027 sets (fill in by themselves); 6 Land Stations need
  a basics rule; 35 old decks (Urza Enhanced, Tempest Advanced, Clash Packs) have MTGJSON decklists no product uses (a
  mtg-sealed-content PR could add them); most `too_many_unpriced` are price gaps, not contents. Secret Lair: the engine
  already values the bonus card (485 of 991 drops, community weights, not official); without it 215 / 424 drops (CM / TCG)
  still return > 0, so the fixed cards cause it. User: Secret Lair part dropped. Open: MTGJSON PRs + Land Station
  rule (user decides → C3).
- **R5 done (can a holder tell what's inside?):** mostly forum evidence, no Wizards statement. Strongest case: loose
  packs ~1993-95 (Alpha–Fallen Empires, Revised) readable through the wrapper with a light; single packs from the
  box-mapping era (~1995 to early 2010s) may come from mapped boxes; sealed boxes are safe; fixed-content products (decks,
  Secret Lair cards) have nothing hidden; 2027 Booster Packs may become weighable (rumour). Options: (A) methodology
  note only, (B) "to check" flag by type = single pack + release date before a cutoff (cutoff to measure), (C) watch
  2027 packs. User decides → C3.

### Round B: branch `fixes-b`, layout (after A merges). Builder (Opus for design)
- B1 Phone: compact header (today 5 rows, ~256 px) and lists without horizontal scroll: rows as two-line cards with
  Return visible (= old D2). M-L.
- B2 `/products/` tidy: one search box (header search drives the list filter), product types apart from quick filters
  (Main boosters, Secret Lair, To check) with an ⓘ for "To check", shorter status line, sort options that look like
  controls (= old D6); the header dropdown shows each result's type and set (Reader: "Booster Box" vs "Booster Box
  Case" look alike). M.
Sketch on the preview → user feedback → build → Reader at phone size → merge.

### Round C: branch `fixes-c`, data (after A). Ada, then Builder, one after the other
- C1 Price dates (user, 15 Dec): a price is used only when its source states its date; a value is dated by that date,
  never the run date. (1) Done 15 Dec: one-off clean-up of `data` history (7,814 stale Cardmarket entries dropped,
  `data` bd93d80; live with the next main build). (2) Pipeline: a market whose price file has no date (Cardmarket
  guide without `createdAt`, tcgcsv `last-updated.txt` failing) is not used that day (market not shown, with a reason),
  and the run-date fallback in `history_line` goes. Edit DECISIONS 120 in place; methodology (rule 9). S-M.
- C2 Per-threshold data for figures still at bulk 0: foil value and share, top-10 chase weight, slots Cards / Avg card;
  then Builder shows them (old Next 2 minus the top-cards part done in A7). Measure → decide → build. M.
- C3 Follow-ups the user picks from R3 (each a rule-8 proposal). M-L.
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
