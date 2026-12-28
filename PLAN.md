# PLAN: what to do next (PM)

The only planning file, and the handover between chats. Rulings go to the area `DECISIONS.md` files, history to git.
Keep it short: delete an item when it is done. Effort is for one AI agent: S < 1 h, M = one session, L = several.

## State (28 Dec 2026)
Branch `upcoming-and-fixes` holds: upcoming `just_released` quarantine fix + new/unpriced cards in upcoming card tables + clearer two-stage banner/verdict; `price_below_parts` and TCGplayer unpriced-card explanations fixed; set-page "Best deal in `<set>`" line; `to_check` thresholds de-noised (`10×` / `3×`); `missing_official_prices` tracked in `status.json` and `/status/`; container unit-price comparison + collapsed own-price/fee calculator on product pages; 7-day biggest movers on `/`.

## Next, in this order
1. **Review & merge `upcoming-and-fixes` (S):** check preview at `https://upcoming-and-fixes.mtg-ev.pages.dev`, then merge and run `refresh_live.sh` so live `data` gets the upcoming fixes and `missing_official_prices`.
2. **Add missing Secret Lair bundle URLs to `official_prices.csv` (S):** `/status/` now lists any upcoming/just-released Secret Lair drops or bundles lacking rows (8 Star Trek + Marvel Doomsdrop bundles on 27 Dec).
3. **Reader test on the live site (S), then the product page in two levels (M):** summary on top, details folded. The test (fresh agent, 3 tasks) says where people get stuck; measure Lighthouse speed in the same round.
4. **Monitor site size growth (S):** 546 MB on 15 Dec ("Site check" log; guard 650 MB).

## Launch
Checked live on 16 Dec: hosting is ready (static pages, Cloudflare puts no cap on their requests) and all 4,519 sitemap pages answer 200.
Link previews, the market in links and the report link are live (DECISIONS 132).
1. **Domain (the user buys it, then S).** `mtg-ev.com` is another site doing the same thing. Proposed `mtgsealedvalue.com` (looked free on
   16 Dec; `mtgvalue.com` is taken). Then: `SITE`, brand and `og:site_name`, robots.txt, README, a redirect from pages.dev, a contact address
   next to the report link, the GitHub description and website field (still Kamigawa only), a licence (user).
2. **Being found (S, with the domain).** Google Search Console and Bing, sitemap submitted (user signs in). Visitor counts from
   Cloudflare's own domain analytics, no script on the page.
3. **Builds.** Cloudflare Free allows 500 a month; at least 219 ran from 10 to 15 Dec. Since 16 Dec it builds only when `site/*` or `data/out/*`
   change (the user set Build watch paths). Still push less often: out of builds = prices on the site stop updating.
4. **Reader test** (Next, 4) before any post. Cardmarket: ask by mail whether showing its price guide with credit is fine.
5. **Posts, by the user, one place at a time, days apart:** MTGJSON (its list of apps) and tcgcsv Discords → r/mtgfinance, early January →
   r/magicTCG and Italian/EU groups once the first corrections are in → release week of Nauctis (5 Feb 2027), with EV writers and
   video makers. Read each place's rules that day. Say it is yours, lead with a finding, not the link; answer the same day.
6. **Support:** a donation link only after the first post goes well (the Fan Content Policy allows it); no ads, no affiliate links.

## Watch (each daily run)
- The biggest price-floor lifts (124-126): for the user to judge. No caps or warnings unless they ask.
- New Secret Lair drops need rows in `pipeline/official_prices.csv` (Claude drafts, the user checks).

## Later, or when its trigger comes
- **Upcoming lifecycle upgrades:** (a) pre-MTGJSON `pipeline/announced.csv` for day-of-announcement drops that auto-retire once MTGJSON adds the UUID; (b) per-market reprint-floor fallback when one market (e.g. TCGplayer) prices a just-released drop before the other (Cardmarket).
- **Price history (`2026-12-10..2026-12-14`):** Cardmarket guide and tcgcsv have no historical API; decide whether to keep pre-Dec-15 lines as-is (honest record), trim them so all charts start Dec 15 under current rules, or add MTGJSON card-value-only `"backfill"`.
- **Cardmarket sealed-price roof / placeholder guard:** Cardmarket omits `avg30`/`avg7` on sealed products (only long-window `avg` exists, which can lag appreciating vintage boxes); revisit only if Cardmarket adds `avg30` for sealed or via cross-market confirmation.
- **Tighter `MAX_MARKET_RATIO`:** `10 → 5` would reject 13 more disagreeing prices (review examples first).
- Price checks against identical products; exact chances instead of simulated ones (both optional).
- **Third price source:** first a rule 8 proposal (which source, currency, how a missing price converts, "markets disagree" with
  three), then a market table in the pipeline. Mind the page size: a market adds a panel × 4 thresholds to every page.
- **Next rule comparing products:** apply such rules before files are written (`build_rules.py` rewrites them today).
- **Second official-price store:** source label and market per row in `official_prices.csv`, not "Secret Lair store" in code.
- **First outside contributor:** Linux/macOS paths in the two scripts; data branch and project names as settings.

## Decided against (do not propose again)
- `index.json` so lists skip the product files (reading them is ~1 s of a 130 s build); a rule registry, typed world or packaging;
  merging `verify/` helpers with the engine's (its independence is the point); loosening `check*.mjs`; merging the Upcoming and
  Product panels.
- Fewer hidden variants in the HTML (switching is instant, 33 KB a page); custom bulk values; hover on the value-over-time chart.
- A warning on old or rarely traded products: the earlier one was removed by the user; recommended against again on 15 Dec.
- User: no special handling of odd products at the top of lists; Secret Lair bonus cards stay
  as they are; Land Stations and 35 old decks without contents are skipped.
