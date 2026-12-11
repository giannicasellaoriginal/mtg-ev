# Decisions: the rulings that apply today

Short and current. Every ruling cites its item in `docs/decisions-history.md` (the full record, with measurements
and reasons). New rulings: add them here with the next number (98, 99…) and, if long, the detail in the history file.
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
  both markets: no cheapest current offer, or it is > 3× the price; replaces `no_offers`, 104); `markets_disagree` (the two markets > 10× apart: neither used);
  `price_below_parts` (under half the price of its sealed parts and under its card value) (87, 97, 104).
- **Price checks compare a product only with identical products inside bundles,** never with "similar" products
  (user, 2026-12-11; ROADMAP v0.8b).

## Data and platform
- `data/out/` on main: CHK, the 14 pilots, `status_all.json`, `data_sha.txt` (78, 91). Full output: orphan branch
  `data`, one commit force-pushed daily (78); one card table in 256 shards, Windows-safe file names (79).
- **Daily job** `daily.yml`, 12:30 UTC or by hand: tests, CHK + pilots, `--all`, publish `data`, then commit main (91).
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
  threshold); product pages `/p/<id>/`; plain set pages `/s/<set>/`; methodology; status. `/sets/` sort pages and
  `/rank/` are removed with redirects in the v0.8 build. Sketch approved by the user 2026-12-11.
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

104. **Liquid market (user, 2026-12-11: "a rule for a liquid market, when the cheapest listing is comparable with the
    price trend"):** a sealed price is used only if the market shows a cheapest current offer (`low`) and it is at most
    **3×** the price (`price_sanity.MAX_LOW_PER_PRICE`, one constant; the 3 is also in the methodology and /status/
    texts). Code `illiquid`, both markets, after `price_far_below_value`, before `markets_disagree`; replaces
    `no_offers`. A cheapest offer far *below* the price is not a rule. Evidence and counts: history 104.
99. **v0.8 settings (user, 2026-12-11, answers to PM's questions):** market and bulk threshold are one site-wide
    setting in the header, applied to every value and return incl. lists, and **remembered between visits** in the
    reader's own browser (localStorage, no cookie, nothing sent); defaults Cardmarket / 0. **Set pages stay** as plain
    lists. The landing page keeps the "typical booster pack returns X%" line under the one-sentence explanation.
98. **Workflow (PM3, 2026-12-11):** agents on branches in the main checkout, sequentially (worktree setup and junctions
    cost more than they saved); delete each branch after merging; `scripts/refresh_live.sh`; this file split into
    current rulings (here) and `docs/decisions-history.md`.
