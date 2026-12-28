# Site rulings in force (site/)

Current rules only, one bullet each, ≤ 4 lines. `(N)` = item N in `docs/decisions-history.md` (why, evidence).
A change edits the bullet in place; a new rule gets the next free number (the last is in `docs/decisions-history.md`)
and its long form goes to the history file. Never two versions of a rule.

## Basics
- Astro static site; system fonts; SVG favicon only; light/dark; Fan Content Policy text verbatim; no ads, affiliate
  links, logins, Wizards logos or card images (13, 17, 18, 37).
- **Trust:** every number has an ⓘ that explains it and links to its methodology section; every list states its order (26, 60, 83).
- **Speed:** Lighthouse mobile ≥ 90 (95 preferred), A11y/BP/SEO 100, CLS ≤ 0.02, no third-party requests; JS only
  where it helps the reader, deferred, numbers render without it. `check.mjs`: correctness checks, and a page type
  fails when its largest page is > 2× its baseline (92, 103).
- **Data:** `npm run build` fetches branch `data` into `data/full/` (falls back to the pilots); previews and test
  builds use a ~220-product sample (`MTGEV_SAMPLE=1`), main uses every product (83, 96). A preview of branch X
  uses `data-X` when it exists: X's own pipeline on that sample (`preview-data.yml`), with its own /status/.
- **Site size (user):** product, card, set and history files are not copied into the site: pages link them on GitHub's
  `data` branch (`lib/links.js`), old `/data/` addresses redirect. The value-over-time dots have no hover text.

## Structure
- Nav `Products · Upcoming · Methodology`, status in the footer. Landing `/` with type tiles (best 3 returns each); one
  `/products/` list (opens on All; tabs, sort, filter; URL holds the view; first view static, `scripts/list.ts`
  fetches `/data/list.json` on change); product pages `/p/<id>/`; plain set pages `/s/<set>/`; methodology; status.
  `/sets/` and `/rank/` are removed, with 301 redirects (93, 95, 100).
- **Shared links (132):** every page has Open Graph tags, one preview image (`public/og.png`: no name, no card art) and a canonical link to
  itself. `?mkt=usd` is in the address of every page with figures while TCGplayer is chosen, so a copied link opens on it. A product's
  description has its figures with their price dates. Capitals in an address lead to the page (404.astro).
- **Report link (132):** the footer's first line opens a GitHub issue with the page filled in.
- **One search box:** the header's (home: in the page). It suggests products and sets, each with its type and set; the arrow keys
  move through them. On `/products/` and `/upcoming/` it filters the list instead (`?q=`).
- **One fact per line (user):** a paragraph that states several facts puts each on its own line (`.ln`, site.css), as in the verdict.
- **Said once, in plain words (user):** a product page gives a fact once near the top (one price date; the sealed price's own only when
  it differs; both markets' dates and the MTGJSON version at the end); a chart's legend doesn't repeat its labels. No trade words
  (chase, sellable, sheet, sfc/dfc): slot names become plain words in `slotLabel` (`lib/products.ts`).
- **Words of the list:** the sentence above it and the sort control
  ("Price: low to high ⇅": the direction in force; choosing it again flips it) have their words in `lib/listrow.ts`.
- Lists use one row everywhere: name · set · sealed · value · return + value-vs-price bar (83). At ≤ 600 px the same table, by CSS only,
  is two lines a row: name and return, then set, "Sealed …", "Value …" and badges; never a horizontal scroll. The list's controls are there one row each, scrolling sideways with a faded edge, so the first result is at most ~450 px down.
- **Set page order:** per type group: priced products, cheapest first; then price not used, no price, not shown; A–Z (83).
  Headline shows the main pack and the best return in the set per market and bulk threshold.
- **Product verdict extras:** containers of repeated identical parts show the implied unit price vs buying one part separately;
  a collapsed client-side calculator lets the reader check their own purchase price and selling fees against the chosen bulk threshold.
- **Biggest movers (home):** `/` shows top 5 7-day average-card-value risers and drops per market from daily history (usable sealed price, ≥ 5 in currency).
- A `deck_box` named "Case" or "Display" is listed with Boxes & cases (102).

## Setting and figures
- **Site-wide setting:** market and bulk threshold as header radio buttons; CSS `:has()` shows one market (`.mk-<k>`)
  and one threshold (`.bk-<t>`); every variant is in the HTML. Choice stored in localStorage `mtgev` (nothing sent);
  defaults Cardmarket / 0; `?mkt=` wins on every page, and is stored if nothing was (99, 100, 132). At ≤ 600 px the header is two rows and the radios are behind a
  button that shows the choice (a `<details>`, works without JS); its open panel pushes the page down, never covers the title.
- **Lists at a threshold:** return from index `value` / `sellable_1|2|5`; ranking eligibility (sealed price and value
  ≥ 1) uses the full value, so only the order changes with the threshold (86, 101).
- **Every value figure follows the threshold (128):** also foil value, top-10 weight (the same 10 cards, those under it add 0), slot cards and
  average, history chart; "–" when the data lacks the figure, never the one of 0. Fixed on purpose: card and sealed prices, the inputs of a
  hidden market. An amount of threshold has its currency (€0 / $0).
- **Collector's note (129):** product pages with `pack_era` show rules.json's sentence above the bulk reminder, linking to `/methodology/#not-shown`.
- **One badge for "no number" (117):** `lib/badge.ts`, the same in `scripts/list.ts` (markup in `lib/listrow.ts`, rules.json labels as
  `data-codes`): grey "No price"; amber "⚠ Price not used: <reason>" with the unused price and its return struck
  through (`<s>`, "not used" for screen readers); grey "Not shown: <reason>" (market hidden, or product held back). Each
  with ⓘ and a methodology link.
- **Struck returns in lists (117):** the return order ranks a price not used by `unused_return` (price held to the
  usual minimum of 1), so it is not pushed to the bottom; home tiles, rank lines and medians use real returns only, and the home page never shows an unusable price (checked).
- **"Hide products without a usable sealed price"** checkbox, ticked from the start on `/products/` (user), not on
  `/upcoming/` (no market price yet); `&usable=0` shows all. Tab counts follow it; the sentence says how many are hidden, with "Show them" (106).
- **To check (108):** grey "To check" box on product pages (each code's label and why from `rules.json`).
- **Quick tabs (117):** "Main boosters", "Secret Lair" (rules.json `groups`) and "To check" (with its ⓘ) are the first tabs of `/products/`, in a
  "Quick" row apart from the "Type" row, each
  one tab at a time like a type (`?type=main|secret_lair|to_check`; old `?group=`, `?tocheck=1` open the same tab); list.json `quick`
  + a bit per row. Home: Main boosters tile first, linking to its tab.
- **Bulk reminder and price dates (120):** `BulkNote.astro` states the threshold in force (words of `sayBulk`) on home, set and product
  pages, with a link to the picker; every page names each market's own price date (`prices_dates`), /status/ the source times.
  A null date is never replaced by another: the market reads "Not shown" with the label of `price_date_unknown`.
- **Card tags (118):** at most two pills after a card name (`CardTags.astro`): finish (`finish_label`, else FOIL / ETCHED), then `frame`; full words in the title.
- **Rules (116):** every threshold, market name and code label is read from `rules.json` (`lib/rules.ts`: data dir, else
  `data/out/`; the build fails if missing); methodology and tips build their numbers from it (old data without the old-pack dates: the page leaves the year out); the list's script gets them as `data-*`.
- **Methodology (130, user):** `/methodology/` is for a player: six sections, at most 900 words, no example figures, no repo talk; the
  ⓘ links use only its ids (`check.mjs` fails a link without one). Formulas and edge cases: `docs/methodology.md`, linked at its end. A
  detail that only a tip needs stays in the tip.
- **Upcoming products (121):** own page `/upcoming/` (the `/products/` list code and script, `data-src|base`; data `/data/upcoming.json`);
  never on `/products/`, set pages (one line "N upcoming products in this set →"), tiles or rank lines. Sealed = official price; value and return
  are floors: "≥" (sr "at least") plus the grey Estimate pill, per bulk threshold; ranked among upcoming only. Grey tag "Upcoming" / "Just
  released" (`stage`) by the name. Home "Coming soon" (6 rows). Product page: banner, `UpcomingVerdict` / `UpcomingPanel`, "See on Secret
  Lair store" (EU on Cardmarket, US on TCGplayer), no chart, chances, rank or market link; listed-only products: banner and "Contents not published yet".
- **Shop links (111):** a "See on <market> ↗" button under the product title (the title is plain text). A card name links to its exact
  Scryfall printing (`/card/<set>/<number>` from the card row), then a small ↗ links to the chosen market, new tab, `rel="noopener noreferrer"`:
  by id (`pack_price.source_url`, card `mcm` / `tcg`), else a name search on that market.
