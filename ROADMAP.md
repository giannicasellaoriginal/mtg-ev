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

**Finding, 2026-12-10.** After converting at the ECB rate, TCGplayer's average pack value is 1.96× Cardmarket's
($12.37 vs $6.32). Per card the median ratio is 1.53× (quartiles 1.09× / 2.30×); cards worth €2–10 run about 2.1×,
cards under €0.50 about 1.4×. Rares are 49% of the gap. Likely causes: Near Mint-only vs mixed-condition measure,
cheaper European market for old singles, TCGplayer's price floor on cheap cards, thin trading. The main page now
carries a one-line note linking to a methodology section ("Why the two markets differ"). Next: flag individual cards
whose ratio is extreme (e.g. above 4× or below 0.5×) on `/cards/`.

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
- **Built on 2026-12-10, without waiting for permission (the user's decision; see DECISIONS 45–51).** The daily build
  downloads the guide, shows a price agreement indicator and a median-price sensitivity EV in the Cardmarket panel,
  adds a "CM spread" column (orange "!" when above the threshold) to `/cards/`, and keeps a daily CHK-only snapshot in
  `data/out/history/cm_guide_chk.jsonl`. Still to do: email Cardmarket (draft in the conversation of 2026-12-10).
- **Next (after ~2–4 weeks of snapshots):** check daily snapshots for 1–2 weeks and see whether `avg1` changes on days a card plausibly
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

### Paid sources of real sales volume (checked 2026-12-10, not verified in depth)

No free, permitted source of sales counts exists for MTG singles. Paid third-party options, all for **TCGplayer**
(none found for Cardmarket). Vendor claims below are from their marketing pages:
- **TCGAPIs** (tcgapis.com): TCGplayer sales history in 3-day buckets with `quantitySold` and `transactionCount`, 90+
  days of archive. One plan was listed at £199/month for 50,000 calls.
- **TCG API** (tcgapi.dev): a `sales_volume` field per card, refreshed daily for MTG. The page may be outdated.
- A pay-per-call "x402" endpoint listed on 402index.io offering daily TCGplayer sales volume per card.
- **eBay Marketplace Insights API**: sold items up to 90 days back, but a limited release that needs eBay's
  approval. eBay sales are a different market anyway.
Caveat before paying: TCGplayer's official API is closed to new developers and its terms forbid scraping, so these
vendors' data provenance is unclear. Ask each one how they obtain the data and what their licence lets a public site
show, before buying.

## 5. Show one mean, not two (housekeeping)

The panel shows both the exact EV and the Monte Carlo mean (simulation summary table). Useful while debugging, since
the build fails if they disagree by more than 4 standard errors, but redundant for readers. Before a later version, keep
the exact EV on the panel and move the simulated mean (with its z-score) to the methodology page's cross-check section.
