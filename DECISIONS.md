# Decisions and assumptions

Every non-obvious choice made while building mtg-ev. Newest at the bottom. v0.2 changes are in the last section;
where they replace an earlier item, that item says so.

## Data

1. **Pack definition from MTGJSON, not by hand.** `CHK.json` (MTGJSON 5.3.0+20261209) contains
   `booster.draft`: 8 pack configurations (total weight 343,000) over 6 sheets. Every configuration has 15
   cards. This agrees with the 15-card / 11 C, 3 U, 1 R structure listed by several retailers (Card Kingdom,
   CoolStuffInc, Troll and Toad). The foil rates (15.7% of packs have a foil common or basic, 4.3% a foil uncommon,
   1.4% a foil rare) are MTGJSON's estimates, used as is.
2. **Booster type = `draft`.** MTGJSON also defines `tournament` (tournament pack) and `fat-pack`. Those are
   different products and are not shown.
3. **Sheets as given.** The uncommon sheet has 89 entries, because Brothers Yamazaki has two printed variants
   (160a/160b) that MTGJSON lists separately. Basic lands appear only on the foil common or basic sheet, as MTGJSON defines it.
4. **Flip cards.** MTGJSON stores each face of a flip card as its own record (`side` a/b, 10 flip cards = 20
   records). The sheets reference side `a` only. The pipeline still normalizes any side-b reference to side a and
   drops duplicates (`flip_face_fixes` in the output, currently 0), so a physical card is never counted twice. For
   pricing, if side a has no price, the other face's price is used, since it is the same physical card.
5. **Prices = MTGJSON `AllPricesToday`, paper, `retail`, latest date** (which marketplace figure that is: item 40). `normal` finish for non-foil sheets,
   `foil` for foil sheets. Cardmarket is EUR and TCGplayer is USD. The pipeline asserts these currencies. **No
   currency conversion anywhere.** Scryfall was not needed.
6. **Missing-price rule:** no price, NaN or non-positive → card is worth **0** (`MISSING_PRICE_VALUE`).
   Conservative and transparent. Coverage is shown on the site. A foil price is never borrowed from the
   non-foil price.

## Calculations

7. ~~**Net EV constants:** `BULK_THRESHOLD = 0.50` and `FEE_RATE = 0.10`.~~ *Replaced in v0.2 by items 21–23
   (full EV and EV excluding bulk at 2.00; fee removed).*
8. **Monte Carlo:** 100,000 packs, seed 20041001 (CHK release date), NumPy `default_rng`. The same simulated
   packs are used for both values (v0.2: full and excluding bulk). Within a sheet, cards are drawn **without replacement**
   (Efraimidis–Spirakis keys, which is exact uniform sampling for CHK's equal weights). This doesn't change the mean, only
   removes impossible duplicate commons. Colour balancing of the common sheet is **ignored**.
9. **Mean check:** the build fails if |simulated mean − analytic EV| > 4 standard errors.
10. **Histogram:** 50 log-spaced bins from min to max simulated value. The distribution is strongly right-skewed,
    so linear bins would put nearly everything in the first few bins.
11. **Reference values** for P(value > x): 1, 2, 5, 10, 20, 50 in each market's currency.
12. **Top cards** are ranked by contribution to the full EV (v0.1: "gross"), per (card, finish). A foil and a non-foil of the same card are separate rows.

## Site

13. Astro 7, `output: static`, zero client JS, stylesheet inlined (`inlineStylesheets: 'always'`), system
    fonts, only image is an SVG favicon. Light/dark via `prefers-color-scheme`.
14. `compressHTML: false`. Astro's whitespace compression removed spaces between text and `{expressions}`
    at line breaks. Gzip/brotli on Cloudflare makes the size difference negligible.
15. The site reads `../data/out/chk.json` at build time with `fs`. Cloudflare Pages builds with root dir `site`,
    and the full repo is checked out, so the path resolves.
16. Node pinned to 24 for Cloudflare via `site/.node-version` (Astro 7 needs Node ≥ 22.23).

## Legal text

17. Fan content notice: the exact template from the Wizards Fan Content Policy
    (company.wizards.com/en/legal/fancontentpolicy, last updated 15 Nov 2017), with title "mtg-ev". The site is free, with no
    ads or login, and uses no Wizards logos or card images.
18. MTGJSON is MIT-licensed and requires no attribution for data use. It is credited in the footer anyway. The site also states it is not
    affiliated with Wizards, Cardmarket, TCGplayer or MTGJSON.

## Repo

19. `data/out/chk.json` is committed (the site builds from it, and Cloudflare doesn't run Python). Downloads go to
    `pipeline/cache/` (git-ignored). v0.2 will add a daily job and price history.

20. Added `robots.txt` (allow all) and a real `404.html`. Without them Cloudflare Pages serves the homepage for unknown paths, which made Lighthouse flag robots.txt as invalid.


## v0.2 (2026-12-10)

21. **Two EVs per market, both shown.** *Full EV*: every card at its price, no threshold (v0.1 called this "gross").
    *EV excluding bulk*: cards priced **strictly below** the bulk threshold count as 0; a card exactly at the threshold
    keeps its price. The old "gross/net" naming is gone everywhere (JSON keys are now `ev_full`, `ev_ex_bulk`, `mc`,
    `mc_ex_bulk`; JSON `schema` is 2).
22. **Bulk thresholds: `BULK_THRESHOLD_EUR = 2.00` (Cardmarket) and `BULK_THRESHOLD_USD = 2.00` (TCGplayer)**, each in
    its own market's currency, never converted. Equal numbers are a simple choice, not an exchange-rate equivalence.
    Missing prices are already 0, so they are excluded in both EVs.
23. **Fee rate removed completely** (`FEE_RATE`, the fee logic, JSON fields, site text, tests). Neither EV deducts
    marketplace fees, payment fees or shipping. Realistic fees may be evaluated in a future version.
24. **Monte Carlo for both values** on the same simulated packs. The histogram is for the full value only: the
    bulk-excluded value is exactly 0 for most packs (65% on Cardmarket in the first v0.2 build), which a log-scale
    histogram can't show. Its median, P10/P90, chance table and share of packs worth 0 (`prob_zero`) are shown in tables.
    The 4-standard-error check runs for both values and fails the build if either is off.
25. **Missing-price list** per market in `chk.json` (`missing_prices`: name, collector number, finish, sheet), shown
    in a collapsible `<details>` footnote. In the first v0.2 build: none on Cardmarket, 4 foil commons on TCGplayer.
26. **Every number on the site has an explanation** behind a small ⓘ. Implemented as a native `<details>`/`<summary>`
    (zero JS; opens on click, tap, Enter or Space), not a hover-only `title`. The summary has an `aria-label`
    ("What is …?") and `aria-describedby` pointing at the text; stat values also reference it. The popup is absolutely
    positioned against the panel (left/right insets, vertical static position), so it never runs off-screen on phones.
    `name="info"` makes them mutually exclusive in browsers that support it (others just allow several open).
27. **Price history:** each build upserts one line per UTC build date into `data/out/history/chk.jsonl` (date,
    MTGJSON version, and per market: currency, full EV, EV excluding bulk, median, P10, P90, prices_as_of). Same date →
    the line is replaced, so re-runs are idempotent. The key is the build date, not the price date: if MTGJSON does not
    publish new prices, a day can repeat the previous prices; `prices_as_of` in the line shows this. A zero-JS SVG
    sparkline per market appears from the second line on; before that the site says when history started.
28. **Daily automation:** `.github/workflows/daily.yml` runs at 12:30 UTC and on manual dispatch: Python 3.12,
    `pytest`, `build_data.py`, then commits `data/out/` to `main` only if it changed (only when running on `main`).
    Since `chk.json` contains `generated_at`, a scheduled run normally commits once a day. MTGJSON's build time isn't
    documented; its files were last modified at 06:16 UTC on 2026-12-09, and at 11:25 UTC on 2026-12-10 no newer
    build existed yet, so on some days the job may pick up the previous day's prices. The same workflow runs as a
    check (no commit) on pull requests that touch `pipeline/`. Cloudflare Pages deploys on every push to `main`; that
    this includes pushes made by the workflow (with `GITHUB_TOKEN`) is expected but not yet observed: check after the
    first scheduled run.
29. `prices_oldest` is reported next to `prices_as_of` (newest), so a mix of price dates would be visible. Top cards
    now also carry their `sheet`, used by the worked example on the methodology page.
30. The methodology page renders worked numbers from the live data (per-sheet terms that sum to both EVs, the
    E[commons per pack] calculation, a card-contribution example, the simulation check table) and links the public
    source repository.
31. **Top-cards table, "Per pack" as "1 in N packs"** (N = 1 ÷ expected copies; whole number below 100, otherwise 3
    significant figures, e.g. "1 in 89", "1 in 6,160"). Each cell's ⓘ gives the exact expected copies and how it
    is derived (expected cards from the sheet per pack ÷ cards on the sheet). Readers found raw decimals like 0.0332
    vs 0.0112 hard to interpret.
32. **Top-cards table has a Rarity column** (full word), so it is visible why e.g. Sensei's Divining Top (uncommon,
    about 2.96 uncommons per pack over 89 cards) contributes more EV than a pricier rare (about 0.99 rares per pack
    over 88 cards). Foil rows keep the FOIL marker. On narrow screens the table scrolls horizontally, as before.
33. **"Where the EV comes from" table** per market: for each print sheet, expected cards per pack × average value =
    that sheet's part of the Full EV, plus its share. It uses the existing `slots` data.
34. **Top-10 concentration line**: the summed share of the 10 cards with the largest Full-EV contributions (38.5% on
    Cardmarket in this build). It is computed on the site from `top_cards`, and explained as a measure of how
    chase-driven the pack is. Full EV only.
35. **Full card list at `/cards/`**, built from a new `cards` array in `chk.json`. It has one row per sheet entry: name,
    collector number, rarity, finish, expected copies, and per market the price (`null` = no price) and Full-EV
    contribution. Per market the contributions add up to the Full EV (tested). The page is grouped by sheet and
    sorted by collector number. Odds are shown once per sheet, above its table, because they are identical for every
    card on a sheet; this keeps about 600 rows lean (86 KB HTML, 17 KB gzipped). Each sheet has a subtotal row that
    matches the slot table. Column meanings are explained once in a list at the top instead of 600 ⓘs.
36. **Downloadable data**: `/data/chk.json` and `/data/history/chk.jsonl` are produced at build time by two Astro
    static endpoints that copy the pipeline files unchanged. They are linked from the footer, the methodology page
    ("Reproduce the numbers") and the card list, together with the GitHub repo and `pipeline/`.
37. **"No ads, no affiliate links, no sponsorship."** is stated in the footer and on the methodology page. It is true
    for v0.2.
38. **Cross-check on the methodology page**: mtg.wtf lists the same 8 CHK draft-booster configurations and weights
    (total 343,000) as MTGJSON (fetched 2026-12-10). It is described as consistency, not independent proof, since both
    probably share upstream research. A competitor review also reported PackSim's CHK EV ($12.35, median $7.51)
    close to ours ($12.37 / $7.40). packsim.com did not resolve when I tried to re-check it, so that figure is
    **not** quoted on the site.
39. Ideas approved for later (sealed price vs EV, cross-market price sanity flag, exact distribution by convolution)
    are recorded in `ROADMAP.md`, not built.

## Price sources (2026-12-10)

40. **What MTGJSON's "retail" price is.** MTGJSON's docs don't say, so it was checked by hand for Sensei's Divining
    Top (CHK 268) on 2026-12-10, against MTGJSON's values dated 2026-12-09:
    - **Cardmarket = "Price Trend"**: foil €78.80 matched the page's Price Trend exactly (30-day avg €73.23, 7-day
      €86.95, 1-day €105.45, lowest €44.99). Normal €20.71 vs Price Trend €20.88 a day later.
    - **TCGplayer = "Market Price", Near Mint**: foil $136.76 matched exactly. Normal $40.47 vs $39.90 a day later
      (listed median $40.76).
    - **Scryfall API** returned the same four values as MTGJSON, so switching to Scryfall would change nothing.
    The Cardmarket figures were read from the page by the user (the built-in browser was stuck on a Cloudflare check);
    the TCGplayer figures were read in the browser. It is a one-card check. It is documented on the methodology page
    and recorded per market as `price_basis` in `chk.json`. Consequence: the two markets use different metrics, so a
    gap between them is not purely a market difference.

## History backfill (2026-12-10)

41. **History lines are keyed by price date**, the newest price date used, not by the day the build ran. If MTGJSON
    publishes no new prices, the daily run replaces that date's line instead of adding a fake new day. Lines now also
    carry `source` (`daily` or `backfill`), `built` (the build date) and per market `priced`/`total` (coverage). The
    first v0.2 line (dated 2026-12-10, prices of 2026-12-09) is re-keyed to 2026-12-09 automatically by
    `history.normalize`.
42. **One-off backfill** (`pipeline/backfill.py`) from MTGJSON `AllPrices.json.gz` (about 150 MB, the last 90 days;
    2026-09-10 to 2026-12-09 when run). For each date, it runs `build_data.compute_market`, the same function the daily
    build uses (both EVs and the 100,000-pack simulation, same seed), with **only that day's price** per card and
    finish. Prices are never carried forward from an earlier day: a card without a price that day counts as 0, and the
    day's coverage is stored. Only dates that have prices in every market are used.
    Check: recomputing 2026-12-09 from `AllPrices` gives exactly the daily build's figures (Cardmarket EUR 5.8084 /
    3.4047, median 3.22; TCGplayer USD 12.3668 / 9.5223, median 7.40), so both files carry the same prices for that day.
    Result of the run: 90 dates (one calendar day in the window has no prices), coverage never below 589/594 entries.
43. Card list, sheets and pack odds for backfilled days come from the current `CHK.json`. CHK is a 2004 set, so these
    don't change over the window; the price data is the only thing that varies.
44. A backfilled line **never replaces a daily line**, and a daily line replaces a backfilled one. On the site the
    backfilled stretch is shaded in the sparkline, and its ⓘ says how many days were reconstructed and the lowest
    daily coverage. The sparkline's x axis is proportional to the date, so gaps in the data are visible.

## Cardmarket price guide (added 2026-12-10)

45. **Source.** Cardmarket's public daily price guide for MTG,
    `https://downloads.s3.cardmarket.com/productCatalog/priceGuide/price_guide_1.json` (downloads without login or bot
    check). Per product: `trend`, `avg1`/`avg7`/`avg30` (average sale price over the last 1/7/30 days, per Cardmarket's
    API docs), `avg`, `low`, and the same with `-foil`. **No sale or listing counts.** CHK cards are joined to it through
    MTGJSON `identifiers.mcmId`. The guide's `trend` equals the Cardmarket price we already use (MTGJSON) for 594/594
    entries on 2026-12-09, which independently confirms DECISIONS item 40 for every card, not just one.
46. **Terms: a deliberate choice by the user.** Cardmarket's General Terms and Conditions (26.11.2026) §9.1 say "The
    presentation of the trading cards and their respective prices on external websites require our prior written
    agreement" (in the API section; the download is offered "without access to the API"). §10.2 bars registered users
    from publicly reproducing platform contents without permission. The user decided to go ahead without asking first,
    given the site has no traffic yet. A permission email to contact@cardmarket.com is drafted in the conversation
    history and still to be sent. If Cardmarket objects, remove `cm_guide.py`'s output and the snapshot file.
47. **Price agreement.** Spread = (max − min of trend, avg1, avg7, avg30) ÷ trend, per sheet entry and finish. "Disagrees" =
    spread > `DISAGREE_THRESHOLD = 0.50`, i.e. the four prices differ by more than half the card's price. That was
    also the median spread on the first day (2026-12-09: 298/594 entries, 19.4% of Cardmarket full EV). Entries missing
    any of the four get no verdict rather than a guess. The indicator is a **warning only**: it never changes any EV.
48. **Sensitivity EV**: every entry valued at the median of its four prices (€5.67 vs €5.81 on 2026-12-09). Shown next
    to the Full EV so readers see whether the headline depends on which Cardmarket price is used.
49. **Daily snapshot** of the guide's rows for CHK products only (about 300 products, 12 fields, ~21 KB/day, ~8 MB/year)
    in `data/out/history/cm_guide_chk.jsonl`, keyed by the guide's own date and published at
    `/data/history/cm_guide_chk.jsonl`. Purpose: after a few weeks, test whether day-to-day changes in `avg1` reveal on
    which days a card sold. That would give an estimate of sale days, the closest legitimate thing to sales volume
    we found. Untested; see ROADMAP item 4.
50. **Optional source.** If the guide can't be downloaded or read, the build continues without it and the site says
    the check is unavailable that day. It is never a reason for the EV build to fail.
51. **TCGplayer has no equivalent check**: its public price is one Market Price per card, with no separate sale
    averages to compare against. The TCGplayer panel says so.

## Filling missing prices by conversion (added 2026-12-10, after v0.2.1)

52. **Reverses "currencies are never converted" for one case only.** A sheet entry with no price in one market takes the
    other market's price for the same card and finish, converted at the ECB euro reference rate
    (`eurofxref-daily.xml`, USD per EUR; EUR→USD multiplies, USD→EUR divides). User's decision: "not super clean but
    the best we can do", better than counting the card as 0. Rounded to the cent before use. Bulk threshold applies to
    the converted price as to any other.
53. Converted entries are not counted as "priced": coverage reads e.g. "590/594 priced · 4 converted", with an ⓘ and a
    link to the list at the bottom of the panel; `/cards/` marks them with `*`. In chk.json: `markets.*.converted_prices`,
    `cards[].converted`, `sources.fx`. If neither market has a price the entry still counts as 0 and is listed as missing.
54. If the ECB file can't be fetched, nothing is converted that day (warning in the log). The 90-day backfill applies
    the same fill with each day's own prices and that day's ECB rate from the full history file
    (`eurofxref-hist.zip`); weekends and holidays have no rate, so the latest earlier one is used. Rerun on 2026-12-10:
    every one of the 90 days now has a price (own or converted) for every entry; up to 6 TCGplayer entries were
    converted on a day, changing that day's full EV by at most $0.003. History lines record `converted` per market
    and the day's `usd_per_eur`.
55. HTTPS downloads use `certifi`'s CA bundle: Windows Python could not verify ecb.europa.eu's chain without it.

## Key figures and the bulk-threshold switch (added 2026-12-10)

56. **Key figures** after the histogram. Top-10 chase weight = sum of the 10 largest card contributions ÷ Full EV.
    Foil EV = sum of the three foil sheets' contributions (full and excl. bulk). 7- and 30-day change = latest
    history value ÷ value on the latest history day on or before (latest − N days) − 1; "n/a" if the history is too short.
    History lines now carry `ev_foil` and `ev_foil_ex_bulk` (rebuilt for the 90 backfilled days).
57. **Bulk threshold is reader-selectable: 1, 2 or 5** (`BULK_THRESHOLD_CHOICES`), the same number in each market's
    currency (€2 on Cardmarket, $2 on TCGplayer), default 2. Every choice is computed in full each day: exact EV, the
    simulation statistics (the same 100,000 simulated packs, valued once at full price and once per threshold, each
    checked against its exact EV), per-sheet terms, foil EV, and history (`ev_ex_bulk_by`, `ev_foil_ex_bulk_by`). The
    site renders every variant and a radio-button switch hides the others with CSS `:has()`: no JavaScript. Browsers
    without `:has()` (very old ones) show all three, each labelled. The methodology page's worked numbers use the default.
58. `backfill.py --days N` rebuilds only the newest N dates (testing; older lines are kept). Full runs stay the default.

## v0.3 (branch v0.3-intelligibility, 2026-12-10)

59. **First JavaScript on the site**: a ~300-byte inline script in `Base.astro` that closes an open ⓘ tip on a click or
    tap outside it, or on Esc (user request). HTML `<details>` can't do this alone. No external file, no framework; with
    JS off the tips still open and close by clicking the ⓘ. Market and bulk switches stay CSS-only.
60. Main page in plain language (average pack value, sellable value, typical pack, most packs); every tip links to a
    per-figure methodology section. Market switch shows one market at a time, Cardmarket by default.
61. **Sealed booster price** (`pipeline/pack_price.py`), so the site can compare pack value with what a pack costs.
    Cardmarket: Price Trend of the sealed product in the same daily price guide (by MTGJSON `mcmId`). TCGplayer:
    Market Price from tcgcsv.com, a free daily mirror of TCGplayer's catalogue (by `tcgplayerProductId`; its FAQ asks
    for a custom User-Agent and one sync a day, we make two requests). Optional: on failure the field is null and the
    site shows nothing. Stored per market as `pack_price` in chk.json and as a number in history. CHK on 2026-12-09:
    €25.21 vs €5.81 average pack value; $42.01 vs $12.33. Sealed prices rest on few sales; the site must say so.

## v0.4 design pass (branch claude/design-4d5708, 2026-12-10)

62. **Performance and weight budgets, enforced in CI.** `site/scripts/check.mjs` (no dependencies; `npm run check` after
    `npm run build`; workflow `site-check.yml` on every push and PR) fails on: a broken in-page or `/methodology/#…`
    anchor, a duplicate id, an ⓘ tip without its "How it's calculated" link (only "data built" is exempt), a missing
    market panel or switch rule, HTML over budget (home 110 KB, cards 215 KB, methodology 50 KB, others 30 KB), more than
    one `<script>` or over 1 KB of inline JS, any external resource or stylesheet `<link>`, raster images other than the
    favicon, more than one font or a woff2 over 35 KB, and missing footer legal text. Lighthouse targets (mobile, median
    of 3): Performance ≥ 95, Accessibility / Best practices / SEO 100, CLS ≤ 0.02.
63. **`content-visibility:auto` on the /cards/ sheet sections** (594 rows, ~6,100 elements). The browser skips style,
    layout and paint of sheets far from the viewport; `contain-intrinsic-size` estimates each from its row count so the
    scrollbar doesn't jump. Lighthouse mobile Performance on /cards/ went from a median of 89 (100/89/88, TBT 434 ms) to
    98 (5 runs 96–99, TBT 151 ms); a forced relayout costs ~7 ms instead of ~40 ms. Nothing visible changes; anchors
    and find-in-page still work.
64. **Design round 1 (Iris): tokens, header, switches, tiles, booster-price headline.** Pure CSS plus a few elements,
    no new JS, fonts or images. Tokens in `site.css`: neutral off-white / near-black greys, one accent (blue, lighter in
    dark mode), a type scale (`--t-xs` … `--t-hero`), a spacing scale (`--s1` … `--s8`), content width 960 px. Header:
    wordmark with an accent square, nav as underlined tabs. The two switches sit on one ruled bar as quiet segmented
    controls (the picked one in the accent's soft tint). Market panels lose the grey card box. Figure tiles become a
    hairline-ruled row with large tabular numbers. Each panel now opens with the **booster headline**: the return of
    opening one in large type (e.g. −77%), a sentence with price, average pack value and difference, two comparison
    bars (price in grey, pack value in the accent), and a plain caveat that the price is a collector's premium on few
    sales, with an ⓘ (measure, date, lowest offer, source link) pointing to the new methodology section `#pack-price`.
    Shown only when `m.pack_price` exists. Return = (average pack value − price) ÷ price, rounded to a whole percent.
65. **Design round 2 (Iris): charts, tables, value bar.** Charts stay inline SVG themed by CSS variables. The accent is
    the main series; the second series (mean line, sellable value line) is a dashed ink line, so the orange accent is
    retired (kept only as `--warn` for the /cards/ spread "!"). Histogram: no y-axis line or ticks, faint horizontal
    gridlines, and direct labels "Typical €x" / "Average €y" above the two lines (the legend stays). Pack value over
    time: no plot box or y-axis line, faint gridlines. Tables: no boxes; small uppercase headers over a stronger rule,
    hairlines between rows, card names in ink (accent on hover). The top-10 "Share" column gets a small inline bar
    scaled to the largest share (10 `<i>` elements). FOIL tag becomes a small accent pill. "Where the value is" bar:
    accent tints from commons (light) to rares (full), foils in ink, 2 px gaps. `text-rendering:optimizeLegibility`
    now only on `.big, h1, h2` (Pascal: costly on /cards/). /cards/ rows measure 35.3 px, so the `.sheet` size estimate
    goes from 33 to 36 px per row.
66. **Design round 3 (Iris): All cards, methodology, mobile.** /cards/: the explanation list becomes a two-column key
    under a rule, and a row of pill links jumps to each print sheet (6 links, with card counts). Methodology: 70-character
    measure, 1.7 line height, each section opened by a hairline (accent when it is the linked target), code in a quiet
    monospace chip, and a two-column numbered contents list. Mobile (≤ 600 px): nav on its own row, switch labels above
    their buttons, figure tiles in a 2 × 2 grid, 14 px chart text. The ⓘ and "See chase cards" are now ≥ 24 px tap
    targets. No page scrolls sideways at 375 px; wide tables scroll inside `.scroll`. On phones /cards/ rows average
    ~42 px (names wrap), so the `.sheet` size estimate is 44 px per row there. Fixes: the booster note was a `<p>`
    holding an ⓘ `<details>`, which the HTML parser splits (it can't nest in `<p>`), so it is now a `<div>`. Value-bar tints
    got hex fallbacks for browsers without `color-mix()`. The header `nav` rules are scoped to `header nav` so they
    don't style other `<nav>` elements.
67. **Design pass verified (Pascal).** Lighthouse mobile, median of 3: home 100, /cards/ 99, methodology 100 (before
    the pass: 100 / 89 / 100); Accessibility, Best practices, SEO 100 and CLS 0 on all three. HTML raw: home 84.7 → 95.3
    KB, cards 190.3 → 197.3 KB, methodology 37.6 → 45.9 KB; still one 300-byte script, no fonts, no images. `check.mjs`
    now also fails on a block element inside `<p>` (the parser closes the `<p>` early; this broke the booster note in R3).
68. PM review of the v0.4 design: accepted as is. Added "about 1 in N packs holds cards worth more than it costs"
    under the booster headline (`pack_price.share_packs_worth_more`, from the same 100k simulated packs, full prices).
    CHK 2026-12-10: 1 in 39 (Cardmarket), 1 in 16 (TCGplayer).
