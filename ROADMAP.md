# Roadmap

Ideas the user has approved for later, not built yet. Each entry has enough context to start from scratch. They came
out of a review of competing MTG EV sites (PackSim, TableTopMeta, SpellBook Finance, Worth the Rip, MTGBAN,
The Expected Value, MTGGoldfish) during v0.2.

## 1. Sealed pack price vs EV

This is the feature most competitors centre on. For each market, without converting currencies, show:
- the price of a sealed CHK draft booster;
- the EV/price ratio, for both Full EV and EV excluding bulk;
- the chance a pack is worth more than its price. That comes from the existing simulation: P(pack value > price),
  the same calculation as the "Chance a pack is worth more than…" table;
- the "crossover price": the sealed price at which EV = price.

**First step (open question):** find out whether a free, licensable source has CHK sealed booster prices for both
Cardmarket (EUR) and TCGplayer (USD). This hasn't been checked. MTGJSON has sealed product data (`sealedProduct` in
set files), but whether it has usable prices for this product hasn't been checked either. If no clean source exists,
don't build it; and never mix in a converted price.

## 2. Cross-market price sanity flag

Thinly traded old foils are where single-card prices most often go wrong, and one bad price can move the EV.
Without converting currencies:
- for every card priced in both markets, compute the ratio EUR price / USD price;
- compare it with the set's median ratio;
- flag cards far outside it (for example more than 3× or less than 1/3× the median ratio; the threshold is still to
  be decided) as "markets disagree" in the `/cards/` list;
- optionally, show how many cards are flagged.

The flag is a warning to readers, not a correction: the EVs keep using each market's own price.

## 3. Exact distribution by convolution (optional, not needed now)

The user wants this kept as a future option. Today, percentiles, tail chances and the histogram come from a
100,000-pack Monte Carlo simulation. They could be computed exactly instead:
- Pack value is a sum of card values. On a 1-cent grid there is no binning error, because prices are quoted to the
  cent. The pack's probability mass function is the mixture, over the 8 pack configurations, of the convolution of
  the slot pmfs.
- Compute it by FFT (multiply the characteristic functions): O(N log N) with N ≈ 1e5 grid points.
- Cards are drawn without replacement within a sheet. That can be made exact with a per-sheet bivariate generating
  function, ∏ᵢ (1 + x·z^{vᵢ}): take the coefficient of x^k with a dynamic program. Or accept the with-replacement
  approximation, whose effect is negligible here.
- Benefit: exact percentiles and tail probabilities. For example, with 1e5 simulated packs, P(> €50) ≈ 0.275% has
  about ±6% relative error. The "simulated" caveat on the site would go away.
- Keep the Monte Carlo as a published cross-check, like today's simulated-mean-vs-exact-EV check.
