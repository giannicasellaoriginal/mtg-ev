# Decisions history (items 1–131)

The full record, oldest first, as written at the time. Item numbers are stable; code cites them as "DECISIONS N". Current rulings: `pipeline/DECISIONS.md` (data) and `site/DECISIONS.md` (site). Read this file only to learn why a ruling exists.
Not kept up to date: where this file and a current DECISIONS file disagree, the current one wins.

## Data
1. **Pack model from MTGJSON** `CHK.json` `booster.draft`: 8 configs (total weight 343,000), 6 sheets, 15 cards
   (11 C / 3 U / 1 R, matching retailers). MTGJSON's foil rates used as is.
2. Booster type `draft` only; `tournament` and `fat-pack` are other products.
3. Sheets as given (Brothers Yamazaki 160a/160b are two entries; basics only on the foil common sheet).
4. **Flip cards:** side-b references are normalised to side a and de-duplicated (`flip_face_fixes`, currently 0). For
   pricing, a missing side-a price uses the other face's.
5. **Prices:** MTGJSON `AllPricesToday`, paper `retail`, latest date; `normal` for non-foil sheets, `foil` for foil
   ones. Cardmarket EUR, TCGplayer USD (asserted). No conversion except item 52.
6. **Missing price → 0** (`MISSING_PRICE_VALUE`), with coverage shown. A foil price is never borrowed from the
   non-foil one.

## Calculations
7. ~~Net EV with 0.50 bulk and a 10% fee~~ → items 21–23.
8. **Monte Carlo:** 100,000 packs, seed 20041001, NumPy `default_rng`, without replacement within a sheet
   (Efraimidis–Spirakis). The common sheet's colour balancing is ignored. The same packs serve every figure.
9. The build fails if |simulated mean − analytic EV| > 4 standard errors (for every variant).
10. Histogram: 50 log-spaced bins (the distribution is right-skewed).
11. Reference values for P(value > x): 1, 2, 5, 10, 20, 50 in the market's currency.
12. Top cards ranked by contribution to the full EV, per (card, finish).

## Site
13. Astro 7 static, stylesheet inlined, system fonts, SVG favicon only, light/dark via `prefers-color-scheme`.
    JavaScript: see item 59.
14. `compressHTML: false` (otherwise Astro drops spaces next to `{expressions}`); Cloudflare compresses anyway.
15. The site reads `../data/out/*.json` at build time; Cloudflare builds with root `site` on a full checkout.
16. Node 24 pinned for Cloudflare (`site/.node-version`).
17. Fan Content Policy notice verbatim, title "mtg-ev". Free, no ads or login, no Wizards logos or card images.
18. MTGJSON (MIT) credited anyway. Not affiliated with Wizards, Cardmarket, TCGplayer or MTGJSON.
19. `data/out/` is committed (Cloudflare doesn't run Python); downloads are cached in git-ignored `pipeline/cache/`.
    Must change before scaling up (ROADMAP C8).
20. `robots.txt` and a real `404.html` (otherwise Cloudflare serves the home page for unknown paths).

## v0.2
21. **Two values per market:** full (every card at its price) and **sellable / excl. bulk** (a card strictly below
    the threshold counts 0). JSON `ev_full`, `ev_ex_bulk`, `mc`, `mc_ex_bulk`; schema 2.
22. Bulk threshold 2.00 in each market's own currency (equal numbers, not an FX equivalence). See item 57.
23. No fees deducted anywhere (marketplace, payment, shipping).
24. Monte Carlo for both values on the same packs; histogram for full value only (excl. bulk is 0 for most packs).
25. Missing-price list per market (`missing_prices`), shown in a footnote.
26. **Every number has an ⓘ:** a native `<details>`, opened by click, tap, Enter or Space, with an aria-label and
    aria-describedby. It is positioned so it never runs off-screen; `name="info"` makes tips exclusive where
    supported.
27. **History:** one line per date in `data/out/history/chk.jsonl`, upserted (idempotent). The site draws a sparkline
    from the second line on.
28. **Daily job** `.github/workflows/daily.yml` at 12:30 UTC (and on dispatch): pytest, `build_data.py`, then a
    commit of `data/out/` if it changed. On PRs touching `pipeline/` it runs as a check. Cloudflare deploys on every
    push to `main`, including the job's.
29. `prices_oldest` is reported next to `prices_as_of`, so a mix of price dates would be visible.
30. Methodology renders worked numbers from the live data and links the repo.
31. Odds shown as "1 in N packs" (whole below 100, else 3 significant figures); the exact figure sits in the ⓘ.
32. Rarity column (later C/U/R/M letters) explains why a frequent uncommon can outweigh a pricier rare.
33. "Where the value is": expected cards per pack × average value per sheet (the `slots` data).
34. Top-10 chase weight = summed share of the 10 largest contributions in the full value.
35. **`/cards/`**: one row per sheet entry (price and contribution per market; contributions sum to the EV, tested),
    grouped by sheet; odds once per sheet; columns explained once.
36. `/data/chk.json` and `/data/history/*.jsonl` are published unchanged by static endpoints.
37. "No ads, no affiliate links, no sponsorship" is stated.
38. mtg.wtf lists the same 8 CHK configurations: consistency, not independent proof (likely shared upstream).
    PackSim's figure is not quoted (couldn't be re-checked).
39. Later ideas go to `ROADMAP.md`.

## Price sources
40. **What MTGJSON "retail" is** (checked by hand on Sensei's Divining Top, 2026-12-10): Cardmarket = **Price
    Trend**; TCGplayer = **Market Price, Near Mint**. Scryfall gives the same values. Confirmed for all 594 Cardmarket
    entries by item 45. The two markets use different measures; stored as `price_basis`.

## History backfill
41. History lines are keyed by **price date** (not build date) and carry `source` (daily or backfill), `built` and
    coverage.
42. `pipeline/backfill.py` rebuilds past days from MTGJSON `AllPrices` (90 days) with the same `compute_market` and
    **only that day's prices** (no carry-forward). It reproduces the daily build exactly for 2026-12-09.
43. Backfilled days use the current card list (CHK hasn't changed since 2004).
44. A backfill never replaces a daily line, and a daily line replaces a backfill. The backfilled stretch is shaded
    on the chart; the x axis is proportional to date.

## Cardmarket price guide
45. Source: `downloads.s3.cardmarket.com/productCatalog/priceGuide/price_guide_1.json`, public with no login. Per
    product: `trend`, `avg1`/`avg7`/`avg30`, `avg`, `low` (+ `-foil`), **no counts**. Joined on MTGJSON `mcmId`. Its
    `trend` equals our Cardmarket price for 594/594 entries.
46. **Terms:** Cardmarket's T&C §9.1 and §10.2 require written agreement to show prices on external sites. The user
    chose to proceed without asking first (no traffic yet); the permission email is still to be sent. If Cardmarket
    objects, remove the guide's output.
47. Price agreement: spread = (max − min of trend, avg1, avg7, avg30) ÷ trend; it "disagrees" above 0.50. A warning
    only.
48. Sensitivity value: every entry at the median of its four measures (€5.67 vs €5.81 on 2026-12-09).
49. A daily snapshot of the CHK rows (`data/out/history/cm_guide_chk.jsonl`, ~21 KB/day) to test later whether `avg1`
    reveals sale days (ROADMAP B3).
50. The guide is optional: if it fails, the build continues and the site says so.
51. TCGplayer has no equivalent check (one Market Price per card).

## Conversion of missing prices
52. A missing price in one market takes the other market's price for the same card and finish, converted at the ECB
    reference rate (USD per EUR) and rounded to the cent (the user's decision). The bulk threshold applies as usual.
53. Converted entries aren't counted as "priced" (e.g. "590/594 priced · 4 converted"). They're listed and marked
    `*` on `/cards/`. JSON: `converted_prices`, `cards[].converted`, `sources.fx`.
54. No ECB file that day → no conversion. The backfill uses each day's own rate (`eurofxref-hist.zip`, the latest
    earlier rate on holidays); the effect on history was ≤ $0.003.
55. HTTPS uses `certifi` (Windows Python couldn't verify the ECB certificate chain without it).

## Key figures and the bulk switch
56. Key figures: top-10 chase weight, foil value (the foil sheets' contribution), and 7- and 30-day changes (vs the
    latest history day ≤ now − N; "n/a" if too short). History carries `ev_foil` and `ev_foil_ex_bulk`.
57. **Bulk threshold 0, 1, 2 or 5, chosen by the reader** (default 0 since item 76; originally 2). Every variant is computed in full daily (exact
    value, simulation stats on the same packs with their own mean check, per-sheet terms, history `ev_ex_bulk_by`).
    The site shows the picked one with CSS `:has()`; old browsers show all of them, labelled.
58. `backfill.py --days N` rebuilds only the newest N dates.

## v0.3
59. **The only JavaScript:** a ~300-byte inline script that closes an open ⓘ on an outside click/tap or Esc. Without
    JS the tips still work. The switches stay CSS-only.
60. Plain-language names (average pack value, sellable value, typical pack, most packs); every tip links to its
    methodology section; market switch, one market at a time (Cardmarket by default).
61. **Sealed booster price** (`pipeline/pack_price.py`):
    - Cardmarket: the guide's Price Trend for the sealed product (`mcmId`).
    - TCGplayer: Market Price from tcgcsv.com, a free daily mirror of TCGplayer's catalogue (`tcgplayerProductId`;
      custom User-Agent, one sync a day).
    - Optional: null on failure. Stored as `markets.*.pack_price`, and as a number in history.
    - CHK, 2026-12-09: €25.21 vs €5.81, $42.01 vs $12.33. Thin sales, and the site says so.

## v0.4 design pass (Iris: design, Pascal: performance)
62. **Budgets enforced in CI** (`site/scripts/check.mjs`, `npm run check`, workflow `site-check.yml`). It fails on:
    - broken anchors or duplicate ids
    - an ⓘ without its "How it's calculated" link (except "data built")
    - a missing market panel or switch rule
    - HTML over budget (home 110 KB, cards 215, methodology 50, other pages 30)
    - more than one `<script>`, or over 1 KB of inline JS
    - external resources, or raster images other than the favicon
    - more than one font, or a woff2 over 35 KB
    - a block element inside `<p>`
    - missing legal text

    Lighthouse targets (mobile, median of 3): Performance ≥ 95, with one page allowed down to 90 for a major,
    documented visual gain. Accessibility, Best practices and SEO 100; CLS ≤ 0.02.
63. `content-visibility:auto` on `/cards/` sheets (size estimated from the row count): Performance 89 → 98–99, no
    visible change.
64. Design tokens (neutral greys, one blue accent, type and spacing scales, 960 px width).
    - Switches as segmented controls; ruled figure tiles.
    - **Booster headline** per market: the return of opening one (e.g. −77%), a sentence, two comparison bars, and
      a "collector's premium, few sales" caveat with an ⓘ linking to `#pack-price`. Return = (sellable value at the
      chosen bulk threshold − price) ÷ price (item 76; at the default 0 that is the average value).
65. Charts: inline SVG themed by CSS variables, accent plus dashed ink line, direct labels, faint gridlines.
    - Tables: boxless, hairline rows; top-10 share as inline bars.
    - Value bar in accent tints.
66. `/cards/` key and sheet jump links; methodology typography and two-column contents. Mobile pass: no sideways
    scroll at 375 px, tap targets ≥ 24 px.
67. Verified: Lighthouse home 100, cards 99, methodology 100; all others 100; CLS 0. HTML 95 / 197 / 46 KB.
68. PM additions:
    - "About 1 in N packs holds cards worth more than it costs" (`pack_price.share_packs_worth_more`, from the same
      simulated packs, full prices). CHK 2026-12-10: 1 in 39 (Cardmarket), 1 in 16 (TCGplayer).
    - Live Lighthouse after deploy: 100 / 99 / 99.

## v0.5 modelling rules (PM, from Quinn's pipeline/verify/QUESTIONS.md)
69. **Finish:** a sheet's finish is `foil` / `normal`, and **etched** when the card's `finishes` has `etched` but not
    `foil`, or when the sheet name contains "etched". The price is looked up for that exact finish.
70. **Missing prices:** keep DECISIONS 52 (the other market's price converted at ECB, else 0) for every product; the
    reference implementation applies it too. Per market, the **unpriced value share** is estimated with the other
    market's (converted) price. If it's over 10%, that market's value is not shown ("not available: too many cards
    without a price"). The other market can still be shown.
71. **Decks:** every card MTGJSON lists in the product counts, including `displayCommander`. Tokens and non-card
    items (`other`) count 0, and the page says so.
72. Multi-draw sheets with unequal weights and no `allowDuplicates`: the exact value uses the linear mean (error
    ≤ 0.02%); the Monte Carlo draws without replacement. **Superseded by 80** (exact successive-draw probabilities). **Superseded by 79 (v0.7):** the error bound was wrong
    (up to 1.5% per product); the exact value now uses exact inclusion probabilities for draws without replacement.
73. `variable` contents: P = chance ÷ total weight; without weights, equal chances, flagged on the page ("assumed
    equal chances"). Booster types never referenced by a sold product (arena, mtgo, samples) are skipped. Box toppers
    come only through `contents`.

## v0.5 engine (Ada; PM review 2026-12-10)
74. `pipeline/products/` + `build_products.py` value any MTGJSON sealed product.
    - Reproduces Quinn's independent `golden.json` to 1e-6 for the 14 pilots, both markets.
    - An exact pass over all 4,380 MTGJSON products runs without errors: 4,079 can be valued; 198 MTGO redemptions
      and 71 accessory-only products are skipped; 10 reference missing decks; 3 have too many unpriced cards.
    - **Open before scaling (v0.6):** 19 Set Booster packs model 12.25 expected cards vs cardCount 12, so they'd be
      quarantined until it's understood.
    - Runs in the daily job after CHK with `continue-on-error`, so it never blocks CHK.
    - Speed: index load 3.7 s; median 0.17 s per product; a 36-pack box takes 4 s (3.6M simulated packs), which
      v0.6 must solve (fewer simulated boxes, or build box sums from pack samples). Peak memory about 1 GB.
75. **Product pages** (v0.5, Iris): `/p/<id>/` for every product in `index.json` and `/products/` (a static table by
    set). They share the switches, ⓘ, charts and formatting with the CHK home page.
    - States: a hidden market (reason, unpriced share, top unpriced cards); quarantined (reason, no numbers);
      "What's inside"; notes as caveats; fixed-content products have no chart.
    - Budgets: each product page ≤ 110 KB (41–77 KB today); `/products/` 60 KB (~1 KB per product, so it must be split
      or paged before ~45 products, in v0.7); methodology 50 → 70 KB (new `#products` section).
    - Lighthouse 98–100 on all checked pages.
    - **Known gaps for v0.6:** some MTGJSON card numbers are mis-encoded ("310â€ "; repaired on the site, but must
      be fixed in the engine); no per-threshold chances in schema 3; `/` still reads `chk.json`.
## Bulk threshold 0 (Bolt; user request 2026-12-10)
76. **Default bulk threshold is 0** (choices 0/1/2/5, both markets): nothing is bulk, so the sellable value equals the
    average pack value. The booster headline (return %, sentence, bars, "1 in N packs worth more than it costs")
    follows the chosen threshold: return = (sellable value at the threshold − price) ÷ price; share = fraction of the
    same simulated packs whose sellable value at that threshold is ≥ the price (`share_packs_worth_more_by` in
    `chk.json`, `share_worth_more_by` in schema 3; keyed by threshold, "0" = all cards). Schema 3 now counts a pack
    as worth more when its value is ≥ price (was >), matching CHK. The top-10 cards tables got a total row (= top-10
    chase weight, accepted redundancy). `index.json` still carries the return on the full value (= threshold 0).

## v0.6 engine at full scale (Ada)
77. **Set Boosters, encoding, speed, scope.**
    - **Set Boosters (12.25 vs cardCount 12) are our check, not a data error.** In Set Boosters (ZNR to WOE, CLB,
      CMM: 18 packs) the token/ad slot holds a card from The List in 25% of packs. MTGJSON lists that card (13 cards in
      25% of configurations) while cardCount counts only the 12 Magic cards outside that slot. The card is real and
      valued; the cardCount check now allows exactly the expected `theList` draws of a `*/set` booster and adds the
      note `list_in_token_slot`. Anything else is quarantined as `cardcount_mismatch`: today only the Unglued booster
      (MTGJSON gives 9.6 cards: 2 of 5 configurations list 9 cards for a 10-card pack).
    - **Mis-encoded text:** card names and numbers that are UTF-8 read as Windows-1252 ("310â€ " → "310†") are
      repaired when the world is loaded (`world.fix_mojibake`; text that doesn't re-encode to valid UTF-8 is left
      alone). Today's MTGJSON files contain none (byte scan of AllPrintings and AllPricesToday; the engine's outputs
      have "310†"): the site's repair most likely met a file read with the wrong encoding. It is now redundant.
    - **Speed: pooled copies.** A product holding `count` copies of a random part (36 packs in a box, 6 boxes in a
      case) no longer simulates `count × n` copies. It simulates one pool of n copies and gives every product `count`
      of them through `count` random permutations of the pool, so every pool row is used exactly `count` times. Why
      this rather than fewer simulated boxes: every product keeps n = 100,000 draws (histogram, tails and "share
      worth more" stay as precise as for a pack), and the mean is exactly `count` × the pool's mean, so the
      4-standard-error check stays exact: each node returns its totals and the variance of their mean (packs:
      s²/n; pooled: count² × the pool's; variable: within + between options), and z uses it. The spread is that of
      independent copies except when two copies of a part in one product coincide: with M copies per product
      (216 packs in a case) the chance is ≈ M²/2n and the variance grows by ≈ (M − 1)/n, so pooling is used only
      when n ≥ 200 (M − 1) (≤ 0.5%; a case: 0.2%); otherwise copies are simulated directly. Pools nest (a case's 6
      boxes from a pool of boxes made from a pool of packs). MKM play box 4 s → 0.4 s; MKM play box case ~25 s →
      0.4 s; p10/median/p90 agree with independent simulation within 0.3%. The mean's standard error is larger
      (√count × for a box: the pool of packs is the real sample size), which the z-check uses.
    - **Scope:** `build_products.py --all` evaluates every sealed product except online products (`online_product`)
      and products with nothing inside that holds cards (`no_card_contents`); those get no file, only a line in
      `status.json` with counts per reason. Worker processes (`--workers`, default all cores with `--all`; forked on
      Linux, spawned on Windows) write their product files; the main process merges the set tables.
    - **tcgcsv:** one prices request per group and UTC day (cached), ≥ 100 ms apart, all fetched by the main process
      before the workers start; User-Agent `mtg-ev-pipeline/0.6`. Offline builds never fetch.
    - **Lean `sets/<set>.json`:** only keys products can contain (as before); rows drop `finish` (in the key), nulls,
      and `converted` unless a market's price was converted. Short integer keys were not needed (see sizes below).
    - The full output is not committed to `main`; the daily job still builds the 14 pilots until the `data` branch
      exists.

## v0.6 platform (Pascal2)
78. **Full output on an orphan `data` branch; main keeps CHK, the pilots and a run summary.**
    - The daily job (12:30 UTC) builds CHK and the 14 pilots into `data/out/` as before, then
      `build_products.py --all` (workers = runner cores) into a temp folder, and force-pushes that folder as ONE
      orphan commit to `data` (`git add` with a temporary index, `commit-tree`, `push --force`). Yesterday's commit
      becomes unreachable and is garbage-collected, so the repo holds one day of full output (~35 MB packed,
      ~150 MB on disk), plus history growth (below).
    - The data branch is the complete pipeline output in one tree: `index.json`, `products/`, `sets/`, `status.json`
      (full: skipped and hidden-market lists), `history/` (every product + CHK) and `chk.json`. History survives
      because each run first extracts `history/` from the current `data` commit, then copies main's
      `data/out/history/` over it (main is authoritative for CHK and the pilots); upserts are per price date.
    - **Why main keeps the pilots instead of the site fetching `data` at build time:** v0.6 shows only the pilots,
      so nothing else is needed; a fetch in the Cloudflare build adds a network dependency and a second source of
      truth for no visible gain. v0.7 (pages for every product) needs the fetch: Cloudflare's clone has `origin`, so
      a prebuild `git fetch --depth=1 origin data` + `git archive` is the cheap route.
    - Main keeps `data/out/status_all.json` (~5 KB: counts, counts by reason, every quarantined product with its
      reasons, timings, peak memory; no skipped/hidden lists, 5 slowest), written by `pipeline/data_branch.py slim`.
      The site's `/status/` page is built from it and it is published at `/data/status_all.json`.
    - `--all` never fails the job (continue-on-error, like the products step); `data` is published only when it
      succeeded, on `main` or on a manual run with `publish_data`. PR runs skip `--all` (tests, CHK and pilots only).
    - The data commit message carries `[CF-Pages-Skip]` so Cloudflare Pages builds no preview of `data` (it has no
      `site/`). The branch has no `.github/`, so no workflow runs on it.
    - **Size:** already minified and lean (77). Measured on the 2026-12-10 run: 154 MB on disk (sets 93, products 42,
      history 6, index 1.8), 35.5 MB as a git pack. No cheap lossless cut was worth a schema change: rounding every
      float with ≥ 5 decimals saves ≤ 2.5% (3.8 MB of digits). The real levers are structural, for v0.7: (a) one
      global card table instead of per-set tables (248k rows → 152k unique keys: sets 93 → ~65 MB), (b) dropping
      fields the site doesn't read (`scryfall_id` 12.5 MB, `cm_guide` 22 MB in set tables), a product decision.
    - **Runner, measured** (manual run 48647818405 on `v0.6-platform`, 2026-12-10; GitHub's public-repo runner has
      4 cores, 16 GB): whole job 4.6 min; `--all` 3.6 min (tcgcsv 33 s, valuing 212 s wall / 693 s CPU, median
      0.111 s, p95 0.475 s, max 4.2 s); system memory in use 0.9 GB before, 2.9 GB peak (the per-process sum of
      4.7 GB in `status.json` double-counts pages shared by fork); publish 15 s. A 2-core runner: ~6-8 min, ~2 GB
      (estimate). Job timeout 45 min.
    - **History growth:** ~490 B per product per day, ~2 MB/day for 4,100 products: ~0.7 GB/year on disk, ~0.15 GB
      packed. Fine for v0.7; revisit (monthly roll-ups) before it passes ~1 GB.
    - **Windows:** `sets/con.json` (Conflux) is a reserved device name: Python on Windows 11 writes and reads it, but
      Git for Windows refuses to index or check it out, so the `data` branch can't be checked out whole on Windows
      (`git archive`/sparse checkout work). CI (Linux) is unaffected. Fix before v0.7 local work on all products
      (e.g. a `_` suffix for reserved names).

79. **v0.7 data layout (Pascal3 WIP, finished by Pascal4): one card table in 256 shards, Windows-safe names.**
    - `cards/<xx>.json` (xx = first two characters of the card key `<uuid>:<finish>`) holds every card any product can
      contain once (152k unique keys instead of 248k per-set rows). `sets/<set>.json` now holds only the sheets and
      decks of that set's products, with card keys into the table. Sharding keeps every file small (largest shard
      109 KB; `sets/sld.json` fell from 7.9 MB to 1.3 MB); Cloudflare Pages' limit is 25 MiB per file, nothing is near it.
    - **Dropped fields:** `scryfall_id` (card links use set + collector number) and `cm_guide` (the price check lives in
      `chk.json`). Confirmed by grep that nothing in `site/` or `pipeline/` reads them from product or set data; the
      only readers are the CHK path (`build_data.py`, `cm_guide.py`, `/cards/`), which has its own file. PM approved.
    - **Windows-safe names:** reserved device names (`con`, `prn`, `aux`, `nul`, `com1-9`, `lpt1-9`, plus the
      superscript digits) get a trailing `_` (`sets/con_.json`) via `pipeline/safe_name.py`; the site applies the same
      rule in `site/src/lib/safename.js` (a test compares both). This fixes the Windows checkout problem noted in 78.
    - **Measured** (`--all --offline`, same cache, 4,112 evaluated): disk 127.9 -> 89.5 MiB (sets 86.1 -> 20.0 plus cards
      23.9; products 38.4 -> 42.1, not investigated; history 1.5 -> 1.7); git pack (throwaway repo, `git gc`)
      34.2 -> 24.2 MiB; largest file 7.9 MiB (`sets/sld.json`) -> 1.8 MiB (`index.json`). Sums of file sizes, not
      blocks. Wall time 691 s on this 8-worker machine.
    - `site/scripts/fetch-data.mjs` fetches the `data` branch (`git fetch --depth=1` + `git archive`) into
      `data/full/`; any failure falls back to the pilots in `data/out/` and exits 0 (`--require` makes it fail).
    - Product pages link "<set> sheets and decks" for now; card-price links are a v0.7 design decision.
    - `/p/` pages checked against the previous build: identical except that link text; rank order, Scryfall links
      (20 per page, 17 for MKM collector as before) and page budgets unchanged.
## v0.7 exact multi-draw sheets (Ada5)
80. **A sheet drawn k > 1 times without duplicates and with unequal weights: exact inclusion probabilities.**
    - **Problem:** 72 valued each card at k × weight ÷ total weight, while the pack (and the Monte Carlo) draws k
      *different* cards: each draw picks a remaining card with chance weight ÷ remaining weight (successive sampling,
      = Efraimidis-Spirakis keys). A=2, B=1, C=1, k=2: 72 gives A 1.0, the truth is 5/6 (A missed only by B,C or C,B);
      k × w ÷ Σw can even exceed 1. Heavy cards are over-counted, light (rarer) ones under-counted.
    - **Scope, measured** (offline `--all`, 2026-12-10 MTGJSON): 230 sheets in 169 boosters, 654 valued products
      (theme rare/mythic sheets drawn 1-2 times, Set Booster wildcards, Collector foil sheets, old commons/uncommons;
      N ≤ 1,195 cards, k ≤ 13, ≤ 14 distinct weights per sheet). Change per product (larger of the two markets):
      < 0.01% 271, 0.01-0.1% 298, 0.1-0.5% 63, ≥ 0.5% 22, max +1.49% (Chronicles packs/boxes/case, Japanese
      Chronicles +1.38%); IKO theme boosters +0.35% to +0.83% (set of 6: +0.50%); 1,113 of 1,308 market values go up.
      Largest absolute: Alpha box case (Cardmarket) −0.93%, 812,554 → 805,002 EUR.
    - **Method (exact):** cards of equal weight are exchangeable, so after j draws the state is how many cards of each
      weight class were drawn; its distribution is propagated draw by draw (a Markov chain, `model.class_draw_means`,
      cached). A card of class g is in a k-card draw with chance E[drawn from g after k] ÷ cards in g; a pack's
      expected copies = Σ over configs P(config) × inclusion(k of that config). Largest case today 1,365 states. No
      approximation: only floating-point rounding (relative ~1e-15, tests match exact fractions to 1e-13). Over
      200,000 states → quarantined (`unsupported`), never approximated (none today).
    - **Unchanged bit-for-bit:** k ≤ 1, equal weights (inclusion k ÷ N is already exact), `allowDuplicates` and
      `fixed` sheets keep the old code path; expected cards per pack are unchanged (inclusions sum to k).
    - **Invariants at compile time:** every inclusion in [0, 1] and summing to k (else `invariant` quarantine).
      Tests: hand-checked cases (5/6, 7/12; [10, 1, 1] where 72 gave 1.67), brute force over all ordered draws with
      exact fractions, the two-draw closed form, the sampler within 4 SE, configs mixing k = 1 and 2.
    - **Effect on the z-check:** IKO theme booster set of 6 was quarantined (z beyond 4); now z +0.97 (EUR), +0.78
      (USD). Chronicles pack: z +3.68 → −0.85. All 654 affected products valued with simulation: 654 ok (UGL
      booster stays `cardcount_mismatch`), max |z| 3.70, none > 4; the few > 3 are seed noise (other seeds: |z| < 3.1).
      Note code `linear_mean` → `successive_draws`.
    - **Speed:** compile +0.6 ms median per affected product (0.8 → 1.4 ms, max 17 ms, cold cache); simulation
      unchanged. Other products don't run the new code.
    - **golden.json (Quinn3, verified independently):** the reference (exact inclusion probabilities by an
      exponential-clock polynomial integral, a different method from the Markov chain above; brute force over ordered
      draws on small cases) and its Monte Carlo (literal redraw-until-new) follow this rule. Engine and golden agree
      to float rounding on all 14 pilots, both markets; the golden test now runs the engine on its default rule
      (`model.SUCCESSIVE_EXACT` stays only to show which pilots the rule changes). Golden changes (EUR / USD): 2X2
      collector +0.015 / +0.019, MH2 collector +0.0012 / +0.0041, MH2 draft +0.0002 / +0.0006, MKM bundle +0.0049 /
      +0.0043, MKM play box +0.0196 / +0.0171, MKM play pack +0.0005 / +0.0005; others unchanged.
81. **v0.7 round R0 (Pascal6): `check.mjs` rewritten to scale, per-type budgets, search index and script.**
    - **Why:** the old check kept every page twice in memory and scanned the file list per link (4+ min, 1.3 GB on 4,112
      pages). New: files listed once into a Set, pages read one at a time, anchors on other pages verified by re-reading
      the few target pages. **Measured** on a real full build (4,112 products from the `--all --offline` output in the new
      layout, 4,118 pages, 12,953 files, 389 MB, Astro 7, this 7.9 GB PC): build 77 s; check **9.7 s, peak 166 MB**.
    - **Budgets enforced (HTML bytes, hard):** home 112 KB (110 + search script; 60 KB in R2), `/p/<id>/` 110, `/sets/*` 90,
      `/s/<set>/*` 30, `/s/sld/*` 90, `/rank/` 30, `/rank/<g>-<mkt>/` 40, `.../all/*` 75, `/movers/*` 30, methodology 70,
      status 50, 404 and other 30; legacy until R1: `/products/` 60, `/cards/` 215. Types that don't exist yet are declared,
      so R1-R4 are checked automatically. **Rows** (average of `<tr>` with `<td>` per page, largest row 2x): single-market
      lists (sets, rank, movers) 230 B, two-market lists (set pages, SLD) 340 B. **Global:** files <= 18,000 (warn 16,000),
      dist <= 500 MB (warn 450), any `/data/` file <= 2 MiB, `search.txt` <= 400 KB. Kept: links and anchors, ids, block in
      `<p>`, tips, one script <= 1 KB, no external resources, fonts, raster images, legal text, switches. Changed: product
      pages must be linked from `/products/` or a set page; the products-index and header-nav checks are gone (R1 replaces
      the page). The final line is a summary per page type plus time and peak memory.
    - **Search (F1):** `/data/search.txt`, built by `src/lib/search.ts`: `path<TAB>name`, sets first (`Name (CODE)`) then
      products, A-Z; 4,461 lines, **332 KB** (budget 400; 4,112 products + 347 sets). Check: every product page has a line,
      every path and anchor exists. Sets point to `/products/#set-<code>` until R1 (one constant, `SET_HREF`).
    - **Script:** `src/lib/pagejs.ts` (a raw string, because Astro doubles backslashes in inline scripts), still one
      `<script>`: tip-closer plus search, **961 B** of 1,024. Fetches the index on the first keystroke only (0 B for a reader
      who never searches), case-insensitive, every word must match, 8 results, Enter opens the first. No JS: the input
      stays `hidden` and an "A-Z list" link shows. Component `components/Search.astro` (prop `azHref`, default
      `/products/`); R1 places it in the header and flips `azHref` to `/sets/`. Not placed on any page in R0.
## v0.7 slot sellable values (Ada6)
82. **`markets.<m>.slots[].sellable_by`: per-part sellable value at each threshold.**
    Same keys ("0","1","2","5") and same rule as the product's `sellable_by` (a card counts at its unit value only if
    that value >= threshold; the engine reuses the same rows of the price tables), restricted to the slot: expected
    copies times counted value, summed over the slot. Invariant (tests): sum over slots equals the product's
    `sellable_by[t]` (rel 1e-6), and slot `sellable_by["0"]` equals `contribution`. Rounded to 6 decimals like its
    neighbours; the "N other slots" roll-up row sums its members. Purpose: explain why a product's sellable value at 5 EUR
    can exceed the sum of its top-10 cards at 5 EUR (many cheap-ish chase cards in a Collector sample pack, each with a
    small chance).
## v0.7 round R1 (Iris4): every product live
83. **Site built from every product; set pages, `/sets/`, search, sitemap; top-10 tables reconcile with the headline.**
    - **Data:** `npm run build` runs `scripts/fetch-data.mjs` first (npm `prebuild`; Cloudflare's command stays
      `npm run build`). `src/lib/datadir.js` uses `data/full/` only when it has `index.json` and `cards/` (layout 79), else
      the pilots in `data/out/`; fetch-data refuses a `data` branch without `cards/` (the old layout) and never touches a
      `data/full/` it did not write (no `.fetched.json`: a hand-made copy or junction). `MTGEV_DATA=out` forces the pilots.
      CHK's `chk.json` and its histories still come from `data/out/` (the methodology's worked example).
    - **Pages:** `/p/<id>/` for every product, with breadcrumb `Sets › set › product` and "Also in <set>": up to 8 other
      products (same group first, then set-page order; none on Secret Lair) and a link to the set (measured +2.4–2.6 KB,
      cap 3). `/s/<code>/` (Windows-safe code, e.g. `/s/con_/`): groups packs / boxes & cases / bundles / decks /
      collections, within a group by Cardmarket sealed price, cheapest first, unpriced last; headline-pack sentence; the
      order is named on the page; held-back products listed with their reasons. Secret Lair: A–Z, 250 a page
      (`/s/sld/`, `/s/sld/2/`…). `/sets/` (Cardmarket) and `/sets/return-usd/`: one row per set, headline pack = play >
      draft > set > the plain (`default`) booster > any other, collector excluded, the first with a sealed price and a
      shown value on that market, ties A–Z; by return, best first; sets with no such pack last, newest first, with their
      product count; the rule is on the page. Market switch on `/sets/` = a pair of links; `/sets/return-eur/` 301 → `/sets/`.
    - **Rows:** "the same row everywhere": name · value · sealed · return + a CSS bar (fill = value ÷ price, tick at the
      price, ends at 2×; `--v`). Two-market rows use `<i class=e|u>`, omit optional `</td>`, write a cell once when both
      markets read the same (n/a, –), and drop cents at ≥ 100: 256–300 B a row (budget 340). Names drop the set name, or
      the words every product of the set starts with, up to the first word saying what it is ("Commander Deck …").
      Values in lists are at bulk threshold 0 (stated); product pages keep the switch.
    - **Removed:** `/products/` (301 → `/sets/`), `/cards/` (301 → `/p/chk-booster-pack/`), the CHK home (pack-price check,
      `chk.json` panels, cm_guide history). Home is an interim page (what the site is, counts, links); R2 rebuilds it.
      Header `mtg-ev · Sets · Methodology` + search (`azHref /sets/`, sets point to `/s/<code>/`).
    - **CSS split:** product-only rules in `styles/panel.css` (product pages), methodology/status rules in `prose.css`;
      dead `/cards/` rules deleted. Inline CSS on list pages 9.4 KB (was 17), which is what keeps a 37-product set page
      under 30 KB.
    - **User report (MKC Deep Clue Sea):** under each top-10 table, per bulk threshold: "Top 10 together", "Of these,
      cards worth ≥ t", "Other cards worth ≥ t: +X" (X = sellable_by[t] − top-10 contributions of cards priced ≥ t;
      hidden when |X| < 0.005; ⓘ: many cards each with a small chance, e.g. showcase rares of a sample pack) and
      "Sellable value" = the headline figure. Multi-part products: each part's total at the chosen threshold in its
      "Where the value is" header row (sum of `slots[].sellable_by[t]`, item 82; when the data lacks it, threshold 0
      only = sum of contributions and "–" above 0, never an estimate) and a total row. MKC on Cardmarket at 5: top 10
      ≥ 5 = 36.97, other cards +3.44, sellable 40.41; deck 36.97 + sample pack 3.44. Methodology: two lines in #top-cards.
    - **check.mjs:** `/products/` and `/cards/` lines gone; product pages must be linked from a set page; set pages:
      market switch with short-class rules and an "Order:" label; `/sets/*`: marked market links and an order label;
      sitemap URLs must be pages and list every product. **Sitemap** `/sitemap.xml`: home, `/sets/`, `/sets/return-usd/`,
      set pages (incl. SLD pages), product pages, methodology, status (~4,470 URLs); robots.txt points to it.
84. **v0.7 R2: list orders, set-page orders, the market home (Iris5).**
    - **`/sets/` orders:** 5 orders × 2 markets = 10 pages, `/sets/<return|value|price|name|newest>-<eur|usd>/`;
      `/sets/` is return-eur (`/sets/return-eur/` stays a 301). Return and value: best/highest first; price: sealed
      price of the headline pack, cheapest first; these three put sets with no priced headline pack last, newest first.
      Name: A–Z (all sets mixed); newest: release date, newest first. Ties A–Z. Each page names its order ("Order: …")
      and shows two rows of links (Sort: 5, Market: 2, the current one marked). The 9 variants carry
      `rel=canonical` to `/sets/` (also `/sets/return-usd/`, which therefore left the sitemap: a sitemap lists canonical
      URLs only). One shared row component `SetRow.astro` (also used on home).
    - **Set-page orders:** only sets with more than 12 products (82 sets in the 4,112-product data, Secret Lair
      excluded: paginated A–Z, its return order goes to the R3 rankings): `/s/<code>/return-eur/`, `/return-usd/`,
      `/name/`, the grouped template sorted within each type (return: best first, products without a return on that
      market last; name: A–Z by the short name). Row of links "Sort within each type" on the default and the variants;
      variants have `rel=canonical` to `/s/<code>/` and a title naming the order. The market switch still works on every
      variant (the order stays the named market's). Smaller sets keep their one labelled order.
    - **Home:** headline per market (CSS switch, `.e`/`.u`): "Today the typical booster pack returns X on <market>: its
      cards are worth Y% of what a sealed pack costs. P of N priced booster packs are worth more than their price."
      X = median return of every booster pack (any subtype, collector included) with status ok, the market shown and a
      sealed price there (exactly the packs whose return their pages show), bulk threshold 0; even count = mean of the
      two middle returns; Y = 100 + X as displayed (so the two numbers always add up); P = return > 0. Boxes, bundles,
      decks excluded. Definition in an ⓘ and in methodology `#typical-booster`. 2026-12-10 data: Cardmarket −29%
      (−28.5%), 122 of 515; TCGplayer −42% (−42.3%), 36 of 364.
      Chart: the existing `Histogram` component, extended with optional linear scale, tick values/format, axis title,
      description and marker lines (product-page output unchanged); 20 bands of 10 points from −100% to +100%, a return
      of +100% or more counted in the last band (said under the chart), lines "Typical" (median) and "Break-even".
      Chart CSS repeated in `styles/home.css` so home does not load `panel.css`.
      **The headline numbers link to the chart (`#packs`)**, the list they summarise exists only as that chart until the
      R3 rankings (`/rank/` packs by return): R3 retargets them. Under the chart: link to all sets by return. Newest
      sets: 6 rows of `SetRow` per market → `/sets/newest-<mkt>/`. "How we value it": 3 bullets + methodology/status
      links. Search box in the page (Base `search={false}` drops the header copy: the box's ids are unique); the box
      reserves its height (CLS). Slots left (comments only): best/worst deals after the chart (R3), movers (R4).
      Measured 26.5 KB (budget 60, was 112).
    - **Counts:** `plural()` in `lib/format.ts`; a product page of a one-product set says "This is the only product of
      <set> on mtg-ev" (was "All 1 products of …"); set-page description singular too.
    - **check.mjs:** home budget 60 KB; home has the market switch with short-class rules, a headline naming "booster
      pack", links to `#packs` and to `/methodology/#typical-booster`; `/sets/*`: Sort row 5 entries and Market row 2,
      one current each, `rel=canonical` to `/sets/` on the 9 variants and none on `/sets/`; all 9 variants exist; set
      pages: a variant `/s/<code>/<return-eur|return-usd|name>/` has `rel=canonical` to its default and its order row
      (4 entries, 1 current); defaults have no canonical; 3 variants per set with an order row; canonical targets exist;
      a same-site `rel=canonical` `<link>` is not "external".

## v0.7 round R3b (Ada7): pack composition
85. **`composition` in every product JSON: what is in the pack, in plain English, generated from the data only.**
    - **Why:** the user asked every product page to explain its pack composition and the set's special rules (MKC: "a
      random Collector Booster Sample Pack"). The site renders this field; no sentence is hand-written per product.
    - **Slots (derived, not named):** a sheet whose draw count is the same in every configuration is a slot of its own;
      sheets that trade places between configurations (CHK: a foil replaces a common) form the smallest group whose
      combined draw count is constant, and the group's `odds` list the alternative mixes with their probabilities from
      the configuration weights (CHK commons: 11 commons 84.3%, 10 + 1 foil 15.7% = 53,900 / 343,000). Always sums to 1.
    - **Words only when the data proves them:** rarity from the cards' rarity (a slot that mixes rarities also gives the
      expected cards of each rarity per pack, e.g. M10 rare/mythic slot: mythic 1 in 8), foil / etched foil from the
      finish the engine already assigns to the sheet's cards (DECISIONS 69), "from The List and Special Guests" from the
      cards' set codes, deck size and "includes its display commander" from the deck boards. `foil` = chance of at
      least one foil/etched card, given only when 0 < p < 1. Two slots with the same words are told apart by "(from a
      pool of N)".
    - **Deliberately vague:** the world index keeps no frame effects, border or promo types, so "showcase", "extended
      art", "basic land", "token slot" are never claimed (sheet names are listed in `sheets`, not used as claims). A
      The List card appears as "a card of any rarity from The List and Special Guests" replacing one common, as MTGJSON
      models it (1 in 8 MKM play packs here; DECISIONS 77 for the Set Booster 25% case). More than 14 sheets that vary
      between configurations, or more than 16 configurations: Jumpstart-like ("one of 121 set packs of 20 cards, each
      equally likely") or "N cards on average (the slots vary too much to list)". Colour balancing is noted, not modelled.
    - **Composite products:** one part per contents item with its count and cards ("36 x Play Booster Pack (14 cards
      each)", "a 101-card deck: Deep Clue Sea (includes its display commander)", "1 random Collector Booster Sample Pack
      (2 cards)", "a foil card: Axebane Ferox"); nested sealed products list their own parts (depth 2); the pack's slots
      are given once in `packs` (at most two distinct packs).
    - **Size:** pilots 78-1,290 B of JSON (cap 1,500; a larger composition is left out, never truncated). It never
      affects a value: it is built after the cards-per-pack invariant and wrapped so that an error leaves it out.
    - **Tests** (`pipeline/tests/test_composition.py`): invariants on all 14 pilots (items sum to expected cards, parts
      sum to the product's, odds in [0, 1] and sum to 1, rarity sums to the slot), hand-computed CHK / MKM play odds,
      slot grouping, the Jumpstart and too-irregular fallbacks, the size cap, and text snapshots for all pilots.    - **Full set, offline (3 workers, 593 s, peak 3.4 GB, written to a temp dir only):** 4,073 of 4,097 ok products have a
      composition (24 left out as over 1,500 B: Collector/Set boosters with very many sheets); JSON size median 451 B, p90
      1,102, p99 1,452, max 1,498. A composite over the cap degrades step by step (drop `packs`, collapse nested parts, fold
      the tail into "N more kinds of contents") before it is left out. Invariants (items/parts sum to expected cards, odds
      in [0, 1] summing to 1) checked on all 4,073. Committed outputs: the 14 pilots only (composition added, no value moved).

## v0.7 round R3 (Iris6): rankings
86. **Rankings `/rank/`, the product-page rank line, home best/worst booster deals; template indentation dropped.**
    - **Eligibility (PM ruling 2, extended):** a product is ranked on a market when it passed its checks, the market is
      shown, the market has its own sealed price (never converted), and **both that price and the value are ≥ 1** (EUR on
      Cardmarket, USD on TCGplayer). The price floor is Iris6's addition for PM review: without it a 0.02 sealed price
      ranked first (Alpha Starter Deck, Cardmarket: €0.02 vs €9,976 value, "+49,881,124%"; Kamigawa Welcome Booster
      €0.02, +13,050%). Each ranking page states the rule and the count not ranked, by reason (no sealed price, market
      not shown, price under 1, value under 1, held back). Values at bulk threshold 0.
    - **Groups:** as set pages (`GROUPS` in lib/sets.ts): packs, boxes & cases, bundles, decks, collections.
    - **Ranks and ties:** standard competition ranking on the figure as shown (return to 0.1 point, money to the cent):
      ties share a rank, the next is skipped (1, 2, 2, 4), tied products listed A–Z. Rankings show the return with one
      decimal so the order is visible. "Chance" = `share_worth_more` (P(value ≥ sealed price), every card) for products
      with a simulation on that market; products with fixed contents read "fixed".
    - **Pages:** `/rank/` hub (best 3 and worst 3 of each group, both markets in the HTML, CSS market switch);
      `/rank/<group>-<eur|usd>/` best 50 + worst 50 (worst first; one table when ≤ 100), column ⓘ on the first table;
      full lists `/rank/<g>-<mkt>/all/[<n>/]` (return), `/all/value/[<n>/]`, `/all/price/[<n>/]`, 250 rows a page, each
      naming its order with Group (5), Market (2), Sort (3) and Page link rows. Value/price lists carry `rel=canonical`
      to `/all/`; the hub, group pages and return lists are defaults (each market is its own list) and are in the
      sitemap. Rows: one compact string (lib/rank.ts `rowHtml`), id `n<position>` on return lists only.
    - **Product pages:** rank line under the switches, per market (`.e`/`.u`): "12th best return of 511 booster packs on
      Cardmarket → full list" (lower half: "16th worst", counted from the bottom the same way; "Joint" when tied; "The
      only … ranked" when alone), linking to the exact page and row `#n<pos>`. Not ranked: one plain line with the
      reason and a link to the group ranking; held-back products: one line without market classes.
    - **Bytes:** an Astro integration (`astro.config.mjs`, `astro:build:done`) turns every whitespace run containing a line
      break into one line break, outside `<script>` (no `<pre>`/`white-space:pre` on the site): rendering is identical,
      the template indentation goes. Largest product page 107.5 → see the R3 numbers below; compressHTML stays off.
    - **Home:** the headline numbers link to `/rank/packs-<mkt>/` (the typical return) and `/rank/packs-<mkt>/all/`
      (P of N); "Best and worst booster deals today": best 5 and worst 5 per market from the packs ranking, with the
      count ranked against the headline's priced packs (the floors can drop a few) and links to the ranking and `/rank/`.
    - **Header:** `Sets  Rankings  Methodology`. **Methodology `#rankings`:** eligibility, ties, chance worth more.
    - **check.mjs:** every page's header nav is Sets, Rankings, Methodology; home headline links to both packs rankings
      (replaces `#packs`); hub: market switch, no canonical, link to `#rankings`; group and full-list pages: URL shape,
      eligibility sentence with the count not ranked, "Order:", `#rankings` link, Group 5/Market 2 (+ Sort 3) rows with
      one current, canonical rule; all 40 first pages exist; product pages: a rank line per market (or one plain line)
      linking into `/rank/` (row anchors verified with the cross-page anchors).

## v0.7 (Ada8): sealed-price sanity gate; composition words
87. **A market's sealed price that is clearly not a real price is not used: kept with a reason, no return from it.**
    - **Why (trust first):** Cardmarket gave €0.02 for the Alpha Starter Deck (€9,976 of cards: "+49,881,124%") and the
      Kamigawa Welcome Booster (+13,050%). These showed on product pages and fed the home median; the rankings' price
      floor (DECISIONS 86) hid them only there. The gate now sits in the pipeline, so every consumer gets the same rule.
    - **Rules** (`pipeline/products/price_sanity.py`, per market, in order; thresholds from the distribution of the full
      offline output, not taste):
      1. `price_under_1`: price < 1 (EUR / USD). Every hit is a Cardmarket trend of exactly €0.02 (Cardmarket's lowest
         possible price); the next lowest sealed price on either market is 1.47 (TCGplayer: none under 2). Any floor
         between 0.03 and 1.47 catches the same products; 1 matches the rankings' floor.
      2. `price_far_below_value`: the cards inside are worth ≥ 10 × the price. A product that cheap would be bought and
         opened, so the price is stale or mislisted (most hits have no current Cardmarket offer: `low` is empty).
         log10(value / price) has median −0.05 (Cardmarket), −0.02 (TCGplayer) and robust SD (1.4826 × MAD) 0.22 on Cardmarket, 0.20 on TCGplayer: 10x
         is 4.7 and 5.1 SDs above the median. TCGplayer's largest ratio is 3.8. The other direction (price far above
         the cards) is the normal collector premium of old sealed product and is not a rule.
      3. `markets_disagree`: both prices passed 1-2, but Cardmarket × the day's ECB rate and TCGplayer are more than 10x
         apart. We can't tell which is right, so **neither** is used (no tie-break by value: that would pull returns
         towards 0). The ratio's median is 0.83, robust SD 0.12 dex, 99.8% of products within 0.2-2.6; today one product
         is over 10x (28x), the next is 6.5x. Prices that failed 1-2 are not cross-checked.
    - **Output:** `markets.<m>.pack_price` = null and `markets.<m>.pack_price_not_used` = the price's fields plus `code`
      and a plain-English `message` ("not used: …"), no return / share worth more. Card value, sellable values and the
      simulation are unchanged. `index.json` rows add `price_not_used: <code>`; `status.json` counts them by code and
      lists them; history keeps only used prices. The site gets the safe default (no sealed price) until it renders
      the reason (docs/product-schema.md).
    - **Hits (full offline run, 3 workers, 600 s, peak 3.5 GB, temp dir only; 4,097 ok products, 2,696 Cardmarket and
      2,601 TCGplayer sealed prices):** 25 prices of 24 products: `price_under_1` 19 (all Cardmarket €0.02: Alpha and
      Unlimited Starter Decks, 8 Intro Pack displays, 7 Spanish PS11 theme decks, M14 Booster Battle Pack, NEO Welcome
      Booster), `price_far_below_value` 4 (Cardmarket: Alpha booster box €1,000 vs €134,167 of cards, RTR Booster
      Battle Pack display €10 vs €140, Tempest theme deck display €40 vs €530, DKA Intro Pack display €10 vs €126),
      `markets_disagree` 2 (KTK Intro Packs set of 5: €9.99 vs $299.99, both markets). TCGplayer loses no price to
      rules 1-2. Every hit is an old or odd product; no current booster is touched. Invariant: 0 violations on 4,097.
      Compositions on the full run: 4,071 (was 4,073; 2 more Collector boosters exceed 1,500 B with the longer words),
      767 products say "basic land", 277 give a share "of these from".
    - **Tests** (`pipeline/tests/test_price_sanity.py`): each rule and its
      boundary, the cross-check skipped after a floor failure, the engine keeps the value and drops the return, the
      index row, and an invariant over the written output: a market has `pack_price_not_used` iff the rules (re-run on
      its raw prices) reject it, and no published `pack_price` / return comes from a failing price.
    - **Composition words (Quinn4's notes):** a slot whose cards all have supertype "Basic" and type "Land" says "1 basic
      land" / "1 foil basic land" (was "1 common card"); world cards carry `basicLand` (index format 2; Quinn's fixture
      gained `supertypes`/`types`, `build_fixtures.py` keeps them). A slot partly from another set gives that share by
      draw weight: "(1 in 33 of these from Kaladesh Inventions)" (was "(some from …)"). The colour-balance sentence
      left `composition`: it repeated the product note `balance_colors` (PM). Quinn's reference test changed only in its
      word matching: "basic land" iff every sheet card is a basic land (raw fixture types), the share checked against
      its own expected copies within the rounding shown, and the colour note checked in the product notes instead.

## v0.7 round R3b (Iris7): composition on the product pages
88. **The `composition` field (DECISIONS 85) rendered near the top of every `/p/<id>/` page; contents list as fallback.**
    - **Source:** only the field (`site/src/lib/composition.ts` → one HTML string); no text is written per product. The
      site adds layout and odds in words only: a mix's chance as the pipeline's `odds_phrase` + "packs" ("1 in 8
      packs", "88% of packs"); a one-card slot's rarity mix as a percentage from 10% up and "1 in N packs" below, so a
      list reads evenly ("common 17%, uncommon 51%, rare 30%, mythic 1 in 46 packs"); a larger slot's rarity as the
      expected cards per pack ("on average 0.98 common, 1.02 uncommon"); "At least one foil card in …" from `foil`;
      `notes` verbatim. Leading "N x " becomes "N × "; a part with 0 cards keeps the old list's "(not a card, valued
      at 0)".
    - **Layout:** packs: "What's in the pack", "15 cards per pack:", one line per slot, alternative mixes as a sub-list
      with their odds. Composites (and fixed products): "What's inside", "157 cards in total:", one line per part;
      a part that is a pack is a native `<details>` (closed) opening onto that pack's slots; nested parts nest. It takes
      the place of the old "What's inside" list in the `.about` grid, beside Caveats; ⓘ → new methodology section
      `#composition` ("What's in a pack: slots and odds"; also added `#composition` and the missing `#rankings` to the TOC).
    - **Fallback:** no `composition` (24 over the cap, quarantined, data built before DECISIONS 85): the old contents
      list for non-packs, nothing for packs, as before. Never a guess.
    - **check.mjs:** a product page renders the block if and only if its `/data/products/<id>.json` has a non-empty
      `composition` (items or parts), and the block links to `#composition`; the summary counts the blocks.
    - **Bytes:** pilots (all 14 have the field): block 757-1,713 B, p50 1,409 B; packs gain the whole block, composites
      the block minus the old list (MKC deck +648 B, MKM bundle +1,003, SLD Sol Ring +232). Product max (pilots) 83.7 KB.
      Full 4,112-product build without the field: 0 blocks, product max 91.8/110 KB (DGM Prerelease Guild Kit, a
      composite whose 1,040 B list the block would replace); with the field the expected worst case is ~93 KB (a
      1,500 B composition renders to ~2.2 KB), under the 100 KB target. No JS; light/dark use existing colours.
    - Class names `pc`, `pc-l`, `pc-d`, `pc-n` (`.cmp*` is taken by the price/value comparison bars).

## v0.7 measurement (Pascal7)
89. **v0.7 baseline, main @bd49578, full 4,112-product data (data without the `composition` field), no site change.**
    - **Build:** 4,811 pages, 13,648 files, 403 MB on disk (check counts 393 MB), `astro build` 183 s (ran alongside
      other work), `npm run check` 11.5 s, peak 187 MB. Proposal §10 estimated ~13,350 files and ~325 MB: files +2%,
      size +24% (product pages avg larger than the 55 KB guess, hence the max of 91.8 KB; the `/data/` files are as estimated).
    - **Largest page per type vs budget (KB):** product 91.8/110 (DGM Prerelease Guild Kit), rankall 70.3/75, rank 37.0/40,
      rankhub 29.3/30, set 26.6/30, sld 85.3/90, sets 71.1/90, home 31.6/60, methodology 51.0/70, status 18.7/50,
      404 12.7/30. Inline JS: 961 B on every page (one `<script>`; budget 1,024). search.txt 328 KB.
    - **Lighthouse 13 (mobile, default throttling, local static server, headless Chrome), P/A/BP/SEO, CLS:**
      `/` 100/100/100/100, 0.000; `/sets/` 100/100/100/100; `/s/mkm/` 100; `/s/sld/` 100; `/p/mkm-play-booster-pack/` 99;
      largest product page (DGM Prerelease Guild Kit) 96 (TBT 227 ms is the cost of the 92 KB DOM); `/rank/` 100;
      `/rank/packs-eur/all/` 99; `/methodology/` 100. A11y, BP, SEO 100 and CLS 0.000 everywhere. No budget missed, no
      exception used. LCP 0.9 to 1.3 s.
    - **Caveat:** the full data has no `composition`, so product pages carry no block yet (expected +~1.5 KB on a
      composite, worst case ~93 KB). Re-measure the product pages once the pipeline publishes the field.

## v0.7 (Iris8): showing sealed prices that were not used
90. **A sealed price that was not used (DECISIONS 87) is shown with its reason, never as "no price".**
    - **Product page:** where it said "No sealed price on <market> today", it now says "Cardmarket lists ~~€0.02~~
      (trend, 11 Dec 2026), not used: <the pipeline's own message>. So the return isn't shown; the value of the cards
      is." with an ⓘ linking to the new methodology section `#price-sanity`, which states the three rules and their
      thresholds exactly as 87 does. No return, no chance, nothing derived from that price.
    - **Lists:** a product with a not-used price counts as unpriced on set pages, `/sets/` and rankings. Set rows show
      "–" with a `title="price not used"` on that market's cell (+~25 B on the few rows affected, none otherwise).
      Rankings' "not ranked" sentence counts them apart ("N with a sealed price not used (clearly not a real price)")
      and "why not" says the same; the set-page legend points to the section.
    - **/status/:** a table of prices not used (product, market, price, reason in words) from `prices_not_used`;
      `status_all.json` now keeps that list (`pipeline/data_branch.py` KEEP). Absent key or empty list: nothing shown.
    - **Without the fields** (until the next daily run) every page is as before.
    - **Test:** `site/scripts/test-price-not-used.mjs`, run by `npm run check`: builds the site from a temp copy of the
      pilot data (env `MTGEV_OUT`) in which one pilot price is marked not used, and checks the product page, set row,
      methodology anchor and status table.

91. **Daily workflow: publish the `data` branch first, push main last.**
    - **Why:** Cloudflare Pages builds on every push to main and fetches `data` during that build (78, 83). With main
      pushed first, the build got yesterday's data (on the day of the layout change: no usable data, so pilots) and the
      site stayed a day behind. Pushes to `data` carry [CF-Pages-Skip] and build nothing, so the order is free to change.
    - **Order:** ... Build all products -> Show changes -> **Publish to the data branch** -> **Commit and push to main**.
    - **Always a main commit when data was published:** the publish step outputs the data commit sha, and the main step
      writes it to `data/out/data_sha.txt`. It differs every day, so main changes even when the CHK/pilot output did not
      and the site is rebuilt. It also records which data a given site build used (trust first), at 41 bytes. The site
      does not read it.
    - **--all failed:** no data is published, `data_sha.txt` is left as it was, main is committed as before (CHK and
      pilots); the build then falls back as it did. The main step runs under `!cancelled()`, so a failed publish
      (push error) does not stop main either.
    - **Pull requests** never push (both steps are guarded by `event_name != 'pull_request'`; main also by the ref).

## v0.8 direction (PM3 review with the user, 2026-12-11)
92. **Speed rule replaces the strict budgets of 62** (user: "I still want efficiency, not an unreasonable limitation").
    - **Goals, measured once per version:** Lighthouse mobile ≥ 90 (95 preferred), A11y/BP/SEO 100, CLS ≤ 0.02, no
      third-party requests (privacy and trust).
    - **Dropped as hard rules:** ≤ 1 KB inline JS, one `<script>` per page, fixed HTML budgets per page type.
      JavaScript is allowed where it clearly helps the reader, loaded after the page is visible (numbers render
      without it). `check.mjs` keeps its correctness checks (anchors, ⓘ links, legal text, no external resources)
      and replaces the size budgets with one loose guard: flag a page type whose largest page doubles.
    - **Why:** the 1 KB cap forced "one pre-built page per sort order" (v0.7 proposal), which produced `/sets/` ×10
      orders, 246 set-order pages and `/rank/`: noisy navigation that the user rejected. 62's other rules stay.
93. **Site structure for v0.8** (user feedback 2026-12-11: no landing page; Sets and Rankings duplicate each other).
    - `/` is a landing page: what mtg-ev is in one sentence, search, a few deals of the day per product type, links
      into All products.
    - **`/products/`** is the one list: type tabs at the top with counts (Packs · Boxes · Bundles · Decks ·
      Collections · All) so the reader picks a type before scrolling; search (sets and products); market switch;
      sort by return / value / price / name / newest; every list states its order.
    - `/p/<id>/` unchanged. `/s/<set>/` kept as one plain list (no sort variants), reached by search and breadcrumbs.
    - Removed, with 301 redirects to `/products/`: `/sets/` and its sort pages, set sort variants, `/rank/…`.
    - First a sketch on a branch preview for the user's OK, then the build.
94. **Team and process** (PM3): one site agent owns design and speed (Iris and Pascal merged); a cheap "Reader"
    agent with no project context tries each preview with task scripts and reports friction before anything ships;
    Ada and Quinn on call for data. No incarnation numbers, roster or per-agent hand-over notes. "Done" means
    visible and checked on the live site; when a change needs fresh data, trigger `daily.yml` by hand.
96. **Sample data for previews and test builds** (user, 2026-12-11: "keep a low number of products to make testing
    lightweight"). `site/scripts/fetch-data.mjs` keeps ~220 products (sets CHK MKM MKC BLB BLC DDT DD1 EVG MH2 2X2 KLD
    M10 JMP ONS FDN DSK FRA LEA, every held-back product, every product with a sealed price not used) and writes the
    full index beside it as `index.full.json`. On by default on Cloudflare preview builds (`CF_PAGES_BRANCH` ≠ main);
    `MTGEV_SAMPLE=1` / `0` forces it locally. main always builds every product. Measured: build 19 s and 333 pages
    (full: ~3 min, 4,812 pages); `npm run check` passes. Before merging a site round, one full-data build
    (`MTGEV_SAMPLE=0`) catches size or scale problems.


## v0.8 (Ada): implausible returns from stale or mismapped sealed prices
97. **Two more sanity rules (87): `no_offers` and `price_below_parts`.**
    - **Why (user report 2026-12-11):** 15 Cardmarket and 7 TCGplayer sealed prices gave returns above +200%, e.g.
      DDT Goblins Deck €3.01 vs €27.89 of cards (+827%), DDJ Display €79.95 vs €326.70 (+309%).
    - **Causes found** (data branch of 2026-12-11; Cardmarket `avg` from the cached guide of 12-09, the other fields
      match): the user's hypothesis "no available offers" holds for 5 of the 15 Cardmarket cases (DDT Goblins and
      Merfolk Decks, Game Night, Salvat Hechiceros, PS11 Orejas de los Elfos): the guide gives `low` = null and
      `avg` = null, only an old `trend`. 34 of 2,674 Cardmarket sealed prices look like that (1.3%), but they hold a
      third of the returns over +200%; their median return is +23% (−11% for products with offers). Cardmarket's
      `avg1`/`avg7`/`avg30` are null for every sealed product, so they tell nothing. 4 more (DDJ, DDN, ROE and WWK
      displays) are a container priced like a fraction of its parts (DDJ: 6 Duel Decks at €34.15 = €204.90 vs
      €79.95; DDN's lowest offer €24.99 is one deck pair listed as the display; ROE: €48 vs €356 of Intro Packs and
      a lowest offer of €399.99). The hypothesis does not apply on TCGplayer: every TCGplayer price has a `lowPrice`.
      MTGJSON's ids were not wrong in any example: the prices belong to the right Cardmarket product, they are stale.
    - **`no_offers`** (Cardmarket only, after rules 1-2 of 87, before `markets_disagree`): the guide has no `low` and no
      `avg` for the product. Message: "nobody offers it on Cardmarket today and Cardmarket's price guide gives no
      average price for it, only a price trend (€x); with nothing on sale that trend is an old figure, not a price you
      can buy at". Only when both fields are known (a missing key = unknown, no verdict). `pack_price` now carries
      `avg` so the rule can be re-checked from the output. A price failing it is not cross-checked: KTK Intro Packs
      (Set of 5) Cardmarket €9.99 now fails `no_offers` and TCGplayer's $299.99 (return −69%) is used again.
    - **`price_below_parts`** (after all products, `price_sanity.check_parts`, applied by
      `build_products.apply_parts_rule`): the product contains other sealed products (MTGJSON `contents.sealed`, now
      written as `parts`), every part has a price on that market that passed the per-product rules, and the price is
      under **half** of what the parts cost together **and** under the cards' value. Two independent signs that it is
      underpriced: anyone could buy it and sell the parts (or open it) for at least twice the money. The parts are a
      lower bound (a container may hold more). Container / parts: median 1.01 (Cardmarket, 1,128 containers), 0.99
      (TCGplayer, 1,030); under 0.5 and under value: 26 and 1 before `no_offers`. The "under its value" condition
      protects a container whose *parts* are the wrong prices (RNA Collector Booster Box €720 vs 12 packs at €374
      each: return −83%, kept). One pass: a verdict never feeds another container's check.
    - **Evaluated, not adopted:** a part priced far below its share of its parent (DDT decks at 0.19-0.26 of their
      share, next 0.33 on TCGplayer for a real MKM booster in a tin): adds nothing beyond `no_offers` today. A return
      cap for "widely sold" products: we have no sales counts. Trend far below the lowest offer (`low` ≥ 3 x trend: 28
      products): mostly old, thinly traded products with one high listing; not a clear error.
    - **Counts on today's data (offline, applied to the data branch output):** `no_offers` 35 Cardmarket prices (34
      new, 1 was `markets_disagree`), `price_below_parts` 22 (21 Cardmarket: 17 old displays of theme decks, Intro
      Packs, Duel Decks or Battle Packs, 3 Intro Packs sets of 5, the MID Theme Booster box; 1 TCGplayer: VOW Theme
      Booster box $69.54 vs 12 packs $258.54, lowest listing $225). Returns above +200%: Cardmarket 15 → 6,
      TCGplayer 7 → 7.
    - **Kept (above +200%), with the reason:** Salvat Ratas Hambrientas €2.90 / Elfos €8.65 (offers at €4.95 / €26:
      real prices; the value is the doubt, ~half of it Salvat basic lands at ~€1 each); PTC 1996 Baxter €69.40 (offers
      €199.99, avg €149.99); HOB Welcome Decks red and green €16.40 / €15.16 (offers at €16-18, avg €17); SLD Slay the Day €30.17
      (offer €30). TCGplayer: FDN Starter Collection Case $254 and MSH Beginner Box Case $42 are 0.80 and 0.77 of their
      singles, whose own returns are +196% / +151%: the value comes from many $1-5 cards (sum of singles), not a price
      error; Hatsune Miku Japanese SLDs (3), GS1 Jiang Yanggu & Mu Yanling: listed at about that price; GPT Izzet
      Gizmometry $3 (low $3, mid $20): one cheap listing, suspicious but no rule can tell it from a real deal.
    - **Site:** no change needed for the product pages (the message is shown, 90); the methodology section lists five
      rules and `/status/` names the two new codes.
    - **Tests** (`pipeline/tests/test_price_sanity.py`): each rule's boundary and the unknown-field cases, the
      cross-check skipped after `no_offers`, `apply_parts_rule` on written files (product, index row, history,
      not-used list), parts from MTGJSON contents; the output invariant now re-applies every rule (`check_docs`).

95. **v0.8 navigation sketch (Builder, branch `v08-sketch`, preview only; nothing removed yet).**
    - **Nav:** `mtg-ev  Products  Methodology`; Status moved to the footer ("Pipeline status"). /sets/, /rank/ and set
      sort pages still exist (unlinked from the nav) until the user's OK. The old `/products/ -> /sets/` redirects are gone.
    - **`/`:** one sentence on what mtg-ev is, search, market switch, the typical-booster figure with its ⓘ (links now to
      the packs list), one tile per product type with its count and its best 3 returns today under the rankings' rule
      (lib/rank.ts: sealed price and value ≥ 1), each linking to `/products/?type=…`. Histogram, worst 5 and newest sets dropped.
    - **`/products/`:** type tabs with counts (Packs · Boxes · Bundles · Decks · Collections · All, the groups of
      lib/sets.ts), market, sort (return / value / price / name / newest) plus "Reverse order", filter (words matched in
      product name, set name, set code; tab counts follow the filter), and a sentence stating type, market, order and
      counts. Return order ranks only under the rankings' rule; products without the sorted figure follow, A–Z, and the
      sentence says how many and why. 100 rows, then "Show 100 more". URL `?type=&sort=&rev=&mkt=&q=` holds the view.
    - **Implementation:** first view (packs by return, both markets, CSS switch) rendered at build (lib/plist.ts), so it
      works without JS. `public/products.js` (8.1 KB, deferred, same origin) fetches `/data/list.json` (544 KB, one row per
      product: id, name, set, group, [value, price (0 = not used), return] per market, held flag) only on the first change
      or when the URL asks for a view, so the default view loads no data.
    - **check.mjs:** query strings ignored in link checks; one allow-listed external deferred script (`/products.js` on
      `/products/`, ≤ 12 KB); `/data/list.json` ≤ 1 MiB with one well-formed row per product page; new page type
      `products` (loose 120 KB guard); /products/ tabs, sort links, sentence and rows checked; nav and footer status link
      checked; home links to the packs list and each type's list. Correctness checks unchanged.
    - **Measured once (local, full data):** Lighthouse mobile `/` 95/96→fixed contrast/100/100, `/products/` 98/100/100/100,
      CLS 0.000 both. Pages: home 25.4 KB, /products/ 59.0 KB.
104. **A sealed price needs a liquid market (`illiquid`, replaces `no_offers` of 97).**
    - **Why (user, 2026-12-11):** "We have to create a rule for a liquid market, when the cheapest listing is
      comparable with the price trend." Example: LEA Alpha Booster Pack on Cardmarket, trend €2,500, cheapest offer
      €44,000, published return +49%.
    - **Fields.** Cardmarket price guide `low`: the lowest current offer for the product (the API 2.0 docs that defined
      it, "lowest price available", over all conditions, are gone (HTTP 410), so this is from memory and from the data,
      not re-confirmed). The guide has no language or condition split for sealed products, so `low` can be a listing
      in another language. `avg` is *not* an average of current offers: it is below `low` for 432 of 2,430 sealed
      products, so it is a sale-based average and says nothing about what is on sale today. TCGplayer via tcgcsv:
      `lowPrice` is "the closest approximation TCGplayer offers for the lowest price listing" (tcgcsv FAQ); tcgcsv
      updates daily from TCGplayer's API; whether it includes shipping is not documented. `marketPrice` (what we use)
      is sale-based; `midPrice`/`highPrice`/`directLowPrice` are not used. Every TCGplayer price we use has a
      `lowPrice`.
    - **Distribution** (data branch of 2026-12-11; cheapest offer ÷ price used): Cardmarket n = 2,572 with a `low`,
      median 0.87, robust SD 0.104 (log10); quantiles 1% 0.33, 5% 0.50, 95% 1.67, 99% 3.48. TCGplayer n = 2,604,
      median 0.97, robust SD 0.046; 1% 0.58, 99% 2.17. Outside [1/2, 2]: Cardmarket 88 above / 124 below, TCGplayer
      31 / 9; outside [1/3, 3]: 36 / 26 and 10 / 3. Cardmarket has 126 prices with no `low` at all (49 also without
      `avg`).
    - **Band: above only, 3×.** 3× is 5.1 robust SDs above the Cardmarket median (10.7 on TCGplayer), in line with the
      4.7-5.1 of the 10× value rule (87). 2× (3.5 SDs) would remove 3.3% of Cardmarket prices, mostly old decks and
      displays where one seller asks 2-3× and the trend and `avg` agree: thin, but not clearly unbuyable. **Below is
      not a rule:** a cheapest offer far under the price means you can buy at or under it; those offers are mostly
      another language or part of the product (ICE Starter Deck Display trend €1,375, `avg` €1,250, low €35; MH1, IKO
      Collector, SOI, DTK booster boxes at 0.30× with `avg` ≈ trend). A subset (M11/M12 six-card packs, RNA "collector
      booster pack", 10E booster pack, ATH: `avg` ≈ `low` ≪ trend) looks like a stale-high trend; that makes the
      return too low, not too high. Evaluated, not adopted; a candidate if a reader questions one.
    - **No offer at all** (`low` null) fails too, now with or without an `avg` (97 required both null): by the user's
      ruling a liquid market needs a current offer. Adds 77 Cardmarket prices (median return −24%, none above +200%,
      highest WC01 Jan Tomcani deck +174% with `avg` €100 ≈ trend; NCC minimal-packaging decks with `avg` = trend: sold
      recently at that price but nothing on sale today).
    - **Rule** (`price_sanity.check`, after `price_far_below_value`, before `markets_disagree`, both markets, only when
      the `low` key is known): `low` null, or `low` > `MAX_LOW_PER_PRICE` (3) × price. Messages: "nobody offers it on
      Cardmarket today, so its price trend (€x) is not a price you can buy at: there is no liquid market for it" and
      "the cheapest offer on Cardmarket today is €44,000.00, more than 3× its price trend of €2,500.00 (17.6×); nobody
      sells it at about that price, so there is no liquid market at that price" (TCGplayer: "market price"). A price
      failing it is not cross-checked with the other market. Index rows carry `price_not_used: "illiquid"`.
    - **Counts (offline, the gate re-applied to the data branch of 2026-12-11):** Cardmarket 139 `illiquid`: 34 were
      `no_offers`, 8 were `price_below_parts` (their low is also > 3×), 97 new (77 no offer, 20 offer > 3×: 14 with a
      return ≤ 0, 5 above 0, 1 above +200%). TCGplayer 10: 9 new (7 with a return ≤ 0) + VOW Theme Booster Box (was
      `price_below_parts`). Returns above +200%: Cardmarket 6 → 5 (Salvat Elfos €8.65, cheapest offer €26), TCGplayer 7.
    - **Top by ratio (new removals):** Cardmarket LEA Alpha Booster Pack 17.6× (€2,500 / €44,000), ZEN Fat Pack 10.3×,
      MMQ Fat Pack 7.1×, PS11 Alas de Luz 6.3×, LEB Beta Starter Deck 5.1× (€7,500 / €38,000), 8ED Theme Deck Display
      4.9×, AFR Welcome Booster 4.9×, DGM Six-Card Booster 4.7×; TCGplayer ONE Draft Booster Box Case 9.0× ($1,328 /
      $12,000), TMP Theme Deck The Swarm 6.3×.
    - **Doubtful removals:** prices with `avg` ≈ the trend but the cheapest offer > 3× (DGM Six-Card Booster €75 / avg
      €75 / low €349; BFZ Intro Packs set of 5 €64.84 / €64.90 / €199.99; ONS Theme Deck Display €222 / €200 / €999):
      sold at about the trend once, nothing on sale near it today. Removed by the user's rule; the return is withheld,
      not changed. TCGplayer NEO Collector Booster Box Case $3,800 vs lowest $14,000 (3.7×): the boxes trade, but
      sealed cases are listed thinly; same verdict.
    - **Site:** product pages show the message as is (90); methodology #price-sanity rule 3 rewritten (the 3× is
      literal there and on /status/, with a comment naming the constant); /status/ names `illiquid` (keeps
      `no_offers` until the next daily run replaces it).
    - **Tests:** both cases, the 3× boundary, below-price offers allowed, unknown `low`, both markets, precedence
      over `markets_disagree`, the engine and the index row (`price_not_used: "illiquid"`).

105–106. **v0.8 round 2: warning for sealed prices not used, and the "usable sealed price" filter (Builder, `v08-build`).**
    - Rulings in DECISIONS 105 and 106. Code: `site/src/lib/nu.ts` (labels and one-line reasons; mirrored in
      `public/products.js`), `ProductRow.astro` / `plist.ts rowHtml` (badge in the price cell), `p/[id].astro` (box),
      `site.css` (`--nu`, `--nu-bg`, `--nu-line`; `.nub`, `.nubox`). `list.json` price slot: number, null, or the code.
    - Colours (WCAG contrast): light text #7a4100 on #fdf1d3 7.2:1, border #b07a12 3.3:1; dark #f6c35b on #2e2410
      9.4:1, border #a87a1c 4.9:1 on the page.
    - Landing tiles: `ranks()` now also requires `!f.nu` (it already required a price ≥ 1, which a price not used never
      has); `check.mjs` fails a tile that lists a product whose price on that market is not used (via list.json).
    - check.mjs: every badge has ⚠ + label, a reason and the #price-sanity link; each product page with a price not
      used has its box above the market panels (and none otherwise); list.json codes are known and carry no return.
    - **Measured once (full data, local, Lighthouse mobile, P/A/BP/SEO, CLS):** `/` 100/100/100/100 0.000;
      `/products/` 99/100/100/100 0.000; `/p/lea-alpha-booster-pack/` 100/100/100/100 0.000; `/s/lea/`
      100/100/100/100 0.000. Sizes: home 53.4 KB, /products/ 63.3 KB, largest product page 97.4 KB, list.json 714 KB,
      products.js 11.5 KB.

## v0.8 round 3 (Ada): illiquid prices used with a warning; the "to check" flag
107. **`illiquid` is a warning, not a removal (user, 2026-12-11).**
    - **Code:** `price_sanity.WARNING_CODES = ("illiquid",)`; `check` still returns it, `split` separates prices not
      used from warned ones. The engine keeps the price as `pack_price` (return, share worth more as normal) with
      `pack_price.warning = {code, message}`; index rows `price_warning: "illiquid"`; status `counts.price_warnings`,
      `counts_by_reason.price_warnings`, `price_warnings: [{id, market, code, value}]` (kept in status_all.json).
    - **Messages** no longer say "not used": "nobody offers it near this price on Cardmarket today (cheapest offer
      €44,000.00, 17.6× the price trend): there may be no liquid market at this price"; with no offer: "nobody
      offers it on Cardmarket today, so its price trend (€x) may not be a price you can buy at: there may be no liquid
      market for it".
    - **Interactions (decided by Ada):** a warned price is a used price everywhere: it is cross-checked with the other
      market (`markets_disagree` then replaces the warning and both prices go), it is checked as a container and used
      as a part's price by `price_below_parts` (which then replaces the warning), and it enters the "to check" flag.
      Reason: the user wants these prices treated as real; a rule that would drop a real price should drop this one.
    - **Counts (full offline run 2026-12-11, prices of 12-10, 3 workers, 3.1 GB peak, 4,097 ok):** warned 131
      (Cardmarket 123, TCGplayer 8); not used 52: `price_below_parts` 27 (was 13: 13 containers that were illiquid are
      now caught by the parts rule, and DDP Zendikar vs Eldrazi because its warned decks now count as parts),
      `price_under_1` 19, `price_far_below_value` 4, `markets_disagree` 2 (KTK Intro Packs set of 5: its Cardmarket
      €9.99 was illiquid, so TCGplayer's $299.99 is again not used, as under 87). Invariant: 0 violations.
108. **The "to check" flag: `price_above_parts` (user, 2026-12-11).**
    - **Rule** (`price_sanity.check_above_parts`, `build_products.apply_to_check`, after `apply_parts_rule`, on the
      prices finally used): for a product with `parts`, on a market where its price is used and every part has a used
      price: contents = Σ count × part price + max(0, product value − Σ count × part value); flag if price >
      `MAX_PARTS_RATIO` (2) × contents. No price changes. Product `to_check: [{code, market, price, contents_price,
      ratio, message}]`; index row `to_check: ["price_above_parts"]`; status `counts.to_check`, `to_check: [{id, name,
      set, codes}]`.
    - **Example:** Bloomburrow Bundle, Cardmarket €163.66 vs 9 Play Boosters + €11 of other cards = €70.53 (2.32×);
      on the data branch's prices (12-11) €163.19 vs €70.80 (2.3×). TCGplayer 2.03× on 12-10 (1.93× on 12-11).
    - **Counts (same run):** 38 products, 40 market flags. Highest: DDT Merfolk vs Goblins CM 4.5× (€28.87 vs
      €6.42), M13 Intro Pack Mob Rule TCG 3.66×, M21 PW Deck Liliana CM 3.23×, RTR Holiday Gift Box CM 2.99×, TSP
      Gift Box CM 2.94×, M19 PW Deck Liliana CM 2.78×, LTR Retail Tins One Ring / Galadriel TCG 2.69× / 2.49×, ZEN Fat
      Pack CM 2.48×, BLB Tin Otter TCG 2.48×. The PM's 33 was an estimate; 38 re-applied to the data branch too.
    - **Tests:** the Bloomburrow numbers and message, the 2× boundary, missing part price, loose value floored at 0,
      two part kinds and markets, written files, prices after the parts rule; the output invariant re-derives
      `to_check` and `price_warning`.

## v0.8 data round (Ada): Quinn's audit of 2026-12-11
112. **Cards with no price anywhere also hide a market (PM brief from Quinn's audit).**
    - **Why:** a card with no price in either market counts 0, so it never raises the unpriced share of the *value*
      (70): 6 products were shown at value 0 (5 Secret Lair drops not yet priced, Rivals Quick Start Set) and products
      with a fifth to half of their cards unpriced were shown as if complete.
    - **Rule** (`product.visibility`): a market is hidden when its value share estimated from the other market >
      `HIDE_SHARE`, or the share of expected cards with source `missing` > `HIDE_SHARE`, or its value is 0. The same
      10% is reused on purpose: one tolerance for "how much of this product we could not price". Same code
      `too_many_unpriced`, message names the cause. New field `coverage.missing_card_share`.
    - **Counts (offline, every product, prices of 12-10):** shown markets Cardmarket 3,939 → 3,922, TCGplayer 4,000
      → 3,968 (49 markets newly hidden); held back 16 → 59 (`too_many_unpriced` 4 → 47): 28 Secret Lair drops, 5
      Foreign Black Border, 4 DSK Welcome Decks, 3 Salvat theme decks, 2 4th Ed. Black Bordered, Rivals Quick Start.
      Examples: FBB Booster Pack (20.3% of cards unpriced; was shown €96.39), Salvat Theme Deck Gatos (45%; €72.50),
      SLD Star Trek KHAAAAAAAAN (100%; was shown at €0).
113. **One rule: a card price far from its own market's signals (generalizes 109; PM brief from Quinn's audit).**
    - **Signals per card and finish:** Cardmarket guide (`mcmId`): `low` (cheapest offer), `avg30` (30-day average
      sale), plus `avg`, `avg1`, `avg7`; the price is `trend`. TCGplayer: MTGJSON carries only the Market Price, but
      tcgcsv (already used for sealed prices) gives each card product's `lowPrice` (cheapest listing), `midPrice`
      (median listing), `marketPrice` (our price), `directLowPrice`; read by `tcgplayerProductId` (etched:
      `tcgplayerEtchedProductId`) and subType Normal / Foil from the group of the card's set. The world now keeps those
      ids (index format 3; this also fills the `tcg` link ids of 111, which were always empty). A signal row counts only
      when its price equals ours within 0.01 (same day). TCGplayer has no sale average per card: its reference is the
      median listing.
    - **Rule:** outlier = price > 3× (`AWAY_FROM_LOW`) away from `low` AND > 2× (`AWAY_FROM_REF`) away from the
      reference, either direction. 109's recency test (1- or 7-day average > 2× avg30) is dropped: it missed spikes
      older than a week. Replacement: the other market's price converted (a `converted` price, as before) when it moves
      the price toward its signals and is not itself an outlier; if the other market sides with our price, it stands.
      Without another market: above → the lower of the two signals (109 used `low`); below → no change.
    - **Collapses are raised (reversed below: "Never raise a price"):** a Cardmarket trend far below both its own
      cheapest offer and its own month of sales is not a price anyone sells at (Eldrazi Confluence, M3C: trend €0.02,
      cheapest offer €11.00, 30-day average sale €10.38, TCGplayer $56.79). On 254 Cardmarket collapses with a TCGplayer
      price, TCGplayer converted is a median 26× the trend; without the raise about 50 products are > 1% too low. A raise
      needs the other market's agreement; own listings alone never raise a price (TCGplayer listings far above recent
      sales are common on rare cards).
    - **Counts (cached inputs: prices 12-10, guide 12-09, 306 of the 384 tcgcsv groups a live run fetches):** 1,179
      prices replaced (815 worth ≥ 0.50 before or after): Cardmarket above 488 (the 319 of 109 + 169 older spikes;
      451 by TCGplayer, 37 by its own signal), Cardmarket below 254, TCGplayer above 374 (335 by Cardmarket, 39 by its
      cheapest listing), TCGplayer below 63. 268 product markets move > 1% (61 up); 465 products carry a note.
      Shown markets Cardmarket 3,922 → 3,917, TCGplayer 3,968 → 3,964: a price replaced by the other market is
      `converted`, so it counts in the value share estimated from the other market (70), as under 109.
    - **Before → after:** 10E Sample Deck Liliana Vess TCGplayer $15.22 → $6.58 (Swamp: market $3.10 vs listings
      $0.12 / $0.49 → Cardmarket $0.22); HOB Welcome Deck Green Cardmarket €40.58 → €31.79; M3C Eldrazi Incursion
      Collector's Edition Cardmarket €313.67 → €378.66 (four collapsed trends); HOB Collector Booster €40.46 → €44.16
      (Smaug the Magnificent: trend €300 vs offer €22,999.99 and average sale €10,100 → TCGplayer €22,570.24).
    - **Data:** note code `card_price_replaced` (was `card_price_spike`), naming the market and both signals; card
      rows `spike: {<market>: {was, low, ref, dir, used, price}}`; status `counts_by_reason.card_price_spikes` by
      `<market>_<above|below>`.
    - **Never raise a price (user, on Quinn's spot check):** a price far below its own market's signals is kept as
      it is (two raises were implausible: BOT Ultra Magnus foil €58 → €377, above its €275 cheapest offer; BRR Helm of
      the Host €88 → €587). Its floor = the lowest of its cheapest offer, its reference and the other market's price
      converted. A product note `card_price_kept_low` names the card when it is worth ≥ 1% of the value at that floor;
      the "to check" code `card_price_low` (an engine code) is set when the product's kept-low cards would add ≥ 10%
      (`LOW_FLAG_SHARE`) at their floors. Counts (same cached inputs): 425 prices kept low (Cardmarket 315, TCGplayer
      110); 862 replaced, all above (Cardmarket 488, TCGplayer 374); 58 products carry a kept-low note, 431 a
      replaced note (was 468); 4 flagged (e.g. SLD Manufactured Grounds, WC03 Dave Humpherys deck); 63 product markets
      move > 1%, all down (shown: Cardmarket 3,888 → 3,889, TCGplayer 3,966 → 3,968). M3C Eldrazi Incursion
      Collector's Edition Cardmarket €378.66 → €313.67 (shown again); HOB Collector Booster €44.16 → €40.45; MB1
      Convention Booster Box €305.70 → €281.29.
114. **Three more "to check" codes (108's flag; figures unchanged; PM brief from Quinn's audit).**
    - `price_far_above_value`: a used sealed price > 10× (`MAX_PRICE_PER_VALUE`) the cards' value on that market
      (the mirror of `price_far_below_value`, which drops a price; this one only flags). `markets_apart`: both prices
      used and 3× (`MIN_MARKETS_APART`) to 10× apart in one currency; above 10× is `markets_disagree` and neither is
      used. Both run with 108's check after the parts rule (`price_sanity.price_flags`).
    - `foreign_language`: MTGJSON's sealed product field `language` (57 products: Japanese 38, Italian 9, Phyrexian 4,
      French 3, German 3) is set and not English, and some expected cards are English printings (card `language`;
      the world keeps it only when not English; index format 4). Products whose cards are all printings in their own
      language (3 Japanese, 3 French, 3 Italian; 3 German products hold French printings) are valued at those
      printings' prices and are not flagged. Set by the engine; apply_to_check appends the price flags after it.
    - **Counts (cached inputs, before the parts rule):** 97 products: `foreign_language` 43 (e.g. DRK Italian
      Booster Pack, 100% English printings; WAR Japanese Booster Pack, 88%), `price_far_above_value` 30 (e.g. CON
      Six-Card Booster Pack €152.04 vs €1.41 of cards, 108×), `markets_apart` 26 (e.g. GNT Magic Set €24.54 vs
      $179.50, 6.7×).
    - **`foreign_language` dropped (user, on Ada's report):** a foreign-language product valued at English prices is
      normal, not something to check. Code, card / product `language` in the world (index back to format 3) and
      tests removed.
    - **`price_far_above_value` from 5× (user):** `MAX_PRICE_PER_VALUE` 10 → 5. Same inputs: 30 → 113 flags.
    - **`markets_apart` from 2× (user):** `MIN_MARKETS_APART` 3 → 2, one threshold: 26 → 137 flags; only 3 of them
      have the lower price under €3 (sealed prices under 1 are already not used), so no second tier.
115. **Token-only products are held back (PM brief from Quinn's audit).** Already the engine's behaviour: tokens are
    not a counted deck board (71), so a product whose decks hold only tokens has no row to value and is quarantined
    `nothing_to_value`; now a ruling with its own test (`tests/test_nothing_to_value.py`). Today: 1 product, TMT Enemy
    Deck (28 tokens). 5 decks in MTGJSON hold only tokens; the other 4 are SLD Oishii Tokens and SLD The Hobbit: Second
    Breakfast and Beyond (and their foils), shown at their one non-token card (€5.66–€7.98): their tokens count 0 like
    every token (question for the PM). The products shown at 0 were unpriced real cards, held back by 112.
    - **Replaced (user, on Ada's report): tokens are cards like any other.** The deck `tokens` board is counted (71's
      "tokens count 0" ends); a token is valued at its own market price, else the other market's converted, as any
      card. A token with no price anywhere counts 0 with price source `token`: not unpriced, so it raises neither the
      value share estimated from the other market (70) nor the share of cards with no price (112); coverage gets
      `unpriced_tokens`. The world marks cards from a set's `tokens` list `token: true` (index format 5; 4 was used
      once by the dropped language fields, so it is skipped). The `nothing_to_value` special case is gone: a product of
      only unpriced tokens has value 0 and is hidden by 112. The model's "tokens are valued 0" note is removed.
    - **Counts (cached inputs):** 252 products change value. TMT Enemy Deck: held back → shown, €4.83 / $8.23 (28
      priced tokens). SLD Oishii Tokens €7.98 → €40.46, $7.15 → $46.83 (foil €55.10 / $50.83); SLD The Hobbit: Second
      Breakfast and Beyond €5.66 → €51.87, $6.43 → $65.12 (foil €53.04 / $70.49). Shown markets Cardmarket 3,917 →
      3,888, TCGplayer 3,964 → 3,966: tokens that Cardmarket does not price are converted from TCGplayer and can push
      the estimated share over 10% (70), e.g. DDI Koth deck (Koth Emblem). Held back 59 → 59 (TMT out, one in).
      The 14 golden pilots and `verify/` tests still agree (no pilot holds a priced token).

116. **`rules.json`: the site's thresholds and code labels from the pipeline (PM brief, tooling round).** The site
    restated thresholds (10%, 3×, 10 times, 100,000 draws, 4 standard errors) and wrote its own label per code (`nu.ts`,
    `status.astro`, `public/products.js`), which drift when a constant changes (114 moved two). Every build now writes
    `rules.json` next to `index.json` from the module constants (`products/rules.py`): thresholds by
    `<module>.<CONSTANT>` and every published code with a label (and a one-line why for sealed-price codes). A test
    checks that every code the engine's source can emit has a label and no label is stale. Figures unchanged.

## v0.8 data round 2 (Ada): spike refinement, distributions per threshold
113 (refinement; user, on Quinn's Q-spike recommendations 1 and 3; made stricter by the PM). **A Cardmarket price
    backed by recent sales is not an outlier:** avg7 AND avg both within 1.5× (`spikes.SUPPORT_RATIO`) of the price.
    **A detection changing the price by < 0.25 (`MIN_GAP`, EUR or USD: one rule for both markets) is ignored**, above
    and below.
    - **First version (≥ 2 of trend, avg7, avg), replaced:** trend is the price itself, so one of avg7 / avg was
      enough; it kept 109's own case, VOW Belligerent Guest (trend €9.50, avg7 €7.30 from one €80 sale, avg €0.04),
      and raised VOW Theme Booster Red €11.37 → €21.70. The PM required both, under "never raise a price on a guess".
    - **Counts (cached inputs of 12-10, every card):** Cardmarket replaced 505 → 144 (38 dropped as backed by sales,
      323 as a gap < €0.25), kept low 315 → 250; TCGplayer replaced 374 → 372, kept low 110 → 103 (gap only).
    - **Examples:** Belligerent Guest and LEA Demonic Hordes (avg €3,999 disagrees) are still replaced; TOR Petradon
      foil €26.06 kept (was €17.28); PVOW Investigator's Journal foil €0.79 → €0.64 no longer applied (gap). HOB
      Welcome Deck White Cardmarket €19.36 → €34.50, shown again; VOW Theme Booster Red unchanged at €11.37.
119. **Distributions at every bulk threshold (user: "everything follows the bulk threshold").** The simulation already
    valued every draw at thresholds 0, 1, 2, 5 (median, p10, p90, zero share, share worth more than the price); it now
    also publishes the histogram and the "chance worth more than" tails per threshold, from the same draws. Thresholds
    1, 2, 5 share one log scale given as `[lo, hi]` (edges not listed) with shares to 4 decimals, and draws worth 0
    are left out of the shares (they are `zero_share_by`). Threshold 0 is byte-identical to before. Pilot files grow
    ~2.4–3.4 KB (largest: JMP booster pack 28.1 → 29.8 KB, under the 30 KB target; listing 51 edges per market would
    have put it over). Run time: ~30 ms more per product (two markets) for the summaries; the draws are unchanged.

## v0.8 sources round (Ada): prices from each market's own file, dates per market, hourly probe
120. **MTGJSON is no longer a price source (user, 2026-12-14).** Card and sealed prices come from each market's own
    file: Cardmarket's price guide and tcgcsv; MTGJSON stays the source of contents and booster odds (AllPrintings)
    and of the optional 90-day backfill (AllPrices). A card missing from its market's file is unpriced (the converted
    rule of 52 is unchanged). Each market's prices carry their file's own date; every build records each source's own
    time; an hourly probe starts a build when either source is newer.
    - **Mapping (checked against MTGJSON's own prices on the same day's files):** Cardmarket normal = `trend`, foil =
      `trend-foil` (as MTGJSON: its foil prices matched `trend-foil`, also for foil-only cards); etched =
      `trend-foil` of an etched-only printing (888 of MTGJSON's 933 etched prices matched it); a card with both foil
      and etched shares one guide row, so its etched finish is unpriced. TCGplayer: `marketPrice` of (product,
      Normal) / (product, Foil) / (etched product, Foil); for a card with `tcgplayerAlternativeFoilProductId` (1,827
      cards: SLD, M3C, FIC, MSC, TRC, TMC) its foil is that product (MTGJSON's foil price equalled that row for 1,387
      of them; without it 28 all-foil decks and Secret Lair foils were held back). Rows come from every Magic group
      tcgcsv lists (459 files), not only each set's group: 1,542 used card prices sit in another set's group (e.g.
      MOC deck cards, promo sets without a group id). A finish is priced only when the card has it (MTGJSON
      `finishes`): MTGJSON also priced 2,298 TCGplayer finishes cards lack; no product uses any of them.
    - **Spike rule (113):** its signals are the price's own row, so the "same price as MTGJSON" match is gone; etched
      prices are judged too (the `-foil` fields of their own row). Thresholds unchanged.
    - **Counts (MTGJSON AllPricesToday of 12-14 vs guide of 12-12 and tcgcsv of 12-13, every product, exact values):**
      Cardmarket card prices +273 / −46 (42 etched next to a foil finish); TCGplayer +43 / −2,330 (2,298 unused
      finishes; 29 used cards). Prices used by products: Cardmarket 271 gained, 43 lost, 40 different; TCGplayer 27
      gained, 29 lost, 19,176 different (MTGJSON's TCGplayer price is its own snapshot, not tcgcsv's). Product values
      moving > 1%: Cardmarket 0 (7 markets shown again: foil prices MTGJSON lacked); TCGplayer 157 (52 up, 105 down;
      2 shown again). Status changes: none. Spikes replaced: Cardmarket 141 → 143, TCGplayer 403 → 396.
    - **Examples (TCGplayer):** CHK booster pack $12.25 → $12.08; DPA Eyes of Shadow deck $57.04 → $47.26 (−17%: a
      3-copy card has no tcgcsv market price, so it is converted from Cardmarket); SLD Dune: Deserts of Arrakis $153.40
      → $174.83 (+14%: tcgcsv's prices of two cards are higher than MTGJSON's); MKM play booster box $248.86 → $249.16.
    - **Dates:** history lines are keyed by each market's own date (a line may hold one market); `prices_date` stays
      as the older of the two for readers written before. Source times: status.json `sources` (guide Last-Modified
      and ETag from the download's headers, createdAt; tcgcsv last-updated; MTGJSON version) and one line per `--all`
      build in `sources_log.jsonl`, extracted from the data branch before the build like `history/`.
    - **Probe:** `probe.yml`, hourly at :17; one HEAD of the guide, one GET of tcgcsv's last-updated.txt, status.json
      read from the data branch through the GitHub API; either newer (by time) → `gh workflow run daily.yml`, unless
      a daily run is already queued or running. The guide updates about once a day (01:44 UTC), tcgcsv about 20:06
      UTC, so expect about two builds a day plus the fixed 12:30 fallback; each build downloads every tcgcsv file once.

## Upcoming round (Ada): upcoming products, official Secret Lair prices
121. **Upcoming products (user, 2026-12-14, docs/upcoming-products-plan.md).** A product whose release date (its
    own, else its set's) is after the build date is upcoming. With card contents it is valued by the normal engine,
    each card at the cheapest released printing of the same card (MTGJSON `scryfallOracleId`) on that market, any
    set, any finish, from the market's own prices (never converted); a card with none counts 0. No sealed market price
    (pre-order listings), never held back, no rankings; it becomes a normal product on its release day. Without card
    contents it is an index row only (status `upcoming`).
    - **Released printing:** its set is released and, when decks list it, at least one of them is (the deck's own
      `releaseDate`, else its set's). Needed because Secret Lair's set dates from 2019: by set date alone the new Star
      Trek printings, which already had TCGplayer pre-order prices of about $30 each, would price themselves. The
      plan's U1 table had used those (Beam Me Up $93.81 = three new printings at $29.99–31.98).
    - **Per card:** card rows of upcoming-only printings carry `priced_from` per market ({set, finish} or null) and
      `new` when no released printing exists; a released product's row of the same key replaces it.
    - **Counts (MTGJSON 10 Dec, guide 12 Dec, tcgcsv 13 Dec, build 14 Dec):** 64 upcoming: 12 valued (the Star Trek
      drops, held back before, now shown), 52 listed. Values (Cardmarket / TCGplayer, foil and non-foil equal): Lower
      Decks €25.21 / $28.10, Assimilation €9.54 / $11.19, KHAAAAAAAAN €6.25 / $8.64, Beam Me Up €10.09 / $8.89, New
      Worlds €0.22 / $0.92 (10 basic lands, 2 of each), tlhIngan maH! €10.77 / $19.93. The oracle-id match made every
      card a reprint (no `new` card): the 4 "A // A" art-back cards of Beam Me Up and the 5 of tlhIngan maH!.
122. **Official sealed price of upcoming products (user, 2026-12-14: option 1, a mapping file).**
    `pipeline/official_prices.csv` (data): MTGJSON sealed uuid, US and EU store page, who added it and when. Each
    page of an upcoming product is read once per UTC day (project User-Agent, 1 s apart, cached), its schema.org JSON-LD
    Offer `price` / `priceCurrency`; US → TCGplayer (USD), EU → Cardmarket (EUR); a wrong currency, no offer or two
    different offers, or a failed request → no official price that day. Return = (value − official) / official.
    - **Rows (2026-12-14):** the 12 Star Trek drops. Found by a web search for one page (US 1255840 / EU 1255853), then
      the store's short product URLs of the neighbouring ids (US 1255840–1255851, EU 1255853–1255864), whose redirects
      name each product; none was guessed from a name alone. Read the same day: $29.99 / €34.99 non-foil, $39.99 /
      €44.99 foil; the US pages of New Worlds Foil and tlhIngan maH! Foil carried no price (no official USD price).
    - **U4 step 1 (user, 14 Dec):** index and product `upcoming.stage` ("upcoming" / "just_released"), `upcoming.store` {market: store page} from the mapping file whether or
      not a price was read, `official_price.return_by` per bulk threshold (Lower Decks, Cardmarket €34.99: −28.0% /
      −30.2% / −38.2% / −50.9% at 0 / 1 / 2 / 5; TCGplayer $29.99: −6.3% / −9.5% / −20.2% / −20.2%). Values unchanged.
    - **Just released (user, 14 Dec: option (a) of Ada's question; "usable" as Ada proposed):** a released product
      stays on the upcoming page only when released on or after 2026-12-15 (`JUST_RELEASED_SINCE`), so the 617
      released products with no usable price today (2019–2026, 572 with no price at all) never come back; no stored
      state, no time limit. It moves as soon as either market has a usable sealed price, judged on its normal
      valuation (the product is valued normally first; without a usable price it is valued again from reprints, where
      its own printings now count as released). The parts rule (97) runs after the build, so it cannot move a product
      back: 22 products on the full data lose every price to it, all released long before 2026-12-15, so 0 in scope;
      left as is. **Check on the 12 drops with a build date of 17 Dec (cached prices of 12–13 Dec):** 10 stay "just
      released" with unchanged values; both Assimilation drops move to the regular products at once, on tcgcsv's
      market price $149.99 / $199.99 (a pre-release listing, used under the normal rules; value $61.59 / $61.62 with
      the new printings' own TCGplayer prices, Cardmarket no price).

## No current offer (Ada, 14 Dec)
123. **A sealed price with no current offer is not used (user, 14 Dec, option (a) of Ada's measurement).** A
    market's sealed price whose row gives no cheapest current offer (Cardmarket guide `low` null) becomes the not-used
    code `no_offer` (label "No one selling it"): struck through, no return or rank on that market, and not a usable
    price for the just-released move (121). The `illiquid` warning (107) keeps only its other half (cheapest offer >
    3× the price). TCGplayer has the same signal (tcgcsv `lowPrice`) but never lacks it: 0 of 163,948 rows with a
    market price. Unlike the other not-used codes it is still cross-checked with the other market (conservative,
    user via PM): `markets_disagree` replaces it, so no other product's price changes.
    - **Counts (data branch of 14 Dec):** 106 Cardmarket prices on 106 products (103 ranked today); 89 products lose
      their only usable price; 4 prices leave a home "Best returns" top 3 (6 of 48 tile lists change); the typical
      Cardmarket booster pack return moves −28.35% → −27.89% at threshold 0 (513 → 499 packs), −53.09% → −51.47% at
      1; TCGplayer unchanged. The cheapest-offer-above-3× half (28 prices) stays a warning.
    - **Examples:** DDT Goblins Deck €3.01, no offer, +879% → not used; DDT Merfolk Deck €3.41, +613% → not used;
      GNT Magic Set €24.54, +255% → not used (all three were in a top 3).
    - **Why still cross-checked:** without it, KTK Intro Packs Set of 5 (Cardmarket €9.99 with no offer, TCGplayer
      $299.99, both `markets_disagree`) would have had its TCGplayer price used; it stays not used on both markets.
124. **Sealed price floor (user, 14 Dec, option (c) of Ada's measurement: "never lower than the cheapest listing, no
    exceptions"; the cheapest listing is what the market offers, the trend only a fallback).** Each market's sealed
    price is raised to that market's cheapest current offer (Cardmarket guide `low`, tcgcsv `lowPrice`) before any
    rule; the rules judge the raised price. The `illiquid` warning (107: offer > 3× the price) is removed, with
    `pack_price.warning`, index `price_warning`, status `price_warnings`, rules.json `warning` and
    `MAX_LOW_PER_PRICE`. Nothing in the data marks a lift (user: the site does not say it).
    - **Counts (data branch of 14 Dec, against the rules in force incl. 123):** Cardmarket 669 prices lifted (median
      ×1.17; 36 over 3×, 10 over 10×), TCGplayer 895 (median ×1.09, max ×9.0); 1,513 returns change; 9 prices change
      used / not used (7 placeholders of €0.02 under `price_under_1` or far below value become used at their cheapest
      listing; IKO Theme Booster Monsters' TCGplayer $45.77 becomes `markets_disagree`); 18 prices leave a home top 3,
      21 enter; typical booster pack return Cardmarket −27.89% → −29.18%, TCGplayer −43.10% → −45.20% (threshold 0).
    - **Examples:** LEA Alpha Starter Deck €0.02 (not used) → €82,999.95 used; 2ED Unlimited Starter Deck €0.02 →
      €12,500; ONE Draft Booster Box Case TCGplayer $1,328 → $12,000; LEA Alpha Booster Pack €2,500 → €44,000.
125. **Card price floor (user, 15 Dec: "a card's price on a market is never below that market's cheapest current
    listing for that card and finish, with no exceptions"; a price nobody can buy at is not real; odd cases are rare,
    mysterious cards that can fairly be priced high).** `card_prices.build` raises each own price (trend / market
    price) to the same row's cheapest listing (`low` / `low-foil`, `lowPrice`); `pricer.Pricer` raises any other price
    used (another face's, or converted: 146 Cardmarket and 546 TCGplayer were under the own listing) to it, and the
    price is then the market's own. A listing with no price of any source makes no price (user: fine; pricing such
    rows at their listing would have made new prices and let values fall). Spike rule (113): a replacement is
    never under the cheapest offer (the converted price only when at least it; else the offer, never the reference);
    the `below` branch, `card_price_kept_low`, `card_price_low` and `LOW_FLAG_SHARE` went (no price is below now).
    - **Counts (cached inputs of 14 Dec, engine before → after):** card prices lifted Cardmarket 3,516 (median ×1.25,
      593 over 3×, 81 over 100×; max ×300,000: Summer Magic €0.02 trends with €6,000 listings), TCGplayer 3,334
      (median ×1.17, 273 over 3×, max ×1,000). Values changed: Cardmarket 1,906 products (median +0.08%, 121 over
      +10%, max +9,360%), TCGplayer 1,830 (median +0.23%, 111 over +10%, max +8,786%); none fell. 1 status change, 3
      sealed prices change used / not used, 39 markets change shown. Home "Best returns" top 3 unchanged on both
      markets. Typical booster pack median return Cardmarket −29.18% → −28.52%, TCGplayer −45.20% → −44.35%. Spike
      rule: Cardmarket 143 → 135 replaced, TCGplayer 396 → 396 (95 now at the cheapest offer, was 20); 242 + 163
      kept-low prices are now lifted by the floor.
    - **Examples:** Exocomp (TRC #145) Cardmarket trend €0.40, cheapest listing €1,000 → €1,000: TRK Welcome Deck Blue
      €21.36 → €2,020.56. Growth Spiral foil (M3C #265) €0.72, listing €1,000: M3C Tricky Terrain Collector's Edition
      €368.45 → €4,415.52. Mana Crypt foil (SPG #17a) €3,111.74, listing €30,000: LCI Collector Booster Pack €36.82 →
      €47.50.
126. **Placeholder listings (user, 15 Dec, on Ada's measurement: "a Cardmarket listing ≥ 10× both recent sale
    averages is a placeholder: the floor ignores it").** The user's idea was that thin, recent markets carry the
    placeholder listings; set age does not explain them (Cardmarket lifts over 100×: 75 of 81 in sets over a year
    old; M3C, LTR, SPM, BRR), sales do. `card_prices.placeholder`: a Cardmarket listing ≥ `PLACEHOLDER_SALES` (10)
    times both `avg7` and `avg30` of the finish is dropped from the card floor (125): the trend stands and
    `W["price_floor"]` has no Cardmarket entry, so a TCGplayer price converted from it is the unfloored trend,
    floored only at TCGplayer's own listing. A missing average: the floor applies. TCGplayer (no sale fields) and
    the sealed floor (124) are unchanged. Age options measured and not taken: no card floor for sets < 30/60/90/180
    days (25/29/36/75 Cardmarket products change, fixes TRK but no M3C product); products < N days "to check" or held
    back (75–263 products, mostly fine ones).
    - **Counts (cached inputs of 12 Dec, against 125):** 106 of 3,516 Cardmarket floor lifts are placeholders (91 of
      the 268 over 10×, 25 of the 81 over 100×); values fall on 66 Cardmarket products (median −10.1%, max −98.9%)
      and 44 TCGplayer products through converted prices (median −9.2%); none rise; no status change, 3 sealed prices
      change used / not used, 26 markets change shown; home "Best returns" top 3 unchanged.
    - **Examples:** Exocomp (TRC #145) trend €0.40, listing €1,000, avg7 = avg30 = €0.40: TRK Welcome Deck Blue
      €2,020.56 → €21.36. Growth Spiral foil (M3C #265) €0.72, listing €1,000, avg30 €0.85, avg7 €1: M3C Tricky
      Terrain Collector's Edition €4,416.73 → €425.30. The One Ring (LTR #748z) €4,863.56, listing €1,000,000, both
      averages €4,863.56: LTR Collector Booster Pack €70.86 → €60.67.

127. **Card price roof (user, 15 Dec: "a price may not exceed what the card actually sold for on average").** A
    Cardmarket card price = max(min(trend, `avg30`), cheapest listing): 30 days, as one odd sale distorts 7 (Vesuvan
    Doppelganger LEA: avg7 €4,225, avg30 €1,815); it errs low while a card really rises. Rule 113 now runs on
    TCGplayer only (the roof makes its Cardmarket half unnecessary; TCGplayer publishes no sale averages, so no roof
    is possible there). `cm_signals`, `SUPPORT_RATIO` and the "backed by recent sales" test went.
    - **Counts (cached inputs of 14 Dec):** Cardmarket card prices 96 up, 79,477 down; TCGplayer 0 up, 157 down (the
      replacements follow the roofed Cardmarket price). Cardmarket products 3,883 changed (median −6.5%, min −44.3%),
      3 rise (SOS Welcome Deck green 11.34 → 12.54; VOW theme boosters red 11.70 → 12.53, vampires 9.46 → 10.07; 113
      no longer replaces their Cardmarket cards, so the roofed trend stands); typical booster pack
      Cardmarket −28.9% → −34.2%.
128. **Figures per bulk threshold (user: "every value number must follow the bulk threshold").** `foil_by` and the
    slots' `cards_by` give the site what it needs to show the foil value, the average card and the card count
    at the reader's threshold; the top-10 share needs no data (computed from `top`). Same cheap pattern as 119.
129. **Collector's note (user).** Old single booster packs: collectors report packs read through the wrapper before
    1995-04-01, and mapped boxes (opening some packs told which others held the good cards) up to 2013-12-31. The
    evidence is collectors' reports, not a statement by Wizards, so the text says so; nothing numeric changes.
    Subtype `promotional` (27 packs: Euro / APAC lands, samplers, demo and game promos) is left out (PM): never sold in
    booster boxes, so the note would be false. Real counts: 13 readable wrapper (a 14th pack has no contents), 110 mapped boxes.
    Undated prices (120, edited): the run-date fallback of `history_line` went; an undated file means an unused market.

130. **Short methodology (user: no human would read the old page).** About 6,500 words in 27 sections, with CHK as a
    worked example, became six sections of at most 900 words; the maths and edge cases moved to `docs/methodology.md`,
    what other docs already said was deleted. Ids went from 35 to 6, so badges and tips must explain their own case.
131. **Products with many packs are simulated pack by pack (user, 15 Dec, option A).** 77 took a case's packs from one pool
    of 100,000 and only checked the spread of a single case; the cases share the pool, so a share (worth more than the price)
    had the precision of about 100,000 / M cases. Measured with 12 seeds against 120,000 independent cases:
    bro-collector-booster-box-case (72 packs, TCGplayer) published 1.74%, independent 2.28%, spread between seeds 0.26 points;
    woe-draft-booster-box-case (216) 1.84 points; trk-collector-booster-box-master-case (432) 18.19% against 15.80%, 1.80 points.
    One seed of 12 failed the z-check at z = -17.8 (probably a jackpot card its pool never drew). No bias: the seeds' average agrees. Options: (A)
    simulate these independently, 20,000 each (at most 0.35 points in theory); (B) keep the numbers and state their precision.
    Limit 24 copies: below it the pool's worst case is 0.76 points, measured 0.28 at 12 copies. Found by Quinn (Q-sim-pool).

## Items 95–111 as written (newest first), moved from DECISIONS.md on 2026-12-11

111. **Shop links (user, 2026-12-11: to check prices while browsing):** names link to the chosen market, in a new
    tab. Card names: Cardmarket product (`mcm` = MTGJSON mcmId) or TCGplayer product (`tcg` = tcgplayerProductId, the
    etched one for etched), else a name search; replaces Scryfall. Product title: the sealed price's source page on
    that market, else a name search.

110. **Legacy CHK pipeline retired (PM, 2026-12-11; Ada):** the methodology's worked example reads the engine's own
    files for the CHK booster pack (`products/chk-booster-pack.json`, `sets/chk.json`, `cards/`,
    `history/chk-booster-pack.jsonl`), the ones `/p/chk-booster-pack/` is built from, so its numbers equal that page's
    (incl. the spike rule, 109). Removed: `build_data.py`, `ev.py`, `pack_price.py`, `test_ev.py`, the CHK-only parts
    of `sources.py` / `history.py` / `cm_guide.py`, `chk.json`, `history/chk.jsonl`, `cm_guide_chk.jsonl` (the data
    branch drops them too), the daily `Build data` step and the site's `/data/chk.json` routes. The methodology loses
    the 8-configuration weight table (now the slot mixes with their chances) and the per-card price-agreement indicator
    (47-49; the price-reliability section now explains the spike rule). The 90 legacy history days (89 backfilled +
    2026-12-09) were converted once into the engine's format, kept with `"source": "backfill"` / `"daily"` and no
    booster price; the spike rule was not applied to them (no guide for those days).
109. **Cardmarket sale spikes (user, 2026-12-11; Ada + PM):** a Cardmarket card price (guide `trend`) is a spike when
    trend > 3× the cheapest offer AND > 2× the 30-day average sale AND the 1- or 7-day average sale is > 2× the
    30-day one (a recent jump; the user asked for the 1/7/30-day averages as the check). Such a price is replaced by
    TCGplayer's near-mint price converted at ECB (listed as converted), else Cardmarket's cheapest offer; never
    raised. The product page names each replaced card worth ≥ 1% of the value. Example: Belligerent Guest (VOW)
    €9.50 → €0.21; VOW Theme Booster Red €21.70 → €11.37. ~220 card prices ≥ €0.50 on 2026-12-10.
    Code: `pipeline/products/spikes.py`.

108. **"To check" flag for the user (user, 2026-12-11: "add a debugging error on the website for those types of
    products … it will always be my role to check what does not check out"):** a temporary debug aid, to be removed
    later. The pipeline flags a product it cannot explain; the price stays used and every figure stays. First check:
    `price_above_parts`: on a market, the sealed price is more than **2×** what its contents cost bought separately
    (its sealed parts' prices + the value of the loose cards not inside those parts), e.g. Bloomburrow Bundle €163
    vs 9 Play Boosters at €6.63 + €11 of loose cards (2.3×). 38 products (40 market flags) on the full run of
    2026-12-11 (prices of 12-10). A warned (illiquid) price counts as used for the container and its parts. Data:
    product `to_check: [{code, market, price, contents_price, ratio, message}]`, index row `to_check: [codes]`,
    status `counts.to_check` + `to_check: [{id, name, set, codes}]` (Ada). The product page shows a
    grey "To check" box with one line on why; `/products/` has a "Only products to check" filter. The user does the
    checking; findings come back as fixes or rulings. More checks can be added under the same flag.
107. **Illiquid prices are shown and used, with the warning (user, 2026-12-11: "I want the user to be able to look
    into the prices and still see them in the list … I would not like the return figure to be canceled"):** changes
    104/105 for `illiquid` only: the price stays `pack_price` (return and chance worth more computed) and carries the
    amber "No liquid market" warning in lists and on the product page; the "hide unusable" filter (106) still hides
    these rows. The other rules (`price_under_1`, `price_far_below_value`, `markets_disagree`, `price_below_parts`)
    still drop the price. Many flagged rows are fine (user). A warned price counts as a used price for
    `markets_disagree` and `price_below_parts` (checked as a container, and as a part's price): either may still
    drop it, and its code then replaces the warning (Ada). Data: `pack_price.warning {code, message}`, index row
    `price_warning: "illiquid"`.
106. **"Hide products without a usable sealed price" (user, 2026-12-11; Builder, v0.8 round 2):** a checkbox on
    `/products/`, off by default, `&usable=1` in the URL. On the chosen market it hides every product whose sealed
    price is not used (105) **and** every product with no sealed price there (incl. held back and market not shown):
    the label says "sealed price", so both. Tab counts and the order sentence follow it; the sentence ends "Hidden: N
    without a usable sealed price on <market>." JS only (the checkbox is hidden without JS, like the filter box).
105. **Warning for a sealed price not used (user, 2026-12-11; Builder, v0.8 round 2):** in every list row (`/products/`,
    set pages, "Also in this set") the price cell shows an amber badge "⚠ <label>" instead of the price, the return
    shows "–"; the badge is a `<details>` whose tip gives one line on why and links to methodology #price-sanity.
    Labels: `illiquid` / `no_offers` "No liquid market"; `price_below_parts` "Priced below its contents";
    `price_under_1` / `price_far_below_value` "Not a real price"; `markets_disagree` "Markets disagree" (`lib/nu.ts`,
    mirrored in `products.js`). Product page: an amber-bordered box above the figures with the pipeline's message, per
    market (follows the setting). One warning colour (`--nu*`: text 7.2:1 light, 9.4:1 dark on its background),
    always icon + words; returns keep the accent. Landing tiles never show one: the ranking rule excludes a price not
    used, and `check.mjs` fails a tile that lists one. `list.json` carries the rule's code in place of the price.
104. **Liquid market (user, 2026-12-11: "a rule for a liquid market, when the cheapest listing is comparable with the
    price trend"):** a sealed price is used only if the market shows a cheapest current offer (`low`) and it is at most
    **3×** the price (`price_sanity.MAX_LOW_PER_PRICE`, one constant; the 3 is also in the methodology and /status/
    texts). Code `illiquid`, both markets, after `price_far_below_value`, before `markets_disagree`; replaces
    `no_offers`. A cheapest offer far *below* the price is not a rule. Evidence and counts: history 104.
103. **check.mjs after the speed rule (92; Builder, v0.8 build):** the per-type HTML budgets, row budgets, the 1 KB
    inline-JS and one-script rules are gone; inline scripts are free and any same-origin deferred empty `<script src>`
    is allowed. One loose guard: a page type fails when its largest page is > 2× its baseline in `check.mjs`
    (measured on full data at this build). Correctness checks stay; new: the header setting on every page, figures per
    market and threshold, `_redirects` targets exist and the removed lists stay removed, list.json cells of 6.
102. **`deck_box` named Case or Display = Boxes & cases (Builder, v0.8 build):** a `deck_box` whose name has the word
    "Case" or "Display" is a sealed display or case of decks (157 of 169 on 2026-12-11); it is listed with boxes and
    cases (Boxes 629 → 786, Decks 1,155 → 998). The other 12 (sets of decks, World Championship deck boxes) stay
    Decks. Other categories are unchanged (11 "Case" products in box_set / multiple_decks / subset stay where they are).
101. **Lists at a bulk threshold (Builder, v0.8 build):** return at threshold t = (sellable value at t − sealed price)
    ÷ sealed price, from index.json's `value` / `sellable_1|2|5` (4 dp, the same numbers in pages and list.json). The
    ranking rule (86: sealed price and value ≥ 1) uses the value counting every card, so the same products rank at every
    threshold and only their order changes. Product pages keep their rank line ("12th best return of 340 booster
    packs"), now per market and threshold in the `/products/` order, linking to that type's list.
100. **Site-wide setting and removals (Builder, v0.8 build):** market and bulk threshold are radio buttons in the
    header of every page; CSS `:has()` rules show one market (`.mk-<k>`, `.e`/`.u`) and one threshold (`.bk-<t>`,
    `.e0`…`.u5`) everywhere; every variant is in the HTML. A ~0.5 KB inline script right after them applies the stored
    choice before first paint (localStorage `mtgev`, no cookie, nothing sent) and stores changes; on `/products/` a
    `?mkt=` in the URL wins. Without JS the defaults (Cardmarket, 0) render and the switch works, except `/products/`
    whose static rows are threshold 0 (it says so). `/products/` at a threshold above 0 hides its static rows (space
    kept: no shift) until `products.js` renders from `list.json`. On phones its sort and filter fold behind "Sort and
    filter". Removed `/sets/` (10 pages), `/rank/` (hub, group pages, full lists) and set-page orders, with 301
    redirects to the matching `/products/?type=&sort=&mkt=` or to `/s/<set>/`.
99. **v0.8 settings (user, 2026-12-11, answers to PM's questions):** market and bulk threshold are one site-wide
    setting in the header, applied to every value and return incl. lists, and **remembered between visits** in the
    reader's own browser (localStorage, no cookie, nothing sent); defaults Cardmarket / 0. **Set pages stay** as plain
    lists. The landing page keeps the "typical booster pack returns X%" line under the one-sentence explanation.
98. **Workflow (PM3, 2026-12-11):** agents on branches in the main checkout, sequentially (worktree setup and junctions
    cost more than they saved); delete each branch after merging; `scripts/refresh_live.sh`; this file split into
    current rulings (here) and `docs/decisions-history.md`.
95. **v0.8 sketch (Builder, 2026-12-11):** nav `Products · Methodology`, status in the footer; landing page with type
    tiles (best 3 returns each); one `/products/` list (type tabs, market, sort, filter, URL holds the view), first
    view rendered at build, `public/products.js` fetches `/data/list.json` only on change. Detail in the history file.
