# Product data contract (schema 3, v0.5)

The interface between the engine (`pipeline/`), the verifier (`pipeline/verify/`) and the site (`site/`). Change it
only with the PM's agreement, and record the change in `pipeline/DECISIONS.md`.

## Ids
- **Product id**: `<set code lowercase>-<slug>`, from the MTGJSON `sealedProduct` name with the set name removed,
  e.g. `chk-booster-pack`, `mkm-play-booster-box`, `mkc-commander-deck-deep-clue-sea`. Stable once published.
- **Card key**: `<uuid>:<finish>` (finish = `normal` | `foil` | `etched`).

## Files (under `data/out/`)
| File | Content | Target size |
|---|---|---|
| `index.json` | one row per product: id, name, set, category, kind, status, per market {value, sellable_1/_2/_5 (sellable value at bulk threshold 1, 2, 5; DECISIONS 99), median, median_1/_2/_5 (128), pack_price, return, share_worth_more, share_worth_more_1/_2/_5 (119)} | ≤ 1 KB per product |
| `products/<id>.json` | everything one product page shows (below) | ≤ 30 KB |
| `cards/<xx>.json` | the ONE card table (v0.7 prep, DECISIONS 79), 256 files by the first two characters of the card key `<uuid>:<finish>`: name, number, set, rarity, price per market, `converted` flags | ~0.1 MB each |
| `sets/<set>.json` | the sheets (key, weight) and decks (slot, key, count) of this set's products; keys point into `cards/` | per set |
| `history/<id>.jsonl` | one line per price date: per market {value, sellable_by{1,2,5}, foil, median, p10, p90, pack_price, priced, converted, total} + usd_per_eur; each market in the line of its own date (DECISIONS 120) | ≤ 400 B per line |
| `status.json` | build date, price dates per market, source times, counts, quarantined products with reasons | small |
| `sources_log.jsonl` | data branch only: one line per `--all` build, its source times (DECISIONS 120) | small |
| `rules.json` | the rules the site explains, from the pipeline's constants (below) | small |

The CHK-only `chk.json` and its histories are retired (DECISIONS 110): the methodology's worked example reads
`products/chk-booster-pack.json`, `sets/chk.json`, `cards/` and `history/chk-booster-pack.jsonl`. That history's lines
before 2026-12-10 carry `"source": "backfill"` (or `"daily"` for 2026-12-09) and `pack_price: null`: they were
converted once from the retired pipeline's history.

## `rules.json`
Written by every build from the module constants (`pipeline/products/rules.py`); the site reads thresholds and labels
here and never restates them.
```
schema: 3
thresholds: {"<module>.<CONSTANT>": value}   e.g. "price_sanity.MAX_VALUE_PER_PRICE": 10.0, "product.HIDE_SHARE": 0.1,
            "product.THRESHOLDS": [0, 1, 2, 5] (bulk), "montecarlo.N": 100000 (names as in measure.py --set)
codes: {group: {code: {label, why?}}}   groups: not_used, to_check (label + why, one sentence each),
       hidden_market (too_many_unpriced, price_date_unknown), quarantine, skipped, notes, pack_era (label only;
       pack_era's label is the collector's note sentence, 129)
markets: {market: {name, currency, symbol, measure, price_basis}}
```

## `products/<id>.json`
```
schema: 3, id, name, set {code, name, released}, category (MTGJSON), kind: "pack" | "composite" | "fixed",
contents: tree as in MTGJSON, resolved to product ids / card keys, with counts and weights
status: "ok" | "quarantined", reasons: [{code, message}]
sources: {mtgjson_version, prices_dates {cardmarket, tcgplayer}, prices_date (older of the two), guide_date, fx}
markets.<cardmarket|tcgplayer>:
  currency, price_basis, value (exact expected value, full prices),
  sellable_by {"0","1","2","5"}: exact value excluding bulk at each threshold ("0" = nothing is bulk = value; default, DECISIONS 76),
  mc: {n, seed, mean, stderr, z, median, p10, p90, hist {edges, shares}, tails {ref: P(value > ref)},
       sellable_by {"0","1","2","5": {mean, stderr, z, median, p10, p90, hist_shares*, tails*}},
       zero_share_by {"0","1","2","5"}, sellable_hist_range [lo, hi]*}   # packs and composites with random parts only
       # * thresholds 1, 2, 5 only (DECISIONS 119); "0" = the top-level hist and tails
  pack_price: {value, measure, low, date, source, source_url, share_worth_more (P(value >= price)), share_worth_more_by {"0","1","2","5"}: same with the sellable value at each threshold} | null
  coverage: {priced, converted, missing, total, value_share_unpriced, missing_card_share}
  slots: [{sheet or part, expected_cards, avg_value, contribution}]   # "where the value is"
  top: [{key, contribution, share, expected_copies}] (top 10), foil_value, top10_share
pack_era: "readable_wrapper" | "mapped_boxes"   # single booster packs by the set's release date; omitted otherwise (129)
```

## Rules
- Exact value is analytic. The Monte Carlo gives distributions and must agree within 4 standard errors, or the
  product is quarantined.
- **Quarantine** (never a wrong number): unsupported model feature, failed invariant, a z-check failure, priced
  value share < 90%, or a contents reference that can't be resolved. The page then says "not available yet: <reason>".
- Missing price → other market converted (ECB), else 0, as for CHK (DECISIONS 52).
- Every number on a page must be traceable to these files; the methodology explains every field.

## Additions accepted in v0.5 (from the engine)
- Per market: `shown` (false when DECISIONS 70 hides it), `reasons`, `unpriced_top` (largest unpriced cards),
  `expected_cards`. Per product: `notes` (e.g. "assumed equal chances").
- `sets/<set>.json` rows also carry sheet and deck membership.
- History line target raised to ≤ 600 B (it's about 470 B).
- Product ids strip the set's name from the MTGJSON product name, so a few ids are clumsy (e.g.
  `m10-2010-core-set-booster-pack`). They're accepted: an id is stable once published, not pretty.

## Changes in v0.6 (engine at full scale; DECISIONS 76)
- `build_products.py --all` evaluates every MTGJSON sealed product except the skipped ones: online products
  (`online_product`) and products with nothing inside that holds cards (`no_card_contents`). Skipped products get
  no file. If two products would share an id, both get the first 8 characters of their uuid appended (none today).
- `status.json`: `counts` {requested, skipped, evaluated, ok, quarantined, hidden_markets}, `counts_by_reason`
  {quarantined, skipped, hidden_markets: {code: n}}, `quarantined` [{id, name, set, reasons}], `hidden_markets`,
  `skipped` [{uuid, name, set, category, reason}], `timings` (a summary and the 20 slowest products, not every
  product), `peak_memory_mb` {main, worker_max, all_processes}, `tcgcsv_requests`, `repaired_text_fields`.
- Card rows are leaner: no `finish` (it's in the key), `converted` is the list of markets whose
  price was converted and appears only when there is one, and null fields are left out.
- New quarantine code `cardcount_mismatch`; new note `list_in_token_slot` (Set Boosters).
- `mc.stderr` is the standard error of the simulated mean as the simulator built it (pooled copies), not the rows'
  own s / sqrt(n); `mc.z` uses it.

## File names (v0.7 prep)
Names Windows reserves (`con`, `prn`, `aux`, `nul`, `com1-9`, `lpt1-9`, any case, any extension) get a `_` after the stem: `sets/con_.json` (Conflux). Applies to `products/`, `sets/`, `history/` and the published `/data/` URLs; page routes and ids inside the JSON are unchanged. `pipeline/safe_name.py` and `site/src/lib/safename.js` implement it. Dropped from card rows because nothing reads them: `scryfall_id`, `cm_guide`.

## Changes in v0.7 R3b: `composition` (DECISIONS 85)
`products/<id>.json` gets a compact `composition`, generated from the compiled tree only (never written per product;
built by `pipeline/products/composition.py`). Absent when it can't be built or would exceed 1,500 bytes.
```
pack:       {cards, items: [item], foil?: P(at least one foil/etched card, only if 0 < p < 1), notes?: [str]}
composite:  {cards, parts: [part], packs?: {"SET/code": {name, cards, items, foil?}}}   # packs only if <= 2 distinct
item  {text, cards | avg, sheets: [sheet names], odds?: [{text, p}], rarity?: {rarity: expected cards per pack}}
part  {count, text, cards (per unit), pack?: "SET/code", odds?: [{text, p}], parts?: [part]}
```
`cards` = a whole number of cards in every pack; `avg` = a varying number. Item `odds` = the alternative mixes of one slot
(sheets that trade places between configurations, e.g. a foil replacing a common), probabilities from the configuration
weights, summing to 1. `rarity` appears only when a slot mixes rarities (single sheet, or a one-card slot) and sums to the
slot's cards. Words are used only when the data proves them (rarity, foil/etched from the finish, "from <set>" from the
cards' set code); sheet names are never turned into claims. Invariants (tests): items sum to the pack's expected cards,
parts sum to the product's, odds in [0, 1] and summing to 1.

## Changes in v0.7 (Ada8): sealed-price sanity gate and composition words (DECISIONS 87)
- **`markets.<m>.pack_price_not_used`** (new, optional): the market's sealed price exists but fails a sanity rule, so it
  is not used. Shape: the same fields as `pack_price` (value, measure, low, date, source, source_url) **without**
  `return` / `share_worth_more*`, plus `code` and `message` (plain English, starts with "not used: "). When it is
  present, `pack_price` is `null`: no return, no "chance worth more", no ranking and no median use that price. The
  card value (`value`, `sellable_by`, `mc`) is unchanged. Codes (`pipeline/products/price_sanity.py`):
  - `price_under_1`: the price is under 1 (EUR on Cardmarket, USD on TCGplayer);
  - `price_far_below_value`: the cards inside are worth at least 10 times the price;
  - `markets_disagree`: both prices passed the two rules above but, converted with the day's ECB rate, one is more
    than 10 times the other; both markets get this code and the same message.
- **`index.json`** market rows: `price_not_used: <code>` when the above applies (then `pack_price`, `return`,
  `share_worth_more` are null). Absent otherwise.
- **`history/<id>.jsonl`**: `pack_price` is the used price only (null when not used).
- **`status.json`**: `counts.prices_not_used`, `counts_by_reason.prices_not_used {code: n}`, and
  `prices_not_used: [{id, market, code, value}]`.
- **`composition` words:** a slot whose cards are all basic lands (MTGJSON supertype "Basic" and type "Land") says
  "1 basic land" / "1 foil basic land" (no rarity word); a slot partly from another set gives the share of its cards
  from that set by draw weight: "(1 in 33 of these from Kaladesh Inventions)", "(80% of these from ...)" (was "(some
  from ...)"). World cards carry `basicLand: true` (index format 2: the pickle cache rebuilds once).

## Changes in v0.8 (Ada): two more sanity rules (DECISIONS 97)
- **`markets.cardmarket.pack_price.avg`** (and in `pack_price_not_used`): the Cardmarket price guide's `avg` for the
  product (null when the guide gives none), next to `low` (lowest current offer). TCGplayer prices have no `avg`.
- **`parts`** (product document, optional): the sealed products this one directly contains, from MTGJSON
  `contents.sealed`: `[{count, id}]`, `id` null for a part that is not evaluated. Absent when there are none.
- **New `pack_price_not_used` codes:** `no_offers` (Cardmarket: no `low` and no `avg`, only a trend) and
  `price_below_parts` (under half of what the `parts` cost together on that market, and under the cards' value).
  `price_below_parts` is applied after every product is evaluated (index row, history line and status updated too).

## Changes in v0.8 (Ada): no liquid market (DECISIONS 104)
- **New `pack_price_not_used` code `illiquid`** (both markets; replaces `no_offers`): the price's `low` (cheapest
  current offer) is null, or more than 3× the price (`price_sanity.MAX_LOW_PER_PRICE`). The index row shows it as
  `markets.<m>.price_not_used: "illiquid"`. No new fields.

## Changes in v0.8 (Ada): illiquid is a warning; the "to check" flag (DECISIONS 107, 108)
No schema bump (additive, like 87/97/104).
- **Sealed price floor (DECISIONS 124; replaces 107's warning):** `pack_price.value` (and `pack_price_not_used.value`)
  is never lower than its own `low` (the market's cheapest current offer): the price trend / market price is raised to
  it, with no marker in the data, before every rule judges it. `pack_price.warning`, index `price_warning`, status
  `price_warnings` and the `illiquid` code and rules.json `warning` group are gone. A missing cheapest offer is the
  `pack_price_not_used` code `no_offer` (DECISIONS 123, message "not used: no one is selling it on <market> right now
  …"; index `price_not_used: "no_offer"`, `unused_price`, `unused_return` as for the others).
- **`index.json`** row top level: `to_check: ["price_above_parts"]` (codes, each once) only when non-empty.
- **`to_check`** (product document, top level, optional, absent when empty): `[{code, market, price, contents_price,
  ratio, message}]`, one entry per market. Code `price_above_parts`: the used sealed price is more than 2×
  (`price_sanity.MAX_PARTS_RATIO`) `contents_price` = Σ count × part's used price + max(0, product value − Σ count ×
  part's value). `ratio` = price / contents_price (2 decimals), `contents_price` rounded to cents. No price changes.
- **`status.json`**: `counts.to_check`, `to_check: [{id, name, set, codes}]` (kept in `status_all.json`).

## Changes in v0.8 (Ada): unused price, groups, card labels (DECISIONS 117, 118)
- **`index.json`** market rows: `unused_price` and `unused_return` ((value - price) / price, as `return`) next to
  `price_not_used`; the product document already holds the price in `pack_price_not_used.value`. Row top level:
  `groups: ["main" | "secret_lair"]` (possibly empty); product `set.type` (MTGJSON set type) added for it.
  `rules.json`: `groups: {group: {label}}`.
- **`cards/<xx>.json`** rows: `finish_label` (string; foil/etched keys only) and `frame` (string), both omitted if absent.

## Changes in v0.8 data round (Ada): Quinn's audit (DECISIONS 112–114)
- **`markets.<m>.coverage.missing_card_share`** (112): share of the expected cards with no price in either market.
  A market is also hidden (`shown: false`, reason `too_many_unpriced`) when it is > 0.10 or the value is 0.
- **Card price far from its own market** (113, replaces 109's Cardmarket-only spike): product note code
  `card_price_replaced` (was `card_price_spike`); card rows `spike: {<market>: {was, low, ref, dir: "above",
  used: <other market> | "low", price}}` (was Cardmarket only, `{trend, low, avg30, avg1, avg7, used, price}`);
  `status.json` `counts.card_price_spikes` (both markets), `counts_by_reason.card_price_spikes` keyed
  `<market>_above`. Since the card floor (DECISIONS 125) no card price lies below its cheapest offer: the note
  `card_price_kept_low`, the `to_check` code `card_price_low` and `spikes.LOW_FLAG_SHARE` are gone, and `price` is
  never under `low`. `rules.json` thresholds add `card_prices.PLACEHOLDER_SALES` (10.0, DECISIONS 126: a Cardmarket
  listing at least that many times both recent sale averages is ignored by the card floor).
- **New `to_check` codes** (114; same list, index row and status as 108): `price_far_above_value` `{code, market,
  price, value, ratio, message}` (used price > 5× the cards' value); `markets_apart` `{code, market: null, ratio,
  message}` (both used prices 2–10× apart). Order: 108's, then 114's price checks.
- **Tokens** (115): `markets.<m>.coverage.unpriced_tokens` = card entries that are tokens with no price in either
  market (valued 0, not counted in `missing` or the unpriced shares). The product note code `tokens` is gone.

## Changes in v0.8 (Ada): distributions at every bulk threshold (DECISIONS 119)
No schema bump (additive). From the same simulated draws as the full value (so draw by draw sellable ≤ full, and
threshold 5 ≤ 2 ≤ 1):
- **`mc.sellable_by.<1|2|5>`** add `hist_shares` (50 shares, 4 decimals) and `tails` {ref: P(sellable > ref)} (same
  refs as the top-level `tails`, 4 decimals). The median, p10, p90 were already there. `"0"` is unchanged (no hist:
  the top-level `hist` and `tails` are threshold 0, identical to before).
- **`mc.sellable_hist_range`** `[lo, hi]`: one log scale for the three thresholds; bin k runs from edge k to edge k + 1,
  edge k = lo × (hi / lo)^(k / 50); lo = the smallest non-zero sellable draw (at least 0.01), hi = the largest. Draws
  worth 0 are not in `hist_shares` (they sum to 1 − `zero_share_by.<t>`); draws under lo (never) or over hi (never)
  would count in the first or last bin. Edges are not listed, to keep the file small.
- `pack_price.share_worth_more_by` was already per threshold; **`index.json`** market rows add `share_worth_more_1`,
  `_2`, `_5` next to `share_worth_more` (null when it is).
- **`rules.json`** thresholds add `spikes.SUPPORT_RATIO` (1.5), `spikes.MIN_GAP` (0.25):
  DECISIONS 113's refinement (a Cardmarket price backed by recent sales, or a change under 0.25, is not replaced).

## Changes in v0.8 (Ada): prices from each market's own file, dates per market (DECISIONS 120)
No schema bump (additive; old fields kept for older readers). Card prices no longer come from MTGJSON: Cardmarket from
its price guide, TCGplayer from tcgcsv (mapping in `pipeline/DECISIONS.md`); the two files are dated separately.
- **`products/<id>.json`** `sources.prices_dates` `{cardmarket, tcgplayer}`: the date of each market's price file
  (guide `createdAt` date; tcgcsv last-updated date). `sources.prices_date` stays = the older of the two (or MTGJSON's
  date in lines and files written before); `sources.guide_date` = `prices_dates.cardmarket`.
- **`index.json`** top level: `prices_dates` `{cardmarket, tcgplayer}` next to `built`.
- **`history/<id>.jsonl`**: same line shape. Each market's entry goes into the line whose `date` is that market's own
  price date, so a line may hold one market only; a build with no new prices for a market replaces that market's
  entry in its date's line (a market hidden that build is removed from it). `usd_per_eur` = the last build writing the
  line. Lines written before keep both markets at MTGJSON's one date.
- **`status.json`** (and `status_all.json`): `prices_dates` as above; `prices_date` = the older; `sources`:
  `{cardmarket: {url, last_modified, etag, created_at}, tcgplayer: {url, last_updated}, mtgjson: {version, date}}`
  (`last_modified` / `etag`: the guide download's HTTP headers; `last_updated`: tcgcsv's last-updated.txt as is). The
  hourly probe (`.github/workflows/probe.yml`) compares the live sources with `sources.cardmarket.last_modified` and
  `sources.tcgplayer.last_updated`.
- **`sources_log.jsonl`** (data branch root, kept across force-pushes like `history/`): one line per `--all` build,
  `{at (UTC build time), prices_dates, sources}`.
- **`cards/<xx>.json`** `tcg`: the TCGplayer product the price comes from; for a card whose foil is a separate
  TCGplayer product (MTGJSON `tcgplayerAlternativeFoilProductId`) its foil key links to that product.

## Changes in the upcoming round (Ada): upcoming products, official prices (DECISIONS 121, 122)
No schema bump (additive). An **upcoming** product has a release date (its own, else its set's) after the build date;
from its release day it is **just released** (stage below) when released on or after 2026-12-15
(`upcoming.JUST_RELEASED_SINCE`) and neither market has a usable sealed price (`pack_price` non-null after the
not-used rules, judged on its normal valuation); with one it becomes a normal product and these fields go. Both
stages are valued, listed and read for official prices the same way.
- **`index.json`** rows of upcoming products: `upcoming: {release: "YYYY-MM-DD", stage, priced: true | false, store?}`.
  `stage`: `"upcoming"` (release after the build date) or `"just_released"` (release passed, still on `/upcoming/`). `store` (optional): `{cardmarket?: <EU store page URL>, tcgplayer?: <US store page URL>}` from
  `pipeline/official_prices.csv`, present whenever the product has a row there (read or not). Two kinds:
  - **valued** (card contents known): a normal row (`status` "ok", or "quarantined" with `priced: false` on an engine
    failure), values from reprints (below). `pack_price`, `return`, `share_worth_more*` are always null: no sealed
    market price is used while on the page. Market rows add `official_price` (number) and `official_return`
    ((value − official_price) ÷ official_price, 4 dp) when an official price was read; absent otherwise. The return at
    bulk threshold t is (`sellable_t` − `official_price`) ÷ `official_price`, as for `unused_return`.
  - **listed** (no card contents yet): `{id, name, set, set_name, category, kind: null, status: "upcoming", groups,
    markets: {}, upcoming: {release, stage, priced: false, store?}}`; `set_name` = MTGJSON set name (valued products carry it in
    their product file's `set.name`); no product file, no history. They also stay in status.json
    `skipped` (`no_card_contents`).
  Upcoming rows never enter rankings, best returns, the typical-booster figure or rank lines (the site filters on
  `upcoming`).
- **`products/<id>.json`** of a valued upcoming product: top-level `upcoming: {release, stage, store?}` (as in the
  index). Values at every bulk threshold are the usual `sellable_by` (cards under the threshold count 0). Each card's price is the
  cheapest released printing of the same card (MTGJSON `scryfallOracleId`) on that market, any set and finish, never
  converted; a card with none counts 0. Markets are always `shown: true` with `reasons: []` (never held back for
  unpriced cards); `coverage.priced` counts the cards priced from a reprint, `total − priced` count 0. No
  `pack_price_not_used`, no spike notes or `to_check`. `markets.<m>.official_price` (optional): `{value, currency,
  source_url, date (UTC day the page was read), return, return_by {"0","1","2","5"}}`: return_by[t] =
  (`sellable_by[t]` − official `value`) ÷ official `value`; `return` = `return_by["0"]`.
- **`cards/<xx>.json`** rows of printings that only upcoming products hold: `price` is the reprint price above;
  `priced_from: {cardmarket: {set, finish} | null, tcgplayer: {set, finish} | null}` (the printing the price comes
  from; null = no released printing priced on that market, the card counts 0 there); `new: true` when the card has no
  released printing at all. No `spike`. A released product holding the same key writes its normal row instead.
- **`history/<id>.jsonl`** of an upcoming product: line-level `upcoming: true`; market entries add `official_price`
  (value) when read. `pack_price` is null.
- **`status.json`**: `counts.upcoming {valued, listed}`; `official_price_errors` [string] (pages that gave no price).
- **`/data/upcoming.json`** (proposed; built by the site from `index.json` like `/data/list.json`, for `/upcoming/`):
  list.json's exact shape `{built, groups, quick, sets, rows}`, rows `[id, name, set, group index, cardmarket,
  tcgplayer, held back or 0, quick bits, release, stage]` for the rows with `upcoming` only (list.json then drops
  them). A market cell is list.json's `[value, price, return, value at 1, at 2, at 5]` with price = `official_price`
  and return = `official_return` (null when none), so products.js computes returns at a threshold unchanged; a listed
  row has cells 0.
- **Official price source:** `pipeline/official_prices.csv`, one row per product: `uuid` (MTGJSON sealed uuid),
  `us_url`, `eu_url` (either may be empty), `added_by`, `added_on`. The US page gives TCGplayer's official price (USD),
  the EU page Cardmarket's (EUR); a page with no schema.org offer price, or a wrong currency, gives none that day.

## Changes in v0.8 (Ada): card price roof, figures per threshold, undated prices, collector's note (DECISIONS 113, 120, 127-129)
No schema bump (additive, except where said).
- **Card price roof** (127): a Cardmarket card price is never above the finish's `avg30`; `markets.cardmarket.price_basis`
  now reads "Cardmarket Price Trend, never above its 30-day average sale" (card prices only; sealed prices stay the
  Price Trend). **113 only on TCGplayer:** `spike` on a card row, the note `card_price_replaced` and
  `counts_by_reason.card_price_spikes` (`tcgplayer_above` only) keep their shapes, never with `cardmarket`;
  `rules.json` thresholds lose `spikes.SUPPORT_RATIO`; the note's text names TCGplayer's cheapest and median listing.
- **Figures per threshold** (128), keyed like `sellable_by` (`"0"` = today's figure): `markets.<m>.foil_by` {t: value of
  the foil and etched cards counting only prices >= t; `"0"` = `foil_value`}; `markets.<m>.cards_by` {t: expected cards
  priced >= t; `"0"` = `expected_cards`}; each slot (`slots[]`, incl. the merged "N other slots") adds `cards_by` (the
  slot's `sellable_by[t] / cards_by[t]` = the average card at t). A card priced exactly t counts, below t does not.
  `markets.<m>.top10_share_by` {t: the 10 largest contributions at t / `sellable_by[t]`; `"0"` = `top10_share`}: `top`
  is chosen at threshold 0, so at t > 0 it can lack cards. `index.json` market rows add `median_1`, `_2`, `_5` (the
  median of the sellable value at t, from `mc.sellable_by`; null as `median` is).
- **Undated prices** (120): a market whose price file states no date has `shown: false`, reason code
  `price_date_unknown` (label in `rules.json` `codes.hidden_market`), no sealed price, no history entry, and
  `sources.prices_dates.<market>` null; the other market uses none of its prices. Both undated: the load fails.
- **`pack_era`** (129) on the product; `rules.json` `codes.pack_era.<code>.label` = the sentence, thresholds
  `pack_eras.READABLE_BEFORE` ("1995-04-01") and `pack_eras.MAPPED_THROUGH` ("2013-12-31").
