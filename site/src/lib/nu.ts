// Sealed prices not used (DECISIONS 87, 97, 104, 105): the warning shown in place of the price and return in every
// list row, and the box at the top of a product page. One short label per reason, one warning colour (--nu-*),
// always an icon and words, never colour alone. The same labels and lines are in public/products.js (keep in step).
export const NU_HREF = '/methodology/#price-sanity';
export const NU: Record<string, { label: string; why: string }> = {
  illiquid: { label: 'No liquid market', why: 'Nobody offers it near this price today (no offer at all, or the cheapest is over 3× the price), so it is not a price you can buy at.' },
  price_below_parts: { label: 'Priced below its contents', why: 'The price is under half of what the sealed products inside cost, so it is most likely the price of one part, or stale.' },
  price_under_1: { label: 'Not a real price', why: 'The price is under 1, below any real price for a sealed product (most likely a placeholder listing).' },
  price_far_below_value: { label: 'Not a real price', why: 'The cards inside are worth 10 times the price or more: a product that cheap would be bought and opened, so the price is stale or mislisted.' },
  markets_disagree: { label: 'Markets disagree', why: "Cardmarket's and TCGplayer's prices are more than 10 times apart; we can't tell which is right, so neither is used." },
};
NU.no_offers = NU.illiquid; // the code `illiquid` replaced (104); older data may still carry it
export const nuOf = (code: string) => NU[code] ?? { label: 'Price not used', why: 'The sealed price is clearly not a real price.' };

// The badge of a list cell: a native <details> (no JS): "⚠ label ⓘ" opens one line on why, with the methodology link.
// `cls`: extra classes (the market class e / u in two-market rows).
export const nuBadge = (code: string, cls = '') => {
  const n = nuOf(code);
  return `<details class="nub${cls ? ' ' + cls : ''}" name=info><summary>⚠ ${n.label}<span aria-hidden=true> ⓘ</span></summary><div class=tip role=note>Sealed price not used. ${n.why} <a class=more href="${NU_HREF}">Which prices are not used →</a></div></details>`;
};
