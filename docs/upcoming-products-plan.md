# Upcoming products: plan (PM)

Products MTGJSON already lists but that are not on sale yet, shown with a conservative value so users can judge a
product before buying it. Status: **planning; nothing built. Next branch after `next` is merged; top priority.**
When this ships, its rulings go to the area `DECISIONS.md` files and this file is deleted.
Hand-added products (not in MTGJSON) are out of scope for now (user, 2026-12-14).

## Decided (user, 2026-12-14)
- **Scope:** unreleased products **in MTGJSON** only. All of them qualify when their contents are known.
- **Card value, conservative, no estimation maths:** a reprint is worth the price of its **cheapest existing
  printing** on that market (any set, any finish). A card never printed before is worth **0**. No interpolation,
  no modelling, no backtest.
- **Sealed price: official sources only, never pre-order prices.** With no official price, the page shows the
  value only, with no return.

## U1. Facts (checked 2026-12-14 on MTGJSON's 10 Dec data)
- **64 unreleased sealed products** in MTGJSON (release date after 14 Dec):
  - **52 have no contents** yet: the two upcoming expansions and their commander products (Nauctis: The Sunken
    Realm and Commander, 5 Feb 2027; Marvel: Darkhold Destiny and Commander, 9 Apr 2027): boosters, boxes,
    bundles, decks, prerelease packs. Only 20-25 cards of each set are published so far. **We cannot price these**:
    no contents, and mostly new cards. They can still be listed as "Coming soon, contents not published yet".
  - **12 have their card list**: the Star Trek Secret Lair drops on sale 16 Dec (6 drops, each non-foil and foil).
    **We can price these**: most cards are reprints.
- Today these 12 are **held back** on the live site ("too many cards without a price"): their new Secret Lair
  printings have no market price yet.
- Conservative value per drop, cheapest existing printing (Cardmarket / TCGplayer):

  | Drop | € | $ | new cards |
  |---|---|---|---|
  | Lower Decks | 25.21 | 28.10 | 0 |
  | Assimilation | 9.54 | 11.19 | 0 |
  | KHAAAAAAAAN | 6.25 | 8.64 | 0 |
  | Beam Me Up | (1 card unmatched) | 93.81 | 1 |
  | New Worlds (basic lands) | 0.11 | 0.46 | 0 |
  | tlhIngan maH! | (5 cards unmatched) | | 5 |

  Foil and non-foil versions get the same value under the "any finish" rule.
- **Matching must use the card's identity, not its printed name.** Secret Lair's double-sided art cards are named
  "War's Toll // War's Toll", so a name match calls them new. Use MTGJSON's oracle id (`scryfallOracleId`; the
  face names for these cards). This probably turns "tlhIngan maH!" and "Beam Me Up" into reprints too.
- **Official sealed price:** MTGJSON has no price field for sealed products. tcgcsv already lists $149.99 for
  "Assimilation", but that is a market listing (excluded: not official). The official Secret Lair price is on
  Wizards' Secret Lair store, outside our data.
- **Secret Lair store (checked 2026-12-14):** two stores, US (USD) and EU (EUR), matching our two markets. Each
  product page carries a structured price in its HTML (schema.org): e.g. Assimilation Foil Edition **$39.99** (US)
  and **€44.99** (EU), marked `PreOrder`. One plain request per page, no JavaScript needed; robots.txt allows
  product pages. The hard part is *finding* the page: the store's product list is built by JavaScript, there is
  no sitemap, no link between MTGJSON and the store, US and EU ids differ, and names differ ("Secret Lair Drop Star
  Trek Assimilation Foil" vs "Secret Lair x Star Trek: Assimilation Foil Edition"). Expansion boxes and decks have
  no official store price: this works for Secret Lair only.
- **Decided (user): option 1, a mapping file** (option 2, a headless browser matching names, was rejected as fragile).

## U1b. Official Secret Lair price (option 1; Ada S, then a small per-drop routine)
- **Data file** (repo, data not code, work rule 1 holds): one row per MTGJSON sealed product: MTGJSON uuid, US
  store page URL, EU store page URL (either may be empty), who added it and when.
- **Pipeline:** for each row whose product is upcoming, read the store page once per build (one plain GET per page,
  the project's User-Agent; robots.txt allows product pages) and take the schema.org `price` and `priceCurrency`.
  USD → TCGplayer market's official price, EUR → Cardmarket market's. Published with its source URL and the date
  read. A page that fails or has no price: no official price that day (value only), never a guess.
- **Checks:** the currency must match the market; a price that changes between days is kept as read (official
  prices can change) and noted in the product's history; a product past its release date stops being read.
- **Per-drop routine (when a drop is announced):** Claude finds the drop's US and EU store pages and drafts the
  rows; the user checks them (right product, foil vs non-foil); commit. About 6-12 rows per superdrop.
- **Site:** the verdict box shows "Official price $39.99 (Secret Lair store, read 14 Dec)" with a link to the page.

## U2. Data (Ada, after U3's sketch is approved)
- A product is **upcoming** when its release date (product's own, else its set's) is after the build date.
- Upcoming products with contents are valued with the rule above: each card at its cheapest printing on the market
  (matched by oracle id, across all released printings and finishes), new cards at 0. Published per card: "priced
  from <set code, finish>" or "new". No Monte Carlo spread beyond what the normal model gives; the same "at least"
  meaning applies.
- Upcoming products without contents are published as a list entry only (name, set, release date, category).
- Index rows get `upcoming: {release, priced: true|false}`. They never enter rankings, "Best returns" or the
  typical-booster figure. They are not held back for unpriced cards (that check is for released products).
- On release day the product becomes a normal product automatically (date passed).

## U3. Look and feel (sketch built 14 Dec; **U4 overrides it where they differ**)
An estimate must never look like a measured value. Every place an upcoming product appears says so in words, not
only with colour. Existing colours only.

**U3.1 Home page**
- A new box **"Coming soon"** below "Best returns", one row per upcoming product, soonest first, max 6 rows plus a
  link "All N upcoming →".
- Row: name · release date ("16 Dec") · "cards at least €25.21" or "contents not published yet".
- Upcoming products never appear in "Best returns" or in the typical-booster sentence.

**U3.2 /products/ list**
- A quick filter **"Upcoming"** next to Main boosters / Secret Lair / To check, with its count.
- In every view, an upcoming row shows a grey badge **"Upcoming · 16 Dec"** in the Sealed and Return columns
  (no number, no rank). The Value column shows **"≥ €25.21"** with an "Estimate" pill, or "–" with no contents.
- Sorting by value or return puts upcoming rows after released ones (never ranked among them).

**U3.3 Set pages**
- Same badge and "≥" value on upcoming rows. A set whose release date is in the future gets the line
  "This set is not released yet (release 5 Feb 2027): contents appear as Wizards publishes them."

**U3.4 Product page, top to bottom**
1. Title, then a banner (full width, before anything else): **"Not on sale yet: release 16 Dec 2026. We count
   each reprinted card at its cheapest existing printing and new cards at 0, so the real value is likely higher."**
2. Verdict box, same place as for released products, different words:
   - with an official price: **"Official price $39.99 (source, date). Cards inside: at least $52.10. At least
     +30%."** When negative: **"With the cards we can count, it is worth less than its price."** Never a plain
     "+30%".
   - without one: **"Cards inside: at least $52.10. No official price yet."**
3. Card table (replaces "top cards"): Card · Reprint / **New** · Priced from (set, finish) · Price. New cards show
   "New: counted as 0". A line above it: "9 of 12 cards are reprints; 3 are new and counted as 0".
4. Hidden until release: value-over-time chart, "Chance worth more than", rank lines, "See on <market>" (no
   official listing yet).
5. A link to a short methodology section, "How we value upcoming products".
- Without contents: the banner, "Contents not published yet", the release date, and nothing else.

**U3.5 Visual marks**
- An **"Estimate"** pill next to every upcoming value; values written "≥ €25.21".
- Bars outlined (not filled). The banner uses the existing note style.
- On phones: banner first, then verdict; the card table keeps 3 columns (Priced from moves under the name).
- Accessibility: the pill and "≥" are text (screen readers say "at least"), not only an icon.

**U3.6 Release day**
- The product becomes normal: market prices, rankings, charts. No "before release" line is kept (user, 14 Dec).

**U3.7 Methodology**
- A short section: what "upcoming" means, the cheapest-printing rule, new cards at 0, no pre-order prices, and why
  the value is a floor.

## U4. Changes after the sketch (user, 14 Dec)
**Decided**
- **Own page `/upcoming/`:** upcoming products live only there, never on `/products/` (its Upcoming tab goes). Same
  list as `/products/`: type and quick tabs, sort, search, market, bulk threshold. Top menu gets "Upcoming".
- **Sealed column = official price** (the product's real cost), so upcoming rows get a **return, written "≥ +30%"**
  with the Estimate pill (the value is a floor, so the return is too); ranked only among upcoming products.
- **Grey tag by the name:** "Upcoming" before release, "Just released" after; in lists, the home box, the product page.
- **Bulk threshold applies** to upcoming values and returns like everywhere (cards under it count 0).
- **Store link:** "See on Secret Lair store" (EU page on the Cardmarket panel, US on TCGplayer) where regular
  products have "See on <market>". None when the product has no store row.
- **Lifecycle:** release date passed → stays on `/upcoming/` tagged "Just released", same valuation (cheapest
  released printing; its own new printings now count as released) and official price still read. It **moves to the
  regular products when either market has a usable sealed price** (the normal price rules); the other market then
  shows "No price" as usual. **No time limit.** Products without contents stay listed until contents appear.
- **Home:** the "Coming soon" box stays (name + tag, date, "≥ value", "≥ return" when there is an official price) with
  "All N upcoming →" to `/upcoming/`. **Set pages:** no upcoming rows; one line "N upcoming products in this set →"
  to `/upcoming/?q=<set code>`.

**Build (branch `upcoming`, in order)**
1. Ada (data): stage field (`upcoming` / `just_released`), the move rule, values and official returns per bulk
   threshold, store URLs per market in the output, official price read while on the page; `/upcoming/`'s list data
   apart from `list.json`. Before → after on the 12 drops; tests per rule.
2. Builder (site): `/upcoming/` reusing the `/products/` list code (no copy), Sealed/Return columns, tags, store
   link, home box, set-page line, menu; remove the Upcoming tab and upcoming rows from `/products/` and set pages;
   split `check.mjs` (476 lines) before adding checks.
3. Preview → user feedback → methodology section (U3.7) → merge.

## Order
Merge `next` → new branch → U2 data + U1b official price file (Ada) and a U3 sketch with the Star Trek drops
(Builder) → user feedback on the preview → finish U3 → methodology → merge.
