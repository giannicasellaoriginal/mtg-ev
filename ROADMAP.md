# Roadmap

Status: v0.6 live (2026-12-10): every sealed product valued daily (4,096 shown, 16 held back, see /status/), full output on the `data` branch; 14 pilot pages; CHK home.
Next: **v0.7 whole-site structure** for ~4,000 products (Part A2.3), after the multi-draw model fix and data size cuts. Smaller items in Part B.

## Part A. All MTG products

Goal: for every sealed MTG product, the same trustworthy page CHK has today (value, distribution, price, return),
plus indexes that let readers compare products. Same constraints: static, fast, trust first, no human in the loop.

### A1. What we are up against (measured 2026-12-10 on MTGJSON AllPrintings + today's price files)

| # | Challenge | Numbers | Plan |
|---|---|---|---|
| C1 | Many pack models | 885 sets; 208 have random-pack data (117/121 expansions, 30/33 masters, 25/26 core). 3,498 pack configs, 4,600 sheets. Types: draft 136, collector 52, prerelease 52, play 20, set 18, jumpstart 10… | One generic engine. Supported booster types allow-listed and grown step by step. |
| C2 | Sheet rules CHK never needed | sheet flags: `foil` 1,465, `fixed` 761, `allowDuplicates` 241, `balanceColors` 169 | Implement each flag with a test. `balanceColors` changes the spread, not the slot EV; we document how we approximate it. |
| C3 | Cards from other sets on a sheet (The List, Special Guests, bonus sheets) | e.g. MKM play booster has a `theList` sheet | Global card + price index from AllPrintings / AllPrices, not per-set files. |
| C4 | Composite products | 4,380 sealed products, almost all with a `contents` tree: refs to decks 2,209, sealed 2,019, packs 1,205, cards 501, other 857, variable 74 | Recursive evaluator: box = N packs (+ toppers), bundle = packs + cards, case = N boxes, deck = fixed list, `variable` = weighted choice, `other` (dice, etc.) = 0, stated. |
| C5 | Sealed prices | Cardmarket guide covers 533/584 packs, 288/296 boxes, 157/161 bundles, 866/929 decks, 0 cases. TCGplayer ids for 466 packs, 283 boxes (via tcgcsv). Many thin. | Same `pack_price` code (v0.4), generalised. No price → value shown, return hidden, reason stated. |
| C6 | Card price gaps | 103k/116k printings priced on Cardmarket, 102k on TCGplayer | Existing fill-from-other-market + coverage disclosure. A product below a coverage gate (by share of value) is not published. |
| C7 | Compute | CHK takes 7 s end to end; ~2,000 products daily | Load AllPrintings and AllPrices once; vectorised sampling; worker processes; target ≤ 1 s per product, ≤ 30 min a day. Exact convolution (B2) if sampling is too slow. |
| C8 | Storage | chk.json is 336 KB; × 2,000 ≈ 670 MB a day: cannot be committed to `main` daily | Split shared per-set card tables from slim product files (~20 KB). Daily outputs go to an orphan `data` branch, force-pushed as one commit (repo stays small); the site build fetches it. No secrets or human setup needed. |
| C9 | Site size | ~2,000 product pages + ~210 set pages; Cloudflare Pages allows 20,000 files per deploy | Product page = today's CHK page as a template; one card-list page per set, shared by its products. Same budgets per page (Pascal's `check.mjs`). |
| C10 | Can't check 2,000 products by hand | — | Automated invariants per product + 12 hand-verified golden products + an independent second implementation of the EV. Anything failing is **quarantined**: published as "not available yet, reason: …", never as a wrong number. |
| C11 | Source terms | tcgcsv: custom User-Agent, ≤ 1 sync a day, < 10k requests a day, ~100 ms between requests. Cardmarket guide: permission not asked (user's decision). | One request per set group a day (~460), throttled; cached. Credits on every page. |

### A2. Phases (each ends deployed, tagged, verified)

1. **v0.5 Engine + pilot (12 products).**
   - Products JSON schema v3 (written first, see A4).
   - Global index; all sheet flags; cross-set cards; `contents` evaluator; quarantine; golden tests.
   - Pilot products:
     - CHK draft booster
     - an early-2000s set; M10 draft
     - a Masterpiece-era set (KLD)
     - MH2 draft + collector
     - MKM play + collector booster + play box
     - a Jumpstart pack
     - a masters set (2X2)
     - one Commander precon
     - one Secret Lair
     - one bundle
   - Site: the CHK page becomes a template at `/p/<product>/`. CHK's URL keeps working.
2. **v0.6 Data platform at scale.** All booster products and their boxes and bundles. The orphan `data` branch;
   parallel workers; per-product failure isolation; a public `/status/` page listing quarantined products and why.
   Runtime ≤ 30 min.
3. **v0.7 Site at scale.**
   - Home becomes an index: by set, by year, and by product type.
   - Rankings per market: best/worst return today, biggest movers.
   - Set pages, a sitemap, and a search box only if Pascal's 1 KB JS budget allows it (otherwise a static A–Z).
4. **v0.8 Every sealed product.** Decks, precons, Secret Lairs, cases, prerelease kits; a "what's inside" tree on
   each page.
5. **v1.0 Trust extras across all products.** Thin-price indicator (B3), cross-market flags (B1), exact distributions
   (B2), history for every product.

### A3. Team (agent sessions, run by the PM)

- **PM** (main session): plan, schema contract, merges, final decisions, deploys. Wakes agents in sequence and
  never does their work.
- **Ada**, data & modelling engineer (`pipeline/`): meticulous and sceptical of the data; writes the invariant
  before the feature. Owns the product model, the evaluator and the sheet rules.
- **Quinn**, adversarial verifier/statistician (`pipeline/verify/`): trusts nothing. Writes an **independent**
  reference EV (exact enumeration/convolution, written without reading Ada's code), golden products checked by hand,
  property tests, quarantine rules. Reports a discrepancy with the smallest example that shows it.
- **Pascal**, platform & performance: pipeline runtime, the data branch, CI, page budgets.
- **Iris**, design: information architecture for thousands of products (index, set pages, rankings) within
  Pascal's budgets.

How they work:
- Schema first: the PM writes `docs/product-schema.md`, and Ada and Quinn build against it in parallel in separate
  folders.
- Pascal joins once pilot outputs exist; Iris once real pilot data exists.
- Sessions sharing files alternate, never run in parallel.
- Each phase closes with Quinn's sign-off, Pascal's budget check, then the PM's review.
- Report only finished, tested proposals. Handover messages are short; agents read only what they need.

### A4. First steps of v0.5 (no human action needed)

1. PM: `docs/product-schema.md`, covering the product file, the per-set card table, the quarantine record and the
   history line. Pick the 12 pilot products and record their MTGJSON codes.
2. Ada and Quinn in parallel: the engine (Ada) and the reference implementation plus golden values (Quinn).
3. Pascal: profile the engine on the pilot, design the `data` branch flow and the CI.
4. Iris: the product template plus a minimal index of the 12 pilot products.
5. PM: review, deploy, tag v0.5.

## Part B. Smaller items

**B1. Cross-market sanity flag.**
- Today TCGplayer is about 1.96× Cardmarket after conversion. The typical card is 1.53× (quartiles 1.09–2.30×),
  and rares are 49% of the gap. The site explains this in the methodology section "Why the two markets differ".
- Next: flag cards whose ratio is extreme (above 4× or below 0.5×) on the card lists. A warning only; the values
  stay as they are.

**B2. Exact distribution by convolution (optional).**
- Pack value is a sum over slots, on a 1-cent grid. Take the mixture over configs of the FFT convolution of the
  slot distributions.
- Draws without replacement within a sheet can be made exact with a per-sheet generating function. Otherwise accept
  the with-replacement approximation.
- This gives exact percentiles and tails; today P(> €50) carries about ±6% relative error at 100k packs. Keep the
  Monte Carlo as a cross-check. It may also be faster at scale (C7).

**B3. How much value rests on thin prices.**
- No free source of sales counts exists. Paid TCGplayer-volume vendors (TCGAPIs, tcgapi.dev and others) have
  unclear provenance: ask before buying.
- The Cardmarket guide gives `avg1`/`avg7`/`avg30`/`trend`/`low`, but no counts. Its avg fields are always filled,
  so they can't mark "no sale".
- Proxies:
  - spread between those measures (the price-agreement indicator, live on CHK)
  - flat-price streaks from about 90 days of MTGJSON history
  - jumpiness
  - cross-market disagreement (B1)
- Ways to show it: one sentence plus a bar ("31% of the value rests on 9 thin prices"), value without the doubtful
  cards, or per-card markers. Flags never change the headline value. Revisit once there are 2–4 weeks of daily
  guide snapshots (`data/out/history/cm_guide_chk.jsonl`).

Done: sealed pack price (v0.4, DECISIONS 61); one mean instead of two (v0.3, the simulated mean moved to methodology).
