// Sealed prices not used (DECISIONS 87, 97, 104, 105): the warning shown in place of the price and return in every
// list row, and the box at the top of a product page. Labels and lines come from rules.json (lib/rules.ts); one warning
// colour (--nu-*), always an icon and words, never colour alone. public/products.js gets the same map as data-nu.
import { codeOf, groupCodes } from './rules';
export const NU_HREF = '/methodology/#price-sanity';
export const NU = groupCodes('not_used', 'warning');
export const nuOf = (code: string) => codeOf(code, 'not_used', 'warning');

// The badge of a list cell: a native <details> (no JS): "⚠ label ⓘ" opens one line on why, with the methodology link.
// `cls`: extra classes (the market class e / u in two-market rows).
export const nuBadge = (code: string, cls = '') => {
  const n = nuOf(code);
  return `<details class="nub${cls ? ' ' + cls : ''}" name=info><summary>⚠ ${n.label}<span aria-hidden=true> ⓘ</span></summary><div class=tip role=note>Sealed price not used. ${n.why} <a class=more href="${NU_HREF}">Which prices are not used →</a></div></details>`;
};
