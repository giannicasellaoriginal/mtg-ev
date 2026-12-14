# PLAN: what to do next (PM)

The only planning file. Rulings go to the area `DECISIONS.md` files and history to git, not here. Keep it current
and short: delete an item when it is done.
Effort is for one AI agent: S < 1 h, M = one session, L = several sessions.
**2026-12-14: the user approved § 0 (steps 1-2), A and B except B3 (on hold); C only where noted.** In progress.

## 0. Branch `to-check` (pushed, not merged)
Holds DECISIONS 107-116, the docs split per area, the pipeline and site splits, `rules.json`, the To check box.
Left before the merge, in order:
1. Rebuild the `data/out` pilots with fresh inputs: `test_no_published_return_from_a_failing_price` fails (Ada, S).
2. `bash scripts/check_all.sh`, then one full-data run (`MTGEV_SAMPLE=0`) built with this branch's pipeline (M).
3. Reader pass, merge, `bash scripts/refresh_live.sh`, tag `v0.9-data`, delete the branch.
- **Preview caveat (checked 2026-12-14):** the branch preview shows this branch's *site* on the *data* branch,
  which `main`'s daily pipeline builds with `main`'s rules, in sample mode (371 products). So the preview cannot
  show 107-115 or any To check box. Example: Alpha Booster Pack shows "No liquid market" and no price because
  `main` does not use illiquid prices. On this branch DECISIONS 107 uses them, with a warning. Judge data rules on a
  local full build, not on the preview.

## A. Approved, ready to build
**A1. Accessibility** (S, site). Take the ⓘ explanation out of the heading's accessible name (screen readers read
it all). Add a "Skip to content" link. Make the product title plain text, with a separate "See on Cardmarket ↗"
button. Put the Market and Bulk radios in labelled groups (fieldset + legend). Then run Lighthouse accessibility on
home, list, product, set and methodology.

**A2. Value-over-time chart axes** (S, site; bug). The x axis is labelled only on the 1st of a month
(`Sparkline.astro`): every history started 10 Dec, so there are no date labels at all. The y axis has no title.
Fix: always label the first and last date, plus month starts where they fit; add a y axis title.

## B. Proposals: the user approves before building
**B1. Answer first on the product page** (site). On a phone the headline return is ~1,060 px down; the settings
bar takes ~230 px on every page; 4 tables are wider than the screen. Proposal: a verdict box under the title
(return, sealed vs value, share of products beating the price, warnings). Then the market panel; "What's inside"
and "Caveats" below. **Waiting for the user:** (a) reorder only (S), or (b) also a compact settings row on phones
(M)? Fix the overflowing tables here or with D2? --> human: (a)

**B2. One way to show "no number"** (pipeline + site, M). Today there are 5 states: `–`, `⚠ No liquid market`,
`⚠ Not a real price`, `n/a`, `held back`.
- Decided (user): when a price exists but is not used, show it struck through, and its return struck through too.
  Products with a struck return are **ranked** with the others: the user decides whether to trust it.
- Proposal: one badge component, wording from `rules.json`, the same on every page: grey "No price", amber
  "⚠ Price not used: <reason>" + ~~€x~~ ~~+y%~~, grey "Not shown: <reason>" (hidden market, held back).
- Needs pipeline work: the list file has `pack_price` and `return` null when the price is not used. It must also
  publish the unused price and its return.
- **Waiting for the user:** do struck products also appear in the home page's "Best returns" boxes? --> human: no

**B3. Same-date prices, downloaded as soon as they change** (pipeline + workflows). **Approved, next for Ada.**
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

**B4. Foil and frame tags** (pipeline + schema + site, M). Decided (user): both foil types and frame treatments.
- Counts in MTGJSON (all cards): foil types in `promoTypes`: surge 2,940, galaxy 377, silver 369, ripple 360,
  double rainbow 295, rainbow 198, halo 165, first place 137, textured 104, embossed 99, and rarer ones.
  Frames: borderless (`borderColor`) 12,704, extended art 4,607, showcase 3,507, full art 148. `promoTypes` also
  holds non-finish words (prerelease, stamped, universesbeyond…), so the pipeline needs one named table of which
  values are finishes. It is a constant, not a set code.
- Visual risk: one card can be foil type + 2 frames (e.g. surge foil, borderless, showcase). Three pills next to a
  name break the table rows on a phone.
- Proposal: at most two pills: the finish (FOIL / ETCHED / SURGE FOIL…) and one frame, picked by priority
  borderless > showcase > extended art > full art. The full description goes in the pill's title. On phones the
  pills wrap under the name.
- **Waiting for the user:** approve the two-pill rule and the priority. --> two pill rules is approved, the finish has priority

**B5. Two quick filters on /products/** (pipeline + site, M). Replanned (user): only "Main-set boosters" and
"Secret Lair".
- **Main-set boosters**: category `booster_pack`, subtype play / draft / set / collector / default, in a set of
  type expansion / core / masters / draft_innovation. This drops promo, theme, welcome, topper, sample, jumpstart,
  six-card, premium, prerelease and "other" packs, and sets of type funny / starter / box / commander / promo.
  About 280 packs in MTGJSON.
- **Secret Lair**: subtype `secret_lair` or `secret_lair_bundle` (~990 products). The 9 Secret Lair commander decks
  have subtype `commander` and would be left out: no general field marks them.
- The list file needs `subtype` and the set's `type` (pipeline, small). No set codes or names in code.
- **Waiting for the user:** packs only, or also the matching boxes? Collector boosters in or out? OK to leave out
  the 9 commander decks?  --> human: packs and boxes and collectors boosters are all in (in this "main products" filter, you can choose a different name)

**B6. Everything follows the bulk threshold** (pipeline + schema + site, M-L). Decided (user): the chart, Typical,
Most, Chance-worth-more and every other figure follow the bulk choice. Today the simulation runs at threshold 0
only. Next: Ada measures the extra run time and product-file size for 4 distributions. The user approves those
numbers, then build.

**B7. Links** (S). Every external link opens a new tab on this branch (done; live after the merge, verify then).
Card links already go to Cardmarket, not Scryfall (DECISIONS 111). With TCGplayer picked they go to TCGplayer.
**Waiting for the user:** "Cardmarket everywhere": also when TCGplayer is picked? --> human: you are right, i meant always link to the buying link website

**B8. Branch previews built with the branch's own pipeline** (Ada + workflows, M). **Approved: right after the
merge of `to-check`.** Today a preview shows the branch's site on `main`-built data in sample mode, so data changes
are invisible until merged. A CI job on each branch push runs that branch's pipeline on the sample sets and
publishes the output for the preview (e.g. a `data-<branch>` branch the Cloudflare preview build reads).
Replaces D1. Proposed with it (not yet approved): short branches merged when green; an automatic page smoke check
after each build; a before → after gate in rule 8 for any rule that moves published numbers up.

## C. Carried over from the old plan
- **C1 (approved, in progress):** Quinn's 113 proposals (`pipeline/verify/QUESTIONS.md` Q-spike): a CM price is
  not a spike if ≥ 2 of trend/avg7/avg agree within 1.5×; ignore gaps < €0.25.
- To check filter on /products/ (DECISIONS 108, 114) and Secret Lair: part of B5 (in progress).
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
- D7. Reader test (fresh agent, 3 tasks) after B1-B3.
- D8. Data rule: the home "Best returns" boxes open with unusual products (Nightmare Bundle Booster, Collector
  Booster Sample Pack, Starter Collection +178%). B5's field rule may help. Measure → decide → build.
- D9. Not checked: a product page with a To check box (needs a full build of this branch), Lighthouse speed.

## Suggested order (when the hold is lifted)
§ 0 steps 1-2 → A1 + A2 (one Builder session) → user answers on B1-B7 → B2 + B3 → B1 → B5 → B4 → B6 → D7 Reader
→ § 0 step 3 (merge).
