# Modelling questions for the all-products engine

Written by the verifier (Quinn) against MTGJSON 5.3.0+20261210 and prices of 2026-12-10. Each entry gives the data
example, what `reference.py` does now, and the rule recommended for the engine. Numbers come from
`reference.py` and `montecarlo.py` on `fixtures/inputs.json`.

**Recommended golden rule for the engine:** whenever a rule below says *flag*, the product page shows the flag. A
product is never valued by a silent guess.

**Rulings (2026-12-10):** the PM decided these questions in DECISIONS 69–73 on `main`; `reference.py` and
`golden.json` follow them (finish rule 69, FX fill + 10% hide rule 70, displayCommander counted (71), tokens counted (115),
linear mean (72), variable = chance ÷ weight, else equal chances, flagged (73)). Rule 69 edge case: 4 sheet entries
globally sit on an "etched"-named sheet but the card has no etched finish (CMR `collector` `etchedRareMythic` ×2, CMR
`draft` `etchedFoil` ×2); under rule 69 they are priced as etched. Not in the pilot.

Status key: **Decided** = the reference uses it and I recommend keeping it. **Open** = needs a PM decision; the
reference's choice is given.

---

## Q-sheet. Sheet weights and expected copies (Decided)

- Expected copies of card *c* on sheet *s* = Σ_configs P(config) × n(config, s) × w(c) / W(s), with
  P(config) = weight / `boostersTotalWeight`.
- Checked over all 4,600 sheets: Σ card weights = `totalWeight` in every sheet, and config weights sum to
  `boostersTotalWeight`. The engine should still assert both and refuse to value a product if either fails.
- Check that's cheap and strong: Σ expected copies = `cardCount` of the `sealedProduct`. This holds for the pilot packs that have
  a `cardCount` (`test_expected_cards_per_pack_match_cardcount`).

## Q-dupes. Several draws from a sheet with unequal weights and no `allowDuplicates` (Decided, DECISIONS 80)

- Data: 231 sheets are drawn more than once per pack, have unequal card weights and are not `allowDuplicates`. Pilot
  example: MH2 `draft` `commonWithShowcase`, 10 draws, weights 1/2/3.
- **Ruling (PM, 2026-12-10):** cards are drawn one at a time, each draw proportional to weight among the cards not yet
  drawn (successive weighted sampling without replacement). A card's chance of being in the pack is NOT k x w / W.
  Hand example: weights A=2, B=1, C=1, k=2: P(A) = 1 - P(first two are B, C) = 1 - 1/12 - 1/12 = 5/6; P(B) = P(C) = 7/12.
- `reference.py` computes the inclusion probabilities exactly (`inclusion_probabilities`): order cards by independent
  Exp(w) clocks, x = e^-t turns "fewer than k others earlier" into a polynomial in x, integrated term by term. Tests
  compare it with a brute force over all ordered draws (exact fractions). `montecarlo.py` draws literally (redraw until a
  new card), so the two methods share nothing.
- Effect on the 14 pilots: 6 change, all upward and at most +0.023% (see DECISIONS 80). The earlier simulation table
  (with replacement vs without) is superseded.

## Q-allowDuplicates (Decided)

- 241 sheets globally; none in the pilot. With `allowDuplicates: true` the draws are independent, so the linear
  formula is exact. Monte Carlo: draw with replacement.

## Q-fixed. `fixed` sheets (Decided)

- Data: JMP `jumpstart`, 121 configs of weight 1. Each config draws one `fixed` sheet, 20 cards, and the
  sheet's `totalWeight` is 20, with card weights 1–3 (= copies of that card in the deck). Checked globally: every config
  that uses a fixed sheet draws exactly its `totalWeight` (761 fixed sheets, 0 exceptions).
- **Rule:** a fixed sheet yields exactly w(c) copies of each card (no randomness inside the sheet). The engine must
  assert n = `totalWeight` and refuse otherwise. The linear formula then gives the same mean, but Monte Carlo
  must not sample from a fixed sheet.

## Q-balanceColors (Open, low impact)

- Data: 169 sheets, for example the CHK, ONS, M10 and KLD `common` sheets and MH2 `commonWithShowcase`. MTGJSON gives no
  algorithm for it. The live CHK model ignores it.
- Effect: balancing guarantees colours in a pack, so it moves probability between colour groups only if groups
  differ in size. It can't change the mean when every card in a colour group is equally likely and groups are
  balanced. Commons are also cheap: the whole CHK common sheet is €1.19 of €5.81.
- **Recommend:** ignore it for the EV, add a per-product note "colour balancing not modelled (mean effect
  negligible)", and don't try to reproduce it in Monte Carlo until MTGJSON documents it.

## Q-cross-set. Cards from other sets (Decided)

- Data: MKM `play` `theList` draws from PLST (40) and SPG (10). MKM `collector` draws from MKC (55) and SPG (10).
  KLD `draft` has 30 MPS Masterpieces in `foilOrMasterpiece1In144`. MH2 `collector` has 80 H1R entries over 4 etched/foil sheets. JMP has 13–15 M21
  cards per deck. MKC "Deep Clue Sea" also contains a sealed MKM `collector-sample` pack.
- **Rule:** cards are keyed by `uuid` only; the set of the product doesn't matter. The engine must load every set
  that any sheet, deck or contents entry references (`sourceSetCodes` is a hint, not a guarantee). If a uuid can't be
  resolved, refuse to value the product (0 such cases in the pilot).
- **Recommend:** the site shows the cross-set share of each EV (List, Masterpieces, bonus sheets).

## Q-variable. `variable` contents (Decided, with one flag)

- Data: 136 `variable` entries globally. Each has `configs`, each config with `variable_config: [{chance, weight}]`.
  Example: 10E "Sample Deck Ajani Goldmane" = White Deck A or B, each `{"chance": 1, "weight": 2}`. The most common shape is
  `{"chance": 1, "weight": 330}` on each of 330 configs.
- **Rule:** P(config) = chance / weight, and E = Σ P(config) × E(config contents). Assert Σ P = 1, else flag.
- 67 configs have **no** `variable_config`. **Recommend:** uniform over the configs, and flag the product
  "assumed equally likely".

## Q-toppers. Box toppers (Decided)

- Data: 14 `box-topper` / `box-topper-foil` / `box-topper-jp` booster definitions (2XM, CLU, DFT, DMU, HOB, …), all referenced from
  `sealedProduct.contents.pack` of a box. None in the pilot: MKM play box = 36 play packs, no topper.
- **Rule:** no special case. Toppers come through `contents` recursion like any pack. A topper missing from
  `contents` is a data gap: don't add it by hand.

## Q-types. Booster types: promo, prerelease, sample, `*-arena`, `mtgo` (Decided)

- Data: `arena` (33 sets), `play-arena` (17), `arena-1..4` and `mtgo` (6) are referenced by **no** sealed product
  (digital-only). `prerelease` and its ~80 named variants and `promo`/`promo-foil` (28 each) are referenced only from their own
  products (prerelease kits, promo packs). `collector-sample` (21) is referenced from Commander decks.
- **Rule:** value only products in `sealedProduct`, and value packs only through their `contents`. Never list a
  booster type on its own. Skip `*-arena` and `mtgo` entirely. A prerelease kit's EV covers only its cards and packs;
  the dated promo is usually in `other` (= 0) and should be flagged as such.

## Q-finish. Foil and etched finishes (Open: the biggest data problem found)

- Data: a sheet has only `foil: true/false`. Etched is told apart only by the **sheet name** (29 sheets contain
  "etched") and by the card's `finishes`. 851 card entries sit on foil sheets without "etched" in the name, on cards that exist as
  both etched and foil (example: MH2 `collector` `foilBoosterfunCommonUncommon`).
- Reference rule (`sheet_finish`): non-foil sheet → `normal`. Foil sheet with "etched" in its name and an etched
  card → `etched`. Otherwise `foil` if the card has foil, else `etched` (2X2 `etchedRareMythic`: all 160 cards are
  etched-only).
- **Pricing gap:** Cardmarket has **no foil and no etched price** for MH2 cards that exist as etched+foil+nonfoil
  (114 cards; MTGJSON maps only the non-foil Cardmarket product). TCGplayer has all three. Effect:
  - MH2 collector: 194 unpriced (card, finish) on Cardmarket, 3.94 expected unpriced cards per pack. The same
    cards are worth ≈ €9.01 per pack at TCGplayer prices ÷ 1.0855. **The Cardmarket EV of €27.16 is
    understated by about a third.**
  - MH2 draft: 103 unpriced foils, ≈ €0.11 per pack.
- **Recommend:** (1) never borrow foil for etched or normal for foil (the reference doesn't). (2) Flag any product whose expected unpriced value share is material. Suggested rule: hide the
  market's EV when unpriced expected copies exceed 2% of the pack's cards or a TCGplayer-implied unpriced share
  exceeds 5% of EV. MH2 collector on Cardmarket fails both and should show "not enough Cardmarket prices".
  (3) Ask MTGJSON / map Cardmarket etched products ourselves later.

## Q-faces. Card faces (Decided)

- Data: multi-face cards have one record per face (`side` a/b, `otherFaceIds`). Sheets and decks reference one uuid.
  In the pilot no sheet entry needed another face's price (face fallbacks used: 0).
- **Rule:** value the referenced uuid. If it has no price, use the first `otherFaceIds` that has a price for the
  same finish, since it's the same physical card. Never count both faces. Normalise a sheet that lists both faces of
  one card to one entry, and log it.

## Q-missing. Missing prices (Decided for the EV; Open for display)

- Spec rule: missing, zero, negative or NaN → 0, and count it. Golden values report `unpriced` (distinct card+finish)
  and `expected_unpriced_copies` per product and market.
- **The live site doesn't follow this spec exactly.** For CHK on TCGplayer it fills the 4 foil commons that have no
  TCGplayer price (Harsh Deceiver #11, Kami of the Painted Road #23, Hundred-Talon Kami #16, Scuttling Death #142)
  with the Cardmarket price × ECB 1.0855, rounded to cents. That is the whole gap between this reference's
  $12.325934 and the live $12.327940 (`test_chk_tcgplayer_matches_live_after_documented_fill`). Cardmarket matches
  exactly (€5.808395). **Decide:** keep the cross-market fill (and specify it: rate source, rounding, flagged per
  card) or drop it. Either way the engine and the golden file must use the same rule.
- Other unpriced cards in the pilot are special printings where 0 is very likely an underestimate:
  ONS Embermage Goblin #200★ foil; MKM Fanatical Strength #310† foil (play pack and collector sample);
  MKM collector on TCGplayer, 6 foil "z" printings (Vannifar #323z, Teysa #321z, Trostani #322z,
  Rakdos #320z, …). On Cardmarket these are worth €0.65–1.05 each per pack, so the TCGplayer collector EV
  ($23.40, below the Cardmarket €25.30) is understated by roughly $3–5.
  **Recommend:** show the unpriced list per market (as CHK does), and flag the market when unpriced cards
  probably carry value, judged by the other market's price.

## Q-deck. What a deck's `contents` point to (Open: one decision)

- `contents.deck` = `{set, name}`, looked up by **name** in that set's `decks` list. Names are unique within the
  pilot sets, but the engine should assert uniqueness. A deck has boards `commander`, `displayCommander`, `mainBoard`,
  `sideBoard`, `planes`, `schemes`, `tokens`. Entries carry `count`, `uuid`, and `isFoil` / `isEtched`, which decide
  the finish (etched wins). Deck cards come from many sets (`sourceSetCodes`).
- MKC "Deep Clue Sea": commander 1 + mainBoard 99 = 100 cards, plus `displayCommander` 1 (foil etched). 127 of
  3,169 decks have a `displayCommander`. The reference **counts** it as a physical card in the box: +€0.17 / +$0.23.
  **Decide:** keep or drop. I recommend counting it if the box really holds that card (check one product photo per
  era).
- `tokens`: counted like any card (DECISIONS 115).
- Bundles point to land-pack decks (MKM "Bundle Land Pack", 30 cards, 15 foil). The counts in these decks are real cards,
  so value them.

## Q-other. `other` contents (Decided)

- Spindowns, storage boxes, life wheels and dated promos (when listed only by name) → 0, flagged "accessories not
  valued". The MKM bundle has 3 such items.

## Q-sealed-price. Price of the sealed product (Decided, with a gap)

- Cardmarket: price guide `trend` by `identifiers.mcmId`. TCGplayer: tcgcsv `marketPrice`, `subTypeName == "Normal"`,
  by `tcgplayerProductId` in group `tcgplayerGroupId`. The guide in the fixture was created on 2026-12-09 and tcgcsv was
  fetched on 2026-12-10.
- Gap: the SLD Sol Ring promo has no `mcmId`, so it has no Cardmarket sealed price. Show "no market price"; never
  borrow the other market's.

## Q-scope. Which products to value (Open)

- `sealedProduct` items whose contents tree ends only in `other`, MTGO redemptions (`subtype: mtgo_redemption`, `deck`-based but online), or
  `card` promos (most SLD `box_set` entries with only `card` are single-card promos like the Sol Ring) are valid
  but trivial. **Recommend:** value them, but don't feature them. Skip `subtype: mtgo_redemption`.

## Q-113-dearer. TCGplayer outlier whose Cardmarket price is not lower (Open)

- DECISIONS 113 says: Cardmarket's converted price "if lower and not under the cheapest listing, else the cheapest
  listing". When Cardmarket's is higher, the engine keeps the outlier; the reference takes the listing, as written.
  (`decisions-history.md` 113 has an older clause "if the other market sides with our price, it stands".)
- 6 cards, 24 products, TCGplayer only (inputs of 12 and 13 Dec 2026): BRB Forest #106 $1.96, listing $0.45, median
  $0.94; ONS Mistform Skyreaver foil $6.17 / $1.50 / $2.35, Cardmarket $15.95. Ids: brb-battle-royale-theme-deck-chargoyf
  ($41.96 engine, $38.94 as written, +7.8%), brb-battle-royale-multi-player-box-set (+1.2%), tor-booster-pack (+0.007%).
- **Recommend:** the PM picks one: engine to the text (errs low), or the exception written into 113.

## Q-sim-pool. Simulated shares of large cases (Open, not from the price rules)

- bro-collector-booster-box-case, TCGplayer, 100,000 draws: `share_worth_more` 1.74%; five independent simulations of
  20,000 cases give 2.1-2.3%, median $2,112-2,114 against the engine's $2,089.77. The exact value agrees.
- Likely cause: the schema says the engine pools copies, so its draws of a case are not independent and a few
  jackpot cards weigh on all of them (its own standard error is $200 on $2,627). 1 of the products simulated.
- **Recommend:** publish shares of such products with the precision the pool supports, or enlarge the pool.
