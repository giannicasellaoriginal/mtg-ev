# Roadmap

Goal: for every paper MTG sealed product, a trustworthy page (value, distribution, sealed price, return) and one
simple way to find and compare products. Static, fast, trust first, no human in the loop. Rulings in `DECISIONS.md`.

## Done
- **v0.1–v0.4** CHK booster page: EV, simulated distribution, both markets, methodology per figure, sealed price,
  clean-data design.
- **v0.5** Engine for any product (sheets, flags, cross-set cards, `contents` tree), quarantine, independent
  reference (Quinn), 14 pilot pages.
- **v0.6** Every sealed product valued daily (4,112; decks, Secret Lairs, boxes, bundles included), `data` branch,
  `/status/`.
- **v0.7** (tag pending) Exact multi-draw model; a page per product with pack composition; set pages, search,
  sitemap; rankings; implausible sealed prices not used, with the reason shown.

## Next
- **v0.8 Navigation** (DECISIONS 92–94). Sketch approved by the user 2026-12-11 ("much better"). Build round:
  remove `/sets/` sort pages, set sort variants and `/rank/` (redirects); **bulk threshold switch on every page**
  (lists and landing too, since it changes every value and return; remembered across pages); "Sort and filter" toggle
  on mobile; fixes from the sketch ("Show 0 more", deck cases under Boxes, no-JS search fallback to /sets/); speed
  checks rewritten per DECISIONS 92; Reader pass; one full-data build; Lighthouse once.
- **v0.8b Price checks against identical products only** (user 2026-12-11: compare only with the same product inside
  a bundle, never with "similar" products, which would be guessing). Container vs its parts is done
  (`price_below_parts`, DECISIONS 97). Add the other direction as a warning: a product priced far below its share of
  a container holding identical copies (one deck vs the Duel Deck pair or display ÷ n; one pack vs box ÷ packs).
  Ada designs, Quinn checks.
- **v0.9 Movers** (from ~2026-12-18, needs 7 days of history): biggest return changes, as a sort/tab of `/products/`.
- **v1.0 Trust extras**: thin-price indicator (B3), cross-market flags (B1), history for every product.

## Smaller items
- **B1. Cross-market flag.** TCGplayer is ~1.96× Cardmarket after conversion (typical card 1.53×, quartiles
  1.09–2.30×; measured on CHK, 2026-12-10). Flag cards above 4× or below 0.5×; a warning only, values unchanged.
- **B2. Exact distribution by convolution** (optional): exact percentiles and tails instead of Monte Carlo
  (P(> €50) has ~±6% relative error at 100k packs); keep MC as a cross-check.
- **B3. Value resting on thin prices.** No free sales counts exist; paid volume sources need the user's OK. Proxies:
  spread between Cardmarket avg1/avg7/avg30/trend/low, flat-price streaks, jumpiness, B1. Show as one sentence + bar;
  never change the headline value. Revisit after 2–4 weeks of daily guide snapshots.
- Out of scope (268 products): online-only (MTGO) and products with no cards (accessories, dice).
- Known gap: Cardmarket has no case prices; TCGplayer sealed prices are thin for many products.
