# Decisions and assumptions

Every non-obvious choice made while building mtg-ev v0.1. Newest at the bottom.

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
5. **Prices = MTGJSON `AllPricesToday`, paper, `retail`, latest date.** `normal` finish for non-foil sheets,
   `foil` for foil sheets. Cardmarket is EUR and TCGplayer is USD. The pipeline asserts these currencies. **No
   currency conversion anywhere.** Scryfall was not needed.
6. **Missing-price rule:** no price, NaN or non-positive → card is worth **0** (`MISSING_PRICE_VALUE`).
   Conservative and transparent. Coverage is shown on the site. A foil price is never borrowed from the
   non-foil price.

## Calculations

7. **Net EV constants:** `BULK_THRESHOLD = 0.50` and `FEE_RATE = 0.10`, in each market's own currency. Cards
   under the threshold are worth 0. Others are worth price × (1 − fee). These are deliberately simple, illustrative
   numbers, **not** the marketplaces' real fee schedules. Change them in `pipeline/build_data.py`.
8. **Monte Carlo:** 100,000 packs, seed 20041001 (CHK release date), NumPy `default_rng`. The same simulated
   packs are used for gross and net values. Within a sheet, cards are drawn **without replacement**
   (Efraimidis–Spirakis keys, which is exact uniform sampling for CHK's equal weights). This doesn't change the mean, only
   removes impossible duplicate commons. Colour balancing of the common sheet is **ignored**.
9. **Mean check:** the build fails if |simulated mean − analytic EV| > 4 standard errors.
10. **Histogram:** 50 log-spaced bins from min to max simulated value. The distribution is strongly right-skewed,
    so linear bins would put nearly everything in the first few bins.
11. **Reference values** for P(value > x): 1, 2, 5, 10, 20, 50 in each market's currency.
12. **Top cards** are ranked by gross contribution, per (card, finish). A foil and a non-foil of the same card are separate rows.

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

