# pipeline/verify: independent reference and golden values (v0.5 prep)

An independent reference for the all-products engine; it shares no code with the engine.
Snapshot: MTGJSON 5.3.0+20261210, card prices of 2026-12-10, Cardmarket guide of 2026-12-09,
tcgcsv fetched 2026-12-10.

| file | what |
|---|---|
| `fixtures/inputs.json` | offline extract (2.1 MB): 15 sealed products, 11 booster definitions, 2 decks, 3,611 cards, their retail prices, sealed prices |
| `build_fixtures.py` | rebuilds the fixture from `pipeline/cache/` (AllPrintings.json.xz, AllPricesToday.json.gz, CM guide) + tcgcsv |
| `reference.py` | analytic EV per product and market (k draws from a sheet without `allowDuplicates` = successive weighted draws without replacement, exact inclusion probabilities, DECISIONS 80); `--write` regenerates `golden.json` |
| `montecarlo.py` | separately written pack simulator (second check) |
| `handcheck.py` → `HANDCHECK.md` | per-sheet paper arithmetic for CHK and M10 |
| `sample_check.py` | checks any engine output (card prices, values and figures at every threshold, dates, `pack_era`) on the live inputs |
| `market_prices.py` | card prices from each market's own file by the rulings (DECISIONS 113, 120, 125-127), used by `sample_check.py` |
| `sample_sim.py` | numpy simulation of whole products, used by `sample_check.py` |
| `QUESTIONS.md` | modelling questions + recommended rules: the spec for the engine writer |

Run the tests: `.venv/Scripts/python.exe -m pytest pipeline/verify -q` (the repo's `pytest.ini` points at `pipeline/tests`,
so give the path).

## Golden values (EV at full price; missing price = other market × ECB 1.0855 to the cent, else 0 — DECISIONS 52/70)

| product | Cardmarket EUR | unpriced | TCGplayer USD | unpriced | sealed EUR / USD |
|---|---:|---:|---:|---:|---:|
| CHK draft pack | 5.81 | 0 | 12.33 | 4 | 25.21 / 42.01 |
| ONS draft pack | 10.66 | 1 | 16.92 | 1 | 55.33 / 65.53 |
| M10 draft pack | 5.22 | 0 | 8.60 | 13 | 15.79 / 23.00 |
| KLD draft pack | 4.46 | 0 | 5.80 | 12 | 9.61 / 16.37 |
| MH2 draft pack | 8.57 | 103 | 10.67 | 0 | 9.12 / 12.44 |
| MH2 collector pack | 36.17 ✗ | 194 | 41.09 | 0 | 49.39 / 75.16 |
| MKM play pack | 5.59 | 2 | 6.90 | 2 | 4.35 / 5.57 |
| MKM collector pack | 25.30 | 2 | 27.90 ✗ | 7 | 21.70 / 37.97 |
| MKM play box (36) | 201.22 | 2 | 248.29 | 2 | 151.90 / 140.30 |
| MKM bundle | 56.02 | 2 | 70.54 | 2 | 45.09 / 61.79 |
| JMP pack | 6.99 | 0 | 9.96 | 0 | 5.10 / 7.44 |
| 2X2 collector pack | 73.41 | 0 | 82.07 | 0 | 110.62 / 125.15 |
| MKC Deep Clue Sea | 96.86 | 1 | 140.18 | 1 | 60.78 / 86.34 |
| SLD Sol Ring promo | 5.75 | 0 | 4.93 | 0 | – / 11.94 |

✗ = not shown: unpriced value share over 10% (MH2 collector Cardmarket 24.9%, MKM collector TCGplayer 16.1%). `unpriced` = no price in that market. Full precision, `unpriced_value_share`, `shown` and flags: `golden.json`.
