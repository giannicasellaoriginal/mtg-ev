# Methodology in detail

The short version, for a reader of the site, is https://mtg-ev.pages.dev/methodology/. This file adds the formulas, the
simulation and the edge cases. The rules in force, one line each, are in [`pipeline/DECISIONS.md`](../pipeline/DECISIONS.md);
the published fields are in [`product-schema.md`](product-schema.md). A name like `product.HIDE_SHARE` is a key of
`thresholds` in the published `rules.json`, which holds its value.

## From a product to its cards
MTGJSON describes each sealed product as a tree: packs, decks, single cards, other sealed products, and choices between
several contents. The engine (`pipeline/products/`) turns the tree into rows of (card and finish, expected copies).

- **Pack.** A booster has several *layouts*. Each says how many cards come from which *sheet* (a list of cards with
  weights), and has a weight of its own: chance of a layout = its weight ÷ the sum of all layout weights.
- **Expected copies of card c from sheet s in one pack** = Σ over layouts L of P(L) × I(c, k), where k is how many cards
  L draws from s and I(c, k) is the chance that c is among them:
  - one draw, or all weights equal: I = k × weight of c ÷ total weight of the sheet;
  - several draws with unequal weights and no duplicates: each draw picks a remaining card with chance weight ÷ remaining
    weight, and I is computed exactly, not approximated (DECISIONS 80);
  - a sheet that allows duplicates: the first formula, and I is then an average number of copies;
  - a fixed sheet: all of its cards are in the pack.
- **Box, bundle, deck.** Expected copies of the parts are added, each times its count.
- **Random contents** (one of several decks): each option counts times its chance. Without stated chances they are taken
  as equal, and the product page says so.

A product that does not fit this model, or whose expected card count differs from the pack size MTGJSON states, is held
back; the reasons are `codes.quarantine` in `rules.json`.

## Values
- **Average value** = Σ over cards of expected copies × price. It is exact: no simulation.
- **Value at bulk threshold t** = the same sum, where a card priced strictly below t counts 0. A card priced exactly t
  keeps its price. The thresholds (`product.THRESHOLDS`) are the same number in each market's currency.
- **Return at t** = (value at t − sealed price) ÷ sealed price.
- **What a card adds** = expected copies × price; its share = that ÷ the value at t.
- **"1 in N packs"**: N = 1 ÷ expected copies. At one expected copy or more, the page shows the copies instead.

Which price a card or a sealed product gets, in which order the limits apply, and when a price or a market is not used:
`pipeline/DECISIONS.md`, "Card prices", "Values" and "Sealed prices". Upcoming products have their own rules there.

## Simulation
Products with a random part are opened `montecarlo.N` times with the fixed seed `montecarlo.SEED`
(`pipeline/products/montecarlo.py`).

- Each pack draws a layout by its weight, then cards from each sheet, without repeats unless the sheet allows them.
- The same simulated copies are valued in both markets and at every bulk threshold, so those figures compare like with
  like.
- A product with fewer than `montecarlo.COPIES_ALONE` copies of a pack takes them from one pool of simulated packs, each
  used equally often, when that changes the spread by a negligible amount. One with more is opened
  `montecarlo.N_ALONE` times with every pack simulated on its own: a shared pool made its chances less precise.
- Typical = the median. "Most" = the 10th to the 90th percentile. "Chance of more than X" counts copies strictly above X;
  "worth more than it costs" counts copies worth at least the sealed price.
- The chart has 50 bars on a logarithmic scale, so each bar covers a range a fixed percentage wider than the last. Above
  threshold 0, copies worth 0 are not drawn and their share is stated.
- **Check:** each simulated average must lie within `product.Z_MAX` standard errors of the exact one, at every threshold,
  or the product is held back.

Simulated figures carry a little sampling noise. On a 50% chance (95% range) it is about ±0.3 percentage points for a
single pack, up to about ±1.5 for a product drawing up to 23 packs from one pool, and about ±0.7 for larger products.
The exact averages carry none.

## Rankings and the home page
- **Ranked by return:** products that passed the checks, on a market that is shown, with a sealed price and a value
  (counting every card) of at least 1 in the market's currency. Below that, a few cents swing the return wildly. The same
  products are therefore ranked at every threshold; only their order changes.
- A product whose sealed price is not used keeps its place in the `/products/` list by the struck-through return. It never
  counts in the home page's figures or in a product page's rank.
- **Ties:** returns are compared to 0.1 percentage point. Equal returns share a rank and the next rank is skipped
  (1, 2, 2, 4).
- **Typical booster pack (home page):** the median return of every booster pack, of any kind, with a usable sealed price
  on that market. Boxes, bundles and decks are left out. Each market counts its own packs.

## History
Each market's figures are stored under the date of its own prices. The first days of the Champions of Kamigawa booster
pack (`"source": "backfill"`) were rebuilt once from MTGJSON's old prices: they have no sealed price, and today's limits on
card prices were not applied to them.

## What the model leaves out
- **Print runs.** Cards are drawn at random from each sheet. Real packs came from printed sheets cut and packed in
  sequence, so some cards appear together more often. That changes which cards share a pack, not a card's average
  frequency, unless a card was printed more or less often than MTGJSON says.
- **Colour balancing** in older boosters is noted on the product page, not modelled.
- **Why the markets differ.** Besides the real difference between Europe and North America, TCGplayer's Market Price is
  used as a Near Mint price, while Cardmarket's trend is not documented as tied to one condition. Very cheap cards also
  tend to cost more on TCGplayer, where fees and shipping set a minimum. These are general reasons, not checked card by
  card.

## Reproduce a number
1. From the published files: a product page links its data file (`products/<id>.json` on the repository's `data` branch)
   and its set's sheets (`sets/<set>.json`); card prices are in `cards/` there. Multiply and add as above.
2. From the source, with Python 3.12:

   ```
   pip install -r pipeline/requirements.txt
   python pipeline/build_products.py --out ../mtg-ev-out <product id>
   ```

   The product id is the last part of the page's address. This downloads today's data. Add `--offline` to reuse the files
   already downloaded: the same inputs give the same output, simulation included.
