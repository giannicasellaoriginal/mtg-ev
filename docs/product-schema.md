# Product data contract (schema 3)

The interface between the engine (`pipeline/`), the verifier (`pipeline/verify/`) and the site (`site/`), as it is now.
Change it only with the PM's agreement and edit the field's line in place: no "changes in" sections (git has them).
`(N)` = the ruling in the areas' `DECISIONS.md`, which says why; this file only says where a figure is and what it means.

## Ids and file names
- **Product id**: `<set code lowercase>-<slug>` from the MTGJSON `sealedProduct` name without the set's name, e.g.
  `chk-booster-pack`. Stable once published, so a few are clumsy (`m10-2010-core-set-booster-pack`). Two products with
  one id both get the first 8 characters of their uuid appended.
- **Card key**: `<uuid>:<finish>` (finish = `normal` | `foil` | `etched`).
- Names Windows reserves (`con`, `prn`, `aux`, `nul`, `com1-9`, `lpt1-9`, any case) get a `_` after the stem:
  `sets/con_.json`. `pipeline/safe_name.py` and `site/src/lib/safename.js`; ids inside the JSON are unchanged.

## Files (branch `data`; on `main`, `data/out/` holds the 14 pilots)
| File | Content |
|---|---|
| `index.json` | one row per product (below) |
| `products/<id>.json` | everything one product page shows (below), ≤ 30 KB |
| `cards/<xx>.json` | the one card table (79): 256 files by the first two characters of the card key |
| `sets/<set>.json` | `sheets` (card key, weight) and `decks` (slot, key, count) of the set's products |
| `history/<id>.jsonl` | one line per price date (below) |
| `status.json` | the last run (below); `status_all.json` on `main` is the full run's |
| `sources_log.jsonl` | one line per `--all` build: `{at, prices_dates, sources}` (120) |
| `rules.json` | thresholds and labels the site explains (below) |

Keys `"0"`, `"1"`, `"2"`, `"5"` are bulk thresholds in the market's currency; `"0"` = every card counts. A card priced
exactly at the threshold counts. Null or absent optional fields: the figure does not exist, never 0.

## `rules.json`
Written by every build from the module constants (`pipeline/products/rules.py`, 116); the site never restates them.
```
schema: 3
thresholds: {"<module>.<CONSTANT>": value}   names as in measure.py --set, e.g. "product.HIDE_SHARE": 0.1
codes: {group: {code: {label, why?}}}   groups: not_used, to_check (label + why), hidden_market, quarantine, skipped,
       notes, pack_era (label = the collector's note sentence, 129)
markets: {market: {name, currency, symbol, measure, price_basis}}
groups: {main | secret_lair: {label}} (117)
```

## `products/<id>.json`
```
schema, id, name, uuid, set {code, name, released, type}, category, subtype, kind: "pack" | "composite" | "fixed"
status: "ok" | "quarantined", reasons: [{code, message}]      # quarantined: markets is {}
notes: [{code, message, card?}]                               # e.g. balance_colors, card_price_replaced
sources: {mtgjson_version, prices_dates {cardmarket, tcgplayer}, prices_date (the older), guide_date, fx {usd_per_eur, date, source}}
contents: the contents tree resolved to product ids / card keys, with counts and weights
parts?: [{count, id | null}]                                  # sealed products directly inside (97)
expected_cards, composition? (below), pack_era? (129)
to_check?: [{code, market | null, message, price?, contents_price?, value?, ratio}]   (108, 114)
upcoming?: {release, stage, store?}                           (121)
markets.<cardmarket | tcgplayer>:
  currency, price_basis, shown, reasons [{code, message}]     # shown false = market hidden, with its reason
  value                exact expected value, every card
  sellable_by {t}      the same, counting only cards priced at least t; "0" = value
  foil_value, foil_by {t}    the part from foil and etched cards (128)
  top10_share, top: [{key, name, price, converted, contribution, share, expected_copies}]   the 10 largest contributions
  slots: [{part, slot, expected_cards, avg_value, contribution, sellable_by {t}, cards_by {t}}]   # cards_by: expected cards priced >= t (128)
  coverage: {priced, converted, missing, total, value_share_unpriced, missing_card_share, expected_unpriced_copies,
             face_fallbacks, unpriced_tokens}
  unpriced_top: [{key, name, number, expected_copies, converted_price}]
  pack_price: {value, measure, low, avg? (Cardmarket), date, source, source_url, return, share_worth_more, share_worth_more_by {t}} | null
  pack_price_not_used?: the price fields without return and shares, plus {code, message}; pack_price is then null (87)
  official_price?: {value, currency, source_url, date, return, return_by {t}}   # upcoming products only (122)
  mc?: simulated products (random contents only), below
```
- `pack_price.value` is never under `low` (124). `return` = (value − price) ÷ price. `share_worth_more` = P(value ≥ price).
- Not-used codes, in the order they apply: `price_under_1`, `price_far_below_value`, `no_offer`, `markets_disagree`,
  `price_below_parts` (after every product is valued: index row, history line and status are updated too).
- `mc`: `{n, seed, mean, stderr, z, median, p10, p90, hist {scale, edges, shares}, tails {ref: P(value > ref)}, sellable_by
  {t: mean, stderr, z, median, p10, p90, hist_shares*, tails*}, zero_share_by {t}, sellable_hist_range* [lo, hi]}`;
  `*` = thresholds 1, 2, 5 only (119). `n` is smaller for products with many packs (131). All thresholds use the same draws.
  `stderr` is the simulator's own (pooled copies, if any), not the rows' s / √n.
- `sellable_hist_range`: one log scale for thresholds 1, 2, 5; edge k = lo × (hi / lo)^(k / 50). Draws worth 0 are not
  in `hist_shares`, which sum to 1 − `zero_share_by[t]`.

### `composition` (85)
Generated from the compiled tree only (`products/composition.py`); absent when it can't be built or is over 1,500 bytes.
```
pack:       {cards, items: [item], foil?: P(at least one foil or etched card, if 0 < p < 1), notes?: [str]}
composite:  {cards, parts: [part], packs?: {"SET/code": {name, cards, items, foil?}}}   # packs only if <= 2 distinct
item  {text, cards | avg, sheets: [sheet names], odds?: [{text, p}], rarity?: {rarity: expected cards}}
part  {count, text, cards (per unit), pack?: "SET/code", odds?: [{text, p}], parts?: [part]}
```
`cards` = the same whole number in every pack; `avg` = it varies. `odds` = the alternative mixes of one slot, summing to 1.
Words are used only when the data proves them. Tests: items sum to the pack's expected cards, parts to the product's.

## `cards/<xx>.json` rows
`{name, number, set, rarity, price {cardmarket, tcgplayer}, mcm, tcg, converted?, finish_label?, frame?, spike?, priced_from?, new?}`
- `converted`: markets whose price is the other market's, converted. `mcm` / `tcg`: the shop product the price comes from (111, 120).
- `spike` (113, TCGplayer only): `{tcgplayer: {was, low, ref, dir: "above", used: "cardmarket" | "low", price}}`.
- `finish_label` (foil and etched keys) and `frame`: the card's tags (118).
- `priced_from` {market: {set, finish} | null} and `new` (no released printing): printings only upcoming products hold (121).

## `index.json`
`{schema, built, prices_dates, products: [row]}`. Row: `id, name, set, category, kind, status, groups, to_check?, upcoming?,
markets.<m>: {shown, value, sellable_1/_2/_5, median, pack_price, return, share_worth_more, share_worth_more_1/_2/_5,
price_not_used?, unused_price?, unused_return?, official_price?, official_return?}`.
- `price_not_used`: the code; then `pack_price`, `return` and the shares are null, and `unused_*` say what they would be (117).
- `upcoming: {release, stage: "upcoming" | "just_released", priced, store? {cardmarket?, tcgplayer?}}` (121).
  - **Valued** (contents known): a normal row and product file, cards at the cheapest released reprint; `pack_price`,
    `return` and shares are always null. Return at threshold t = (`sellable_t` − `official_price`) ÷ `official_price`.
  - **Listed** (no contents yet): index row only, `kind: null`, `status: "upcoming"`, `markets: {}`, plus `set_name`.

## `history/<id>.jsonl`
`{date, source, usd_per_eur, upcoming?, markets: {m: {value, sellable_by {t}, foil, median, p10, p90, pack_price, priced,
converted, total, official_price?}}}`. A market's entry is in the line of its own price date, so a line may hold one market (120);
`pack_price` is the used price only. Lines of `chk-booster-pack` before 2026-12-10 have `source: "backfill"` and no price (110).

## `status.json`
`built, mtgjson_version, prices_dates, prices_date, fx, sources, counts, counts_by_reason, quarantined, hidden_markets, skipped,
prices_not_used [{id, market, code, value}], to_check [{id, name, set, codes}], official_price_errors,
missing_official_prices [{id, name, uuid, release, stage}], sealed_price_errors, timings,
peak_memory_mb, tcgcsv_requests, repaired_text_fields`.
- `sources`: `{cardmarket {url, last_modified, etag, created_at}, tcgplayer {url, last_updated}, mtgjson {version, date}}`;
  `probe.yml` compares the live files with `last_modified` and `last_updated`.

## Files the site builds
`/data/list.json` and `/data/upcoming.json` `{built, groups, quick, sets, rows}`: rows and cells are described in
`site/src/lib/plist.ts`, which writes them, and read by `lib/listrow.ts`.

## Inputs kept by hand
`pipeline/official_prices.csv`: `uuid, us_url, eu_url, added_by, added_on`, one row per product (122).
