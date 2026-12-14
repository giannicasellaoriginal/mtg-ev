# PLAN: what to do next (PM)

The only planning file. Rulings go to the area `DECISIONS.md` files and history to git, not here. Keep it current
and short: delete an item when it is done.
Effort is for one AI agent: S < 1 h, M = one session, L = several sessions.

## Done (2026-12-14, merged into `main`)
DECISIONS 107-119; docs per area, RESUME folded into CLAUDE.md; accessibility; value-over-time axes; verdict-first
product page; one badge for "no number" with struck unused prices ranked in the list (not on the home page);
finish + frame card tags; quick filters (Main boosters, Secret Lair, To check); per-threshold simulation data;
strict spike support rule (avg7 AND avg within 1.5×) and the €0.25 gap rule; links open new tabs to the market.

## N. Next, approved, in this order
**N0. Product page shows the per-threshold figures** (Builder, S-M). The data has them since DECISIONS 119
(`mc.sellable_by`): chart, typical, range, chances and share worth more must switch with the bulk choice
(`.bk-` classes, no JS). Then Reader pass on the live site.

**N1. Branch previews built with the branch's own pipeline** (Ada + workflows, M). **Approved.** Today a preview shows the branch's site on `main`-built data in sample mode, so data changes
are invisible until merged. A CI job on each branch push runs that branch's pipeline on the sample sets and
publishes the output for the preview (e.g. a `data-<branch>` branch the Cloudflare preview build reads).
Replaces D1. Proposed with it (not yet approved): short branches merged when green; an automatic page smoke check
after each build; a before → after gate in rule 8 for any rule that moves published numbers up.

**N2. Same-date prices, downloaded as soon as they change** (pipeline + workflows). **Approved.**
Decided (user): all European prices come from Cardmarket itself; the headline date is the card prices' date; check
cheaply through the day when each market updates, and build within a couple of hours of it.
- **Facts (checked 2026-12-14):**
  - MTGJSON's Cardmarket card prices ARE Cardmarket's price-guide file: all 92,680 matched the guide's Price Trend
    to the cent (cached files of 10 Dec). MTGJSON copies the file and stamps it with *its own* run date. That stamp,
    plus MTGJSON copying a different version of the file than we download, is where the "different dates" come from.
  - The guide has a Price Trend for 95,080 of our cards: ~2,400 more than MTGJSON gives.
  - Cardmarket updates the guide irregularly. On 14 Dec at 16:47 UTC the file was still from Sat 12 Dec, 01:44 UTC.
    Checking it is free: a header-only request gives its `Last-Modified` and `ETag` without the 27 MB download.
  - tcgcsv (TCGplayer) publishes `last-updated.txt` (25 bytes; on 14 Dec: 13 Dec 20:06 UTC). MTGJSON publishes
    `Meta.json` (200 bytes; 14 Dec's at 06:15 UTC). tcgcsv's group files, which we already download for sealed
    prices, also list every TCGplayer card.
- **Steps (each a separate commit; rule 8 for step 3):**
  1. *Record source times* (Ada, S). Every build writes each source's own time to `status.json` (guide
     `Last-Modified` and `createdAt`, tcgcsv `last-updated`, MTGJSON version) and appends one line to a small
     `sources_log.jsonl` on the data branch (kept across force-pushes like `history/`). After a week this shows when
     each market really updates.
  2. *Hourly probe* (Ada or PM, S). A new workflow `probe.yml` runs every hour (GitHub may start it up to ~1 h
     late). It makes 1 header-only request to the guide plus the two tiny files, and compares them with the times in
     `status.json`. If Cardmarket's or TCGplayer's time is newer, it starts `daily.yml`. Both workflows share one
     `concurrency` group, so builds never overlap. `daily.yml` keeps one fixed daily run as a fallback. Cost: ~10 s
     of runner time an hour, no big downloads unless something changed. About 24 tiny requests a day per source:
     no ban risk. Possibly 2 builds a day (one per market), ~30 min each, free on a public repo.
  3. *Cardmarket card prices from the guide* (Ada, M). Measure first, then the user decides. The Cardmarket card
     price = guide `trend` (foil: `trend-foil`) by the card's `mcmId`. MTGJSON stays the source of contents, booster
     odds and the 90-day backfill (same figures, since it copies the guide). Measure: cards gaining or losing a
     price, value changes (expected ~0 on the same file), etched cards (does the guide give them?). Spike checks
     (DECISIONS 113) then read the same file, so their "same price" matching goes away.
  4. *Dates per market* (Ada + Builder, S-M). The history line and the page stamp carry each market's own date:
     Cardmarket = the guide's date (cards and sealed now agree); TCGplayer = tcgcsv's. One headline date per market.
- **Decided (user, 2026-12-14):** MTGJSON is no longer a price source, for either market, from now on: Cardmarket
  card + sealed prices from the guide, TCGplayer card + sealed prices from tcgcsv. A card missing from its market's
  file is unpriced (no fallback). Do all 4 steps now. MTGJSON stays the source of contents and booster odds, and
  only maybe of backfill. Prices already in the history are kept; only how new days are added changes.

## U. Upcoming products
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
- D9. Not checked: a product page with a To check box (needs a full build of this branch), Lighthouse speed.

## Known issues
- Sample (preview) builds fail `npm run check` on 3 status-page links to products the sample leaves out. Full
  builds pass. Fix with N1 (preview data).
- Full build is 452 MB against the 450 MB check limit (warning only).
