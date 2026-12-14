# Site rulings in force (site/)

Current rules only, one bullet each, ≤ 4 lines. `(N)` = item N in `docs/decisions-history.md` (why, evidence).
A change edits the bullet in place; a new rule gets the next free number (the last is in `docs/decisions-history.md`)
and its long form goes to the history file. Never two versions of a rule.

## Basics
- Astro static site; system fonts; SVG favicon only; light/dark; Fan Content Policy text verbatim; no ads, affiliate
  links, logins, Wizards logos or card images (13, 17, 18, 37).
- **Trust:** every number has an ⓘ linking to its methodology section; every list states its order (26, 60, 83).
- **Speed:** Lighthouse mobile ≥ 90 (95 preferred), A11y/BP/SEO 100, CLS ≤ 0.02, no third-party requests; JS only
  where it helps the reader, deferred, numbers render without it. `check.mjs`: correctness checks, and a page type
  fails when its largest page is > 2× its baseline (92, 103).
- **Data:** `npm run build` fetches branch `data` into `data/full/` (falls back to the pilots); previews and test
  builds use a ~220-product sample (`MTGEV_SAMPLE=1`), main uses every product (83, 96). A preview of branch X
  uses `data-X` when it exists: X's own pipeline on that sample (`preview-data.yml`), with its own /status/.

## Structure
- Nav `Products · Methodology`, status in the footer. Landing `/` with type tiles (best 3 returns each); one
  `/products/` list (type tabs, search, sort, filter; URL holds the view; first view static, `public/products.js`
  fetches `/data/list.json` on change); product pages `/p/<id>/`; plain set pages `/s/<set>/`; methodology; status.
  `/sets/` and `/rank/` are removed, with 301 redirects (93, 95, 100).
- Lists use one row everywhere: name · set · sealed · value · return + value-vs-price bar (83).
- A `deck_box` named "Case" or "Display" is listed with Boxes & cases (102).

## Setting and figures
- **Site-wide setting:** market and bulk threshold as header radio buttons; CSS `:has()` shows one market (`.mk-<k>`)
  and one threshold (`.bk-<t>`); every variant is in the HTML. Choice stored in localStorage `mtgev` (nothing sent);
  defaults Cardmarket / 0; `?mkt=` wins on `/products/` (99, 100).
- **Lists at a threshold:** return from index `value` / `sellable_1|2|5`; ranking eligibility (sealed price and value
  ≥ 1) uses the full value, so only the order changes with the threshold (86, 101).
- **One badge for "no number" (117):** `lib/badge.ts`, the same in `products.js` (templates and rules.json labels as
  `data-badge`): grey "No price"; amber "⚠ Price not used: <reason>" with the unused price and its return struck
  through (`<s>`, "not used" for screen readers); grey "Not shown: <reason>" (market hidden, or product held back). Each
  with ⓘ and a methodology link. `illiquid` shows price and return plus the amber "No liquid market" warning (105, 107, 116).
- **Struck returns in lists (117):** the return order ranks a price not used by `unused_return` (price held to the
  usual minimum of 1), so it is not pushed to the bottom; home tiles, rank lines and medians use real returns only.
- **"Hide products without a usable sealed price"** checkbox on `/products/`, off by default, `&usable=1` (106).
- **To check (108):** grey "To check" box on product pages (each code's label and why from `rules.json`); chip "To check" on `/products/` (below).
- **Quick filters (117):** checkboxes "Only main boosters (N)" / "Only Secret Lair (N)" (rules.json `groups`; both ticked = either,
  `?group=main,secret_lair`) and "Only products to check (N)" (narrows further, `?tocheck=1`) beside the usable-price box on
  `/products/`; they combine with type, sort, search; list.json `quick` + a bit per row. Home: Main boosters tile first.
- **Bulk reminder and price dates (120):** `BulkNote.astro` states the threshold in force (words of `sayBulk`) on home, set and product
  pages, with a link to the picker; every page names each market's own price date (`prices_dates`), /status/ the source times.
- **Card tags (118):** at most two pills after a card name (`CardTags.astro`): finish (`finish_label`, else FOIL / ETCHED), then `frame`; full words in the title.
- **Rules (116):** every threshold, market name and code label is read from `rules.json` (`lib/rules.ts`: data dir, else
  `data/out/`; the build fails if missing); methodology and tips build their numbers from it; `products.js` gets them as `data-*`.
- **Shop links (111):** a "See on <market> ↗" button under the product title (the title is plain text) and card names
  link to the chosen market, new tab: by id (`pack_price.source_url`, card `mcm` / `tcg`), else a name search on that market.
