// The three figure cells of a list row (sealed price, value, return) as HTML text, one place for set pages
// (components/ProductRow.astro) and /products/ (lib/plist.ts rowHtml); public/products.js row() mirrors them.
// No number is always a lib/badge.ts badge (DECISIONS 117); a price not used and its return are struck through.
import { money } from './format';
import { badge, estimate, struck } from './badge';
import { CUR, fig, fmtRet, ratio, type Row } from './sets';

export const amt = (v: number, cur: string) => money(v, cur, v >= 100 ? 0 : 2);
// Value at threshold t, or the badge of a market not shown. An upcoming product's value and return are floors (DECISIONS 121):
// "≥ value" and "≥ return" with the Estimate pill; a product without contents has "–".
export const valueCell = (r: Row, k: string, t: number) => {
  const f = fig(r, k, t);
  if (r.up) return f ? estimate(amt(f.value, CUR[k])) : '–';
  return f ? amt(f.value, CUR[k]) : badge('hid', r.hid[k] ?? '');
};
// Return, or the one a price not used would give (struck), or nothing.
export const retCell = (r: Row, k: string, t: number) => {
  const f = fig(r, k, t);
  return !f ? (r.up ? '–' : '') : f.ret != null ? (r.up ? estimate(fmtRet(f.ret)) : fmtRet(f.ret)) : f.uret != null ? struck(fmtRet(f.uret)) : '';
};
// The return bar's style attribute (the same length for a struck return).
export const retBar = (r: Row, k: string, t: number) => { if (r.up) return ''; const f = fig(r, k, t), v = f ? f.ret ?? f.uret : null; return v != null ? ` style=--v:${ratio(v)}` : ''; };
// Sealed price: the amount, or the badge (with the struck price when not used). `cls`: the market class (e / u) of a
// two-market row, which classes every element (the amount gets an <i>).
export const priceCell = (r: Row, k: string, cls = '') => {
  const f = fig(r, k);
  if (!f) return r.up ? '–' : '';
  if (f.nu) return badge('nu', f.nu, cls) + (f.up != null ? ' ' + struck(amt(f.up, CUR[k]), cls) : '');
  if (f.price == null) return badge('none', '', cls);
  return cls ? `<i class=${cls}>${amt(f.price, CUR[k])}</i>` : amt(f.price, CUR[k]);
};
