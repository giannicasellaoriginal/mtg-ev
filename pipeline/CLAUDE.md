# pipeline/: data area guide (Ada)

Read this, then `pipeline/DECISIONS.md` (data rulings). Output format: `docs/product-schema.md`. You do not need
`RESUME.md`, `site/`, or `docs/decisions-history.md` (open the history only to learn why a rule exists).
`verify/` is Quinn's independent check: never import from it and never edit it.

## Map
| file | job |
|---|---|
| `build_products.py` | CLI and orchestration: value products (parallel), write `data/out/` (products, sets, card table shards, index, status, history) |
| `inputs.py` | inputs (downloads or cache) → `W`, sealed prices, guide; offline runs reuse the saved world `cache/world.pickle` |
| `products/world.py` | loads MTGJSON + prices into one plain dict `W` (the "world") |
| `products/model.py` | prices per card (`Pricer`: own, other face, converted), pack models, the `contents` evaluator; `MARKETS`, `CURRENCY` |
| `products/product.py` | one product → its document, or a quarantine with reasons |
| `products/montecarlo.py` | simulation (value distribution, z-check) |
| `products/composition.py` | plain-English pack composition |
| `products/sealed_prices.py` | sealed price per market (Cardmarket guide, tcgcsv) |
| `products/price_sanity.py` | sealed-price rules: not used / warning / to check |
| `products/rules.py` | `rules.json`: thresholds and the plain-English label of every published code (DECISIONS 116) |
| `products/spikes.py` | card prices far from their own market's signals replaced (both markets) |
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
