# Data rulings in force (pipeline/)

Current rules only, one bullet each, ≤ 4 lines. `(N)` = item N in `docs/decisions-history.md` (why, evidence).
A change edits the bullet in place; a new rule gets the next free number (the last is in `docs/decisions-history.md`)
and its long form goes to the history file. Never two versions of a rule.

## Card prices
- **Source (120, was MTGJSON):** each market's own file, only finishes the card has (`products/card_prices.py`).
  Cardmarket: guide by `mcmId`, `trend` / `trend-foil`; etched = `trend-foil` only without a foil finish. TCGplayer:
  tcgcsv `marketPrice` of every listed group: normal (`tcgplayerProductId`, Normal), foil (alternative foil product
  if any, else main; Foil), etched (`tcgplayerEtchedProductId`, Foil). Not in the file: unpriced. MTGJSON = contents.
- **Floor (125, user):** "a card's price on a market is never below that market's cheapest current listing for that
  card and finish, with no exceptions": any price used (own, other face, converted) is raised to that market's `low`
  / `low-foil` (TCGplayer `lowPrice`) and is then the market's own; a listing with no price of any source makes none.
  No marker in the data (`card_prices.floors`, `W["price_floor"]`, `pricer.Pricer`).
- **Roof (127, user):** "a price may not exceed what the card actually sold for on average": a Cardmarket card price
  (own, per card and finish; `-foil` fields for foil and etched) = max(min(trend, avg30), cheapest listing). The floor
  (125) wins; a placeholder listing (126) does not lift; avg30 missing or ≤ 0: no roof. TCGplayer has no sale averages,
  so no roof; sealed prices are unchanged (`card_prices.build`).
- **Placeholder listing (126, user):** "a Cardmarket listing ≥ 10× both recent sale averages is a placeholder: the
  floor ignores it" (`avg7` and `avg30` of the finish, `card_prices.PLACEHOLDER_SALES`); the trend stands, and a
  TCGplayer price converted from it is floored only at TCGplayer's own listing. A missing average: floor applies.
- **Missing price:** the other market's price for the same card and finish, converted at the day's ECB rate and
  marked `converted`; else 0. Another face's price stands in for a missing face (4, 52–54, 70).
- **TCGplayer price far from its signals (113, was 109):** a TCGplayer card price > 3× above its cheapest listing
  AND > 2× above the median listing, from the price's own row, and moving it ≥ 0.25 USD: replaced by Cardmarket's
  (roofed) price converted if not under the cheapest listing, else the cheapest listing (the floor wins, 125); when
  that converted price is not lower, both markets agree and the price stands. Cardmarket has no such rule (the roof, 127). Notes name cards ≥ 1%.
- **Hidden market:** a market is not shown when over 10% (`product.HIDE_SHARE`) of its value is estimated from the
  other market, or over 10% of its expected cards have no price in either market, or its value is 0; both hidden =
  held back `too_many_unpriced` (52–54, 70, 112).

## Values
- **No fees** (23). **Bulk threshold** 0 / 1 / 2 / 5 in the market's currency, all computed daily; return =
  (sellable value at the threshold − sealed price) ÷ sealed price (57, 76).
- **Engine** (`products/`): every MTGJSON paper sealed product through its `contents` tree; online products and
  products without cards are out of scope (74, 77). Exact expected value, draws without duplicates by exact
  successive-draw inclusion probabilities (80). Monte Carlo 100,000 draws; a product whose simulated mean is > 4
  standard errors from the exact value fails (8, 9, 77).
- **Products with many packs (131, user):** 24 or more copies of one random part: 20,000 products, every copy simulated
  (no shared pool), so a chance is within about ±0.7 points (95%), like any independent sample.
- **Decks** count every listed card incl. the display commander and the `tokens` board; non-cards count 0. Tokens
  are cards like any other, valued at their price; a token with no price anywhere counts 0 and is not unpriced
  (source `token`; it raises neither hidden-market share). Unweighted `variable` contents: equal chances, flagged
  (71, 73, 115).
- **Figures per bulk threshold (128, user):** "every value number follows the bulk threshold": per market `foil_by`,
  per slot `cards_by` (expected cards priced ≥ t, same boundary as
  `sellable_by`); 0 = the figure today.
- **Distributions per bulk threshold (119):** the same simulated draws give the sellable value's median, p10–p90,
  histogram (one log scale for thresholds 1, 2, 5; draws worth 0 apart), chance worth more than each reference and
  share worth more than the price at every threshold; threshold 0 is the full value's, unchanged.
- **Held back (quarantine):** a product failing a check is published with its reason and no numbers (74, 77).
- **Collector's note (129, user):** a single booster pack (category `booster_pack`, not
  subtype `promotional`: never sold in boxes) gets `pack_era` by its set's
  release date: before 1995-04-01 "readable_wrapper", through 2013-12-31 "mapped_boxes", later none; collectors'
  reports, not Wizards (`products/pack_eras.py`, text in `rules.json`). Nothing numeric, no "to check".
- **Composition text** is generated from the data only (85, 88).

## Sealed prices
- **Source:** Cardmarket guide trend by `mcmId`; TCGplayer Market Price via tcgcsv (61).
- **Not used** (struck through, reason shown, no return; card value unchanged), in order: `price_under_1`;
  `price_far_below_value` (cards ≥ 10× the price); `no_offer` (no cheapest current offer on the market, 123);
  `markets_disagree` (markets > 10× apart: neither used; also checked against a `no_offer` or `illiquid` price, which
  it replaces); `price_below_parts` (under half its sealed parts and under its card value) (87, 90, 97).
- **Floor (124, user):** a market's sealed price is "never lower than the cheapest listing, no exceptions": raised to
  the market's cheapest current offer (`low`) first (`price_sanity.lift`), every rule then judges the raised price;
  nothing marks the lift in the data. Replaces 107's `illiquid` warning (gone).
- **To check (108):** a temporary debug flag for the user, figures unchanged. `price_above_parts`: sealed price > 2×
  its contents bought separately. `price_far_above_value`: a used price > 5× the card value; `markets_apart`: both
  used prices 2–10× apart (114). Data: product `to_check`, index `to_check`, status `to_check`. New checks go here.
- Price checks compare a product only with **identical** products inside bundles, never "similar" ones (97).
- **A price not used is still published (117):** index row `unused_price` and `unused_return` (return the price would
  give on the full value), only next to `price_not_used`; `pack_price`, `return` and rankings stay null.

## Upcoming products
- **Upcoming (121):** release date (the product's own, else its set's) after the build date (`products/upcoming.py`);
  **just released (U4):** released on or after `upcoming.JUST_RELEASED_SINCE` (2026-12-15) and neither market has a
  usable sealed price (`pack_price` after the not-used rules; a warned price counts), judged on its normal valuation.
  No time limit. Both stay on the upcoming page (`upcoming.stage`) and are valued as below; the first usable price
  makes it a normal product. The parts rule (97) runs after the move: none in scope today (22 older products lose
  every price to it).
  With card contents: each card at the cheapest released printing of the same card (oracle id) on that market, any
  set and finish, never converted; none → 0 (`new` if no released printing). Printing released = set released and,
  if decks list it, one of them released. No sealed market price, never held back; without contents: index row only.
  Without contents, listed while on the page.
- **Official price (122):** `pipeline/official_prices.csv` rows, store page JSON-LD offer read once a day while
  upcoming; USD → TCGplayer, EUR → Cardmarket, else none; return = (value − official) ÷ official at every bulk
  threshold (`return_by`). Each row's pages are the product's store links (`upcoming.store`), read or not (U4).

## Output and platform
- `data/out/` on main: the 14 pilots, `status_all.json`, `data_sha.txt`. Full output: orphan branch `data`, one commit
  force-pushed daily; card table in 256 shards, Windows-safe names (78, 79, 91).
- **Groups (117):** index row `groups` from category, subtype and the set's type (`products/groups.py`): `main` =
  booster pack/box, subtype play/draft/set/collector/default, set type expansion/core/masters/draft_innovation;
  `secret_lair` = subtype secret_lair(_bundle). Labels in `rules.json` `groups`. `to_check` codes are in the row (108).
- **Card finish and frame labels (118):** card rows `finish_label` (special foil from `promoTypes`, foil/etched keys
  only) and `frame` (borderless > showcase > extended art > full art), from `products/card_labels.py`; omitted if absent.
- **`rules.json`** (next to `index.json`): every threshold the site explains and every published code's label, written
  from the module constants (`products/rules.py`); the site reads it and never restates them (116).
- Card table rows carry shop ids `mcm` (Cardmarket) and `tcg` (TCGplayer: the product priced, 120) for links (111).
- One engine for every product: no second, CHK-only pipeline (110).
- **Daily job** `daily.yml`, 12:30 UTC: tests, pilots, `--all`, publish `data`, commit main; `--all` failing never
  blocks main (78, 91).
- **Hourly probe (120):** `probe.yml` makes one HEAD of the guide and one GET of tcgcsv `last-updated.txt`; either
  newer than the data branch's status.json `sources` → starts `daily.yml` (its concurrency group: never two builds).
- **Dates and source times (120):** a price is used only when its source states its date (guide `createdAt`, tcgcsv
  last-updated), and carries that date, never the run date; history: each market in its own date's line. An undated
  market is not used that day (hidden, `price_date_unknown`, no converted price into the other, no history entry);
  none dated: the load fails and nothing is published. status `sources` (guide Last-Modified, ETag, createdAt;
  tcgcsv last-updated; MTGJSON version); `--all` appends it to `sources_log.jsonl`, kept on `data` like `history/`.
- **Independent reference:** `verify/` (written without reading the engine) must agree on the 14 golden pilots (80).

## Sources and terms
- Cardmarket's terms ask for written agreement; the user chose to proceed while the site has no traffic; remove its
  output if Cardmarket objects (46). tcgcsv: the project's User-Agent, ≥ 100 ms between requests, every file once
  per build (a build per source update, 120) (61, 77).
  MTGJSON credited (18).
