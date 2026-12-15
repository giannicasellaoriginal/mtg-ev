# pipeline/: data area guide (Ada)

Read this, then `pipeline/DECISIONS.md` (data rulings). Output format: `docs/product-schema.md`. You do not need
`PLAN.md`, `site/`, or `docs/decisions-history.md` (open the history only to learn why a rule exists).
`verify/` is Quinn's independent check: never import from it and never edit it.

## Map
| file | job |
|---|---|
| `build_products.py` | CLI and orchestration: value products (parallel workers), then call the writers below |
| `build_output.py` | writers: product dump, history line, index row, `SetTables` (card table shards, set files) |
| `build_rules.py` | after-build rules rewriting written files: `apply_parts_rule` (97), `apply_to_check` (108, 114) |
| `build_status.py` | `status.json` document (with source times), `sources_log.jsonl`, run summary, peak memory |
| `inputs.py` | inputs (downloads or cache) → `W`, sealed prices, guide; offline runs reuse the saved world `cache/world.pickle` |
| `products/world.py` | loads MTGJSON (contents) into one plain dict `W` (the "world") |
| `products/card_prices.py` | card prices per market from its own file: Cardmarket guide (roofed at avg30, 127), tcgcsv (120) |
| `products/model.py` | compiles a product's `contents` into a node tree (packs, sheets, decks, variables); finishes; re-exports the names below |
| `products/nodes.py` | tree nodes (`Pack`, `SheetModel`, `Fixed`, `Group`, `Variable`), `Quarantine`, exact draw maths, `linear_rows`, `tree_value` |
| `products/pricer.py` | `MARKETS`, `CURRENCY`, `OTHER`; `Pricer`: own, other face, converted price of a card key |
| `products/product.py` | one product → its document, or a quarantine with reasons |
| `products/tree_doc.py` | a compiled tree as published data: product `contents`, set file sheets and decks |
| `products/montecarlo.py` | simulation (value distribution, z-check) |
| `products/composition.py` | plain-English pack composition |
| `products/composition_words.py` | small text helpers and the plain-text rendering of a composition (DECISIONS 85) |
| `products/composition_packs.py` | one pack's slots, rarity mix and foil odds from the compiled model |
| `products/sealed_prices.py` | sealed price per market (Cardmarket guide, tcgcsv); fetches the tcgcsv files |
| `products/price_sanity.py` | sealed-price rules: not used / warning / to check |
| `products/upcoming.py` | upcoming products: release date, cheapest released printing per card (DECISIONS 121) |
| `products/official_prices.py` | official prices of upcoming products from `official_prices.csv` store pages (122) |
| `products/rules.py` | `rules.json`: thresholds and the plain-English label of every published code (DECISIONS 116) |
| `products/spikes.py` | TCGplayer card prices far from their own signals replaced (113) |
| `products/pack_eras.py` | collector's note era of an old single booster pack (129) |
| `measure.py` | a candidate constant (`--set module.NAME=value`) against the rules in force: counts and examples of what changes; writes nothing |
| `sources.py`, `cm_guide.py` | downloads (one User-Agent), ECB rate; Cardmarket guide loader |
| `history.py`, `data_branch.py`, `safe_name.py` | history lines, `data` branch staging, Windows-safe names |
| `tests/` | pytest, offline, on Quinn's fixture (`verify/fixtures/inputs.json`) |

## Work loop
- Unit tests: `.venv/Scripts/python.exe -m pytest -q pipeline/tests/test_<area>.py` (seconds); all: `-m pytest -q` (~20 s).
- One real product, cached inputs, scratch output (never `data/out/` for experiments):
  `.venv/Scripts/python.exe pipeline/build_products.py --offline --n 2000 --out <scratch>/out <product-id>`.
  Product ids: `git ls-tree --name-only origin/data products/ | grep <set>`.
- Measure a candidate rule before building it (writes nothing): `.venv/Scripts/python.exe pipeline/measure.py --set
  price_sanity.MAX_PRICE_PER_VALUE=4` (sealed-price constants: data branch docs, ~5 s; any other constant revalues
  every product twice from the saved world, ~40 s on 3 workers). No one-off counting scripts.
- Full run (`--all`, ~30 min, ≤ 3 workers on this PC): only when the brief asks; run it in the background, stop it after.
- Full live data to inspect: `git show origin/data:products/<id>.json` (extract fields with python, never print it whole).

## Area rules
- Rules are driven by MTGJSON fields (category, subtype, contents, identifiers, prices), never by set codes, names
  or ids. A case the data cannot express: stop and ask the PM.
- A new price rule changes `W` or a product document in exactly one module and gets one test file `tests/test_<rule>.py`.
- Every constant once, named, at the top of its module; the site reads values it needs from the output, never a copy.
- Changing a published number: state before → after on 2-3 real products in the report.
