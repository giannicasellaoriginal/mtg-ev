# PLAN: what to do next (PM)

The only planning file, and the handover between chats. Rulings go to the area `DECISIONS.md` files, history to git.
Keep it short: delete an item when it is done. Effort is for one AI agent: S < 1 h, M = one session, L = several.

## State (15 Dec 2026, evening)
Everything built so far is merged and live; only `main` and `data` exist; nothing is half done. Last merged: code health, then
`case-chances` (DECISIONS 131 and six site fixes). Both Antigravity reviews and the user's notes were
gone through; what is left of them is below.

## Next, in this order (proposed to the user on 15 Dec; confirm before building)
1. **Star Trek drops, from 16 Dec (S).** After that day's daily run, look at `/upcoming/` and their product pages: the first
   products ever in "Just released". Each should say so, keep its official price until a market has a usable one, then move to
   the normal list.
2. **Two wrong explanations (S, pipeline text).** `rules.py`, `price_below_parts` "why": add that the price must also be under
   the cards' value. TCGplayer "cards without a price" count and tip: it also counts cards whose too-high price was replaced (113).
3. **Plain words (S).** "sheet with unequal weights", "Rare mythic with showcase", "The list".
4. **"Best deal in <set>" line on set pages (S).**
5. **Reader test on the live site (S), then the product page in two levels (M):** summary on top, details folded. The test (fresh
   agent, 3 tasks) says where people get stuck; measure Lighthouse speed in the same round.
6. **Around 19 Dec (S):** how much the site grows per day (546 MB on 15 Dec, "Site check" log; our guard is 650 MB).

## Launch
Checked live on 16 Dec: hosting is ready (static pages, Cloudflare puts no cap on their requests) and all 4,519 sitemap pages answer 200.
Link previews, the market in links and the report link are on branch `share-links` (DECISIONS 132).
1. **Domain (the user buys it, then S).** `mtg-ev.com` is another site doing the same thing. Proposed `mtgsealedvalue.com` (looked free on
   16 Dec; `mtgvalue.com` is taken). Then: `SITE`, brand and `og:site_name`, robots.txt, README, a redirect from pages.dev, a contact address
   next to the report link, the GitHub description and website field (still Kamigawa only), a licence (user).
2. **Being found (S, with the domain).** Google Search Console and Bing, sitemap submitted (user signs in). Visitor counts from
   Cloudflare's own domain analytics, no script on the page.
3. **Builds (user, 1 minute).** Cloudflare Free allows 500 a month; at least 219 ran from 10 to 15 Dec. Out of builds = prices stop updating.
   Dashboard, Build watch paths: include only `site/*` and `data/out/*`. Push less often.
4. **Reader test** (Next, 5) before any post. Cardmarket: ask by mail whether showing its price guide with credit is fine.
5. **Posts, by the user, one place at a time, days apart:** MTGJSON (its list of apps) and tcgcsv Discords → r/mtgfinance, early January →
   r/magicTCG and Italian/EU groups once the first corrections are in → release week of Nauctis (5 Feb 2027), with EV writers and
   video makers. Read each place's rules that day. Say it is yours, lead with a finding, not the link; answer the same day.
6. **Support:** a donation link only after the first post goes well (the Fan Content Policy allows it); no ads, no affiliate links.

## Watch (each daily run)
- The biggest price-floor lifts (124-126): for the user to judge. No caps or warnings unless they ask.
- New Secret Lair drops need rows in `pipeline/official_prices.csv` (Claude drafts, the user checks).

## Later, or when its trigger comes
- Biggest price movers (history is long enough from ~18 Dec). Own purchase price and fees on a product page.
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
