# Roadmap

Ideas the user has approved for later, not built yet. Each entry has enough context to start from scratch. They came
out of a review of competing MTG EV sites (PackSim, TableTopMeta, SpellBook Finance, Worth the Rip, MTGBAN,
The Expected Value, MTGGoldfish) during v0.2.

## 1. Sealed pack price vs EV

This is the feature most competitors centre on. For each market, without converting currencies, show:
- the price of a sealed CHK draft booster;
- the EV/price ratio, for both Full EV and EV excluding bulk;
- the chance a pack is worth more than its price. That comes from the existing simulation: P(pack value > price),
  the same calculation as the "Chance a pack is worth more than…" table;
- the "crossover price": the sealed price at which EV = price.

**First step (open question):** find out whether a free, licensable source has CHK sealed booster prices for both
Cardmarket (EUR) and TCGplayer (USD). This hasn't been checked. MTGJSON has sealed product data (`sealedProduct` in
set files), but whether it has usable prices for this product hasn't been checked either. If no clean source exists,
don't build it; and never mix in a converted price.

## 2. Cross-market price sanity flag

Thinly traded old foils are where single-card prices most often go wrong, and one bad price can move the EV.
Without converting currencies:
- for every card priced in both markets, compute the ratio EUR price / USD price;
- compare it with the set's median ratio;
- flag cards far outside it (for example more than 3× or less than 1/3× the median ratio; the threshold is still to
  be decided) as "markets disagree" in the `/cards/` list;
- optionally, show how many cards are flagged.

The flag is a warning to readers, not a correction: the EVs keep using each market's own price.

## 3. Exact distribution by convolution (optional, not needed now)

The user wants this kept as a future option. Today, percentiles, tail chances and the histogram come from a
100,000-pack Monte Carlo simulation. They could be computed exactly instead:
- Pack value is a sum of card values. On a 1-cent grid there is no binning error, because prices are quoted to the
  cent. The pack's probability mass function is the mixture, over the 8 pack configurations, of the convolution of
  the slot pmfs.
- Compute it by FFT (multiply the characteristic functions): O(N log N) with N ≈ 1e5 grid points.
- Cards are drawn without replacement within a sheet. That can be made exact with a per-sheet bivariate generating
  function, ∏ᵢ (1 + x·z^{vᵢ}): take the coefficient of x^k with a dynamic program. Or accept the with-replacement
  approximation, whose effect is negligible here.
- Benefit: exact percentiles and tail probabilities. For example, with 1e5 simulated packs, P(> €50) ≈ 0.275% has
  about ±6% relative error. The "simulated" caveat on the site would go away.
- Keep the Monte Carlo as a published cross-check, like today's simulated-mean-vs-exact-EV check.

## 4. How much of the EV rests on thin or stale prices

The user wants readers to see how much of the EV comes from cards whose price may not reflect real trading (old
foils and other thinly traded cards). Suggested for when the site's design is reworked.

**What data exists.** MTGJSON gives one price per card, finish and day, with no sales volume or listing counts.
Source check (2026-12-10); items marked *unverified* were seen only second-hand because the official pages block
automated reading:
- **Scryfall**: price fields only (usd, usd_foil, eur, eur_foil, tix, usd_etched). No volume.
- **TCGplayer**: its Market Price is compiled from recent sales, but no sale counts are published. The official API
  is closed to new developers, and sales history is only available by scraping, which its terms forbid.
- **tcgcsv.com**: a third-party mirror of TCGplayer API prices, updated daily. It lists no listing or sale counts
  and states no terms. The low/mid/high/market spread per card could still serve as a thinness proxy.
- **Cardmarket price guide download (best lead)**: since Oct 2024 Cardmarket offers the price guide "to all users
  on the website", "without access to the API" (Cardmarket news post, 28.10.2024), at
  cardmarket.com/en/Magic/Data/Price-Guide. *Unverified*: by its API docs the guide has avg1 / avg7 / avg30 (average
  sale price over the last 1, 7 and 30 days), trend and low, with foil variants. That gives no counts either, but
  an empty avg1 or avg7 would mean no sale in that window. Saved daily, that becomes a real activity measure ("days
  with a sale in the last 30"). To check: is the download public or login-only, the exact fields, the terms of use
  for showing derived figures on a website, and whether a GitHub Actions runner can download it (the page sits
  behind a Cloudflare bot check).
- **CardTrader API** (*unverified*): reportedly free with an account token, and its marketplace listings carry
  quantities (supply, not sales). Terms not checked.
- **Card Kingdom**: third-party code reads `qty_retail` / `qty_buying` from a Card Kingdom price list, but no
  official public endpoint was found.

**Cardmarket price guide test (2026-12-10).** The user downloaded `price_guide_1.json` (version 1, created
2026-12-09, 130,794 products; kept locally in `humancontribution/`, which git ignores because the redistribution terms
are unknown). Fields per product: `avg`, `low`, `trend`, `avg1`, `avg7`, `avg30`, plus the same with `-foil`.
No sale or listing counts. Results on CHK, joined through MTGJSON `identifiers.mcmId`:
- All 594 sheet entries are in the guide, and MTGJSON's Cardmarket price equals the guide's `trend` (or
  `trend-foil`) for 594/594. This confirms our Cardmarket price is Cardmarket's Price Trend, and is worth stating on
  the methodology page.
- `avg1`, `avg7` and `avg30` are filled for every CHK entry, including all 307 foil entries of this 2004 set. So an
  empty `avg1`/`avg7` does NOT mark "no sale". Cardmarket evidently fills these fields some other way, and from one
  file we can't tell how. Across the whole file `avg1 == avg` happens slightly more often than `avg7 == avg` (17.6% vs
  12.0% non-foil; 21.4% vs 6.1% foil), which hints at a fallback but proves nothing.
- **The file downloads without a browser** (checked 2026-12-10): `https://downloads.s3.cardmarket.com/productCatalog/priceGuide/price_guide_1.json`
  is served from Amazon S3/CloudFront with no bot check, ~26.8 MB, about 0.7 s, `Last-Modified` ~00:36 UTC daily
  (MTG is `price_guide_1`; the 1 is presumably the game id). A GitHub Actions job can fetch it. Before automating,
  check Cardmarket's terms for this download. If allowed, keep only the CHK rows (594 entries, a few KB) per day in the repo,
  never the full file.
- **On hold pending Cardmarket's written permission** (decided 2026-12-10). Cardmarket's General Terms and Conditions
  (26.11.2026; English translation, German version binding) say nothing specific about the price guide download, but
  §9.1 (API use) states: "The presentation of the trading cards and their respective prices on external websites
  require our prior written agreement", and §10.2 bars registered users from publicly reproducing platform contents
  without permission. Plan: the user emails contact@cardmarket.com asking for written agreement covering (1) the
  Cardmarket Price Trend values the site already shows via MTGJSON and (2) daily download of the price guide with
  publication of derived figures (not the file). Build nothing from the price guide until a written yes arrives;
  record the answer in DECISIONS.md.
- Next step if pursued: save the file daily for 1–2 weeks and see whether `avg1` changes on days a card plausibly
  didn't sell, or find Cardmarket's own definitions of these fields (the download page may state them).
- Usable now as a **price agreement** indicator, needing no volume data: per card, how far apart `trend`, `avg1`,
  `avg7` and `avg30` are. For example Shizo, Death's Storehouse: trend 19.93 but avg1 11.50. A large spread means a
  noisy price. EV share from cards whose four measures differ by more than X% is simple to explain. `low` is less
  useful: the median low/trend ratio is 0.21, likely because `low` includes any condition and language.

If the Cardmarket download checks out, prefer it to the proxies below for Cardmarket. Otherwise the metric has to
rely on proxies we can compute and explain:
- **Flat price streak.** Using MTGJSON `AllPrices` (about 90 days of daily prices), count the days since each
  card's price last changed. A market price that stays identical for weeks suggests few or no recent sales. This is
  a hypothesis: check it on CHK data first, and choose the cut-off (for example 14 or 30 days) from the observed
  distribution, not by guessing.
- **Jumpiness.** The largest day-to-day change in the window. A price that jumps 2× and back points to a thin
  market.
- **Markets disagree.** The cross-market ratio check from item 2.

**How to show it simply** (several options, from easiest to read):
1. **One sentence plus a split bar per market**, for example: "31% of this pack's EV comes from 9 cards whose
   prices look thin." The bar splits EV into "well-supported / thin / stale", and an ⓘ explains each rule.
2. **A sensitivity range**: EV recomputed with the flagged cards set to 0 (or capped), shown as "EV €5.81; €4.90
   without the 9 doubtful prices". This answers "how much should I trust this number?" in the reader's own units.
3. **A per-card ⚠ marker** in `/cards/` and the top-cards table, with the reason in its ⓘ (for example "price
   unchanged for 41 days" or "Cardmarket and TCGplayer disagree 4×").
4. **Cheap first step that needs no history**: the share of EV that comes from foils, which are usually the
   thinnest markets. Label it as a rough indicator, not a liquidity measure.

The flags must never silently change the headline EV. They are shown next to it, and the rules and cut-offs go in
the methodology page and `DECISIONS.md`.
