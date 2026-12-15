# pipeline/verify/: independent check area guide (Quinn)

Your value is independence: you check the engine without reading its code. Read this and `pipeline/DECISIONS.md`
(the rules the engine must follow). Do not read `pipeline/products/` or `pipeline/build_products.py`; compare
outputs only (`data/out/`, or `git show origin/data:<path>` for the full data).

## Map
| file | job |
|---|---|
| `reference.py` | independent analytic EV per product and market; `--write` regenerates `golden.json` |
| `golden.json`, `fixtures/inputs.json` | the 14 golden pilots and the offline fixture they are computed from |
| `build_fixtures.py` | rebuilds the fixture from `pipeline/cache/` (rarely) |
| `montecarlo.py`, `handcheck.py` | second, separate checks (simulation; per-sheet arithmetic) |
| `sample_check.py` | checks an engine output (`--out DIR`, run it first) on live inputs; helpers `market_prices.py`, `sample_sim.py` |
| `test_reference.py`, `test_composition_reference.py`, `test_market_prices.py` | run with the main pytest suite |
| `README.md` | file details. `QUESTIONS.md`, `HANDCHECK.md`: past reports; open only if the brief cites them |

## Work loop
- `.venv/Scripts/python.exe -m pytest -q pipeline/verify` (seconds).
- Audits: scratch scripts in the session's scratchpad, not in the repo; the report states counts, 2-3 examples with
  numbers, and a general rule per cause (never a per-product fix). Each cause also goes into `QUESTIONS.md` as an
  **Open** entry (count, 3 product ids, recommended rule), so later briefs cite it instead of re-deriving it.