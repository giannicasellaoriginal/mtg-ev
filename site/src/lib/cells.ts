// The three figure cells (sealed price, value, return) of a product of sets.ts, for set pages (components/ProductRow.astro);
// the markup is lib/listrow.ts's, the same as the lists'.
import { CODES, badge } from './badge';
import { barAttr, priceHtml, retHtml, valueHtml } from './listrow';
import { CUR, fig, type Row } from './sets';

// Value at threshold t, or the badge of a market not shown; an upcoming product without contents has "–".
export const valueCell = (r: Row, k: string, t: number) => {
  const f = fig(r, k, t);
  return f ? valueHtml(f, !!r.up, CUR[k]) : r.up ? '–' : badge('hid', r.hid[k] ?? '');
};
export const retCell = (r: Row, k: string, t: number) => { const f = fig(r, k, t); return f ? retHtml(f, !!r.up) : r.up ? '–' : ''; };
export const retBar = (r: Row, k: string, t: number) => barAttr(fig(r, k, t), !!r.up);
// `cls`: the market class (e / u) of a two-market row, which classes every element (the amount gets an <i>).
export const priceCell = (r: Row, k: string, cls = '') => { const f = fig(r, k); return f ? priceHtml(CODES, f, CUR[k], cls) : r.up ? '–' : ''; };
