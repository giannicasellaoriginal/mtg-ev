# Decisions: the rulings that apply today

Short and current. Every ruling cites its item in `docs/decisions-history.md` (the full record, with measurements
and reasons). New rulings: add them here with the next free number and, if long, the detail in the history file.
When a ruling changes, edit it here; never leave two versions.

## Values and prices
- **Prices:** MTGJSON `AllPricesToday`, paper retail: Cardmarket = Price Trend (EUR), TCGplayer = Market Price, Near
  Mint (USD); the two measures differ (5, 40). Finish looked up exactly: normal / foil / etched (69).
- **Missing card price:** the other market's price for the same card and finish, converted at the day's ECB rate,
  listed as converted; else 0. A market whose unpriced share of value is over 10% is not shown (52–54, 70).
- **No fees** of any kind (23). **Bulk threshold** chosen by the reader: 0, 1, 2 or 5 in the market's currency, default
  0 (= every card counts); every variant is computed daily (57, 76). Return = (sellable value at the threshold −
  sealed price) ÷ sealed price (76).
- **Engine** (`pipeline/products/`): values every MTGJSON paper sealed product through its `contents` tree; online
  products and products with no cards are out of scope (74, 77). Exact expected value; draws without duplicates use
  exact successive-draw inclusion probabilities (80). Monte Carlo 100,000 draws per product, pooled copies for boxes
  and cases (77); the build fails a product whose simulated mean is > 4 standard errors from the exact value (9).
- **Decks** count every listed card incl. the display commander; tokens and non-cards count 0 (71). Unweighted
  `variable` contents: equal chances, flagged on the page (73).
- **Held back (quarantine):** a product failing a check is published with its reason and no numbers (74, 77).
- **Independent reference:** Quinn's `pipeline/verify/` (written without reading the engine) must agree with the
  engine on the 14 golden pilots; sample check 33/33 (80, v0.6).
- **Sealed prices:** Cardmarket guide trend (`mcmId`), TCGplayer Market Price via tcgcsv (61). A price that is clearly
  not real is **not used**: shown struck-through with its reason, no return computed, card value unchanged (87, 90).
  Rules, in order: `price_under_1`; `price_far_below_value` (cards worth ≥ 10× the price); `illiquid` (no liquid market,
  both markets: no cheapest current offer, or it is > 3× the price; replaces `no_offers`, 104; since 107 a **warning**:
  the price is used); `markets_disagree` (the two markets > 10× apart: neither used);
  `price_below_parts` (under half the price of its sealed parts and under its card value) (87, 97, 104, 107).
- **Price checks compare a product only with identical products inside bundles,** never with "similar" products
  (user, 2026-12-11; ROADMAP v0.8b).

## Data and platform
- `data/out/` on main: the 14 pilots (the CHK booster pack among them), `status_all.json`, `data_sha.txt` (78, 91). Full output: orphan branch
  `data`, one commit force-pushed daily (78); one card table in 256 shards, Windows-safe file names (79).
- **Daily job** `daily.yml`, 12:30 UTC or by hand: tests, pilots, `--all`, publish `data`, then commit main (91).
  `--all` failing never blocks main (78).
- **Site data:** `npm run build` fetches `data` into `data/full/` (falls back to the pilots) (83). Branch previews and
  test builds use a ~220-product sample; main always uses every product (96).
- Composition text is generated from the data only, never hand-written (85, 88).

## Site
- Astro static site; system fonts; SVG favicon only; light/dark; Fan Content Policy text verbatim; no ads, affiliate
  links, logins, Wizards logos or card images (13, 17, 18, 37).
- **Trust:** every number has an ⓘ linking to its methodology section; every list states its order (26, 60, 83).
- **Speed rule (92, replaces the budgets of 62):** Lighthouse mobile ≥ 90 (95 preferred), A11y/BP/SEO 100, CLS ≤ 0.02,
  no third-party requests; JavaScript allowed where it helps the reader, deferred, numbers render without it;
  `check.mjs` keeps correctness checks and flags a page type whose largest page doubles.
- **Structure (93):** landing page `/`; one `/products/` list (type tabs with counts, search, market, sort, bulk
  threshold); product pages `/p/<id>/`; plain set pages `/s/<set>/`; methodology; status. `/sets/`, its orders,
  `/rank/` and set-page orders were removed in the v0.8 build, with 301 redirects (100). Sketch approved 2026-12-11.
- Lists use the same row everywhere: name · set · sealed · value · return + value-vs-price bar (83).

## Sources and terms
- Cardmarket's terms ask for written agreement to show prices; the user chose to proceed without it while the site has
  no traffic; if Cardmarket objects, remove its output (46). tcgcsv: custom User-Agent, one sync a day, ≥ 100 ms
  between requests (61, 77). MTGJSON credited (18).

## Process
- **Team (94):** PM; Builder (site design + speed); Reader (fresh-eyes tester of each preview); Ada (data) and Quinn
  (verifier) on call. Agents work one at a time on a branch in the main folder (no worktrees unless two must run at
  once); branches are deleted after merge (98).
- The user sees a preview link with a 3-line "what to look at" list at each round (sketch, build, polish) (94).
- "Done" = visible and checked on the live site; `bash scripts/refresh_live.sh` re-runs the daily job and checks the
  live counts (98).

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
