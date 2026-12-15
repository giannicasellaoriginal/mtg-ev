// The rules, markup and words of the product lists, written once for the build (plist.ts, cells.ts, badge.ts) and the
// browser (scripts/list.ts). Only pure functions: no file access, so no import of sets.ts, products.ts or rules.ts;
// what comes from the data (badge codes, market names) is passed in.
import { fmtRet, money, ratio, shortDate } from './format';

export const STEP = 100; // rows shown at a time
export const MIN_VALUE = 1; // the ranking rule's minimums (DECISIONS 86, 101)
export const MIN_PRICE = 1;

// A product's figures on one market at one bulk threshold. `value0`: the value counting every card. A price not used
// (117): `nu` its code, `up` the price and `uret` the return it would give.
export interface Fig { value: number; value0: number; price: number | null; ret: number | null; nu: string | null; up: number | null; uret: number | null }

// Return at threshold t = (value at t − sealed price) ÷ sealed price; at 0 the published return `ret0`.
export const retAt = (t: number, value: number, price: number | null, ret0: number | null) =>
  price == null || ret0 == null ? null : t ? (value - price) / price : ret0;

// The figures of a market cell of list.json (plist.ts cell()) at threshold t (`bk`: all thresholds); null when not shown.
export function figOf(m: any, t: number, bk: number[]): Fig | null {
  const value = Array.isArray(m) ? (t ? m[2 + bk.indexOf(t)] : m[0]) : null;
  if (value == null) return null;
  const nu = typeof m[1] === 'string' ? m[1] : null, price = nu ? null : m[1], up = m[6] ?? null;
  return { value, value0: m[0], price, ret: retAt(t, value, price, m[2]), nu, up, uret: retAt(t, value, up, m[7] ?? null) };
}

// Return order: a product is ranked only with a value and a price (one not used counts, 117) of at least the minimums;
// its key is the return to 0.1 point. null: not ranked.
export const retKey = (f: Fig | null) => {
  const ret = f && (f.ret ?? f.uret);
  return f && ret != null && (f.price ?? f.up)! >= MIN_PRICE && f.value0 >= MIN_VALUE ? Math.round(ret * 1000) : null;
};
// The key of a row in a sort, smallest first (release dates: latest first), or null when it has no such figure.
export const sortKey = (sort: string, f: Fig | null, release: string | null): number | string | null => {
  if (sort === 'return') { const k = retKey(f); return k == null ? null : -k; }
  if (sort === 'value') return f ? -Math.round(f.value * 100) : null;
  if (sort === 'price') return f?.price ? Math.round(f.price * 100) : null;
  return sort === 'newest' ? release || null : 0;
};

export const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
export const amt = (v: number, cur: string) => money(v, cur, v >= 100 ? 0 : 2); // no cents from 100 up

export const NOT_SHOWN = '/methodology/#not-shown';
const more = (text: string) => `<a class=more href="${NOT_SHOWN}">${text} →</a>`;
const STAGES: Record<string, string> = { upcoming: 'Upcoming', just_released: 'Just released' };
// The one badge for "no number" (DECISIONS 117): no sealed price (grey), a sealed price not used (amber), a market not
// shown or a product held back (grey). s = fixed summary, or pre + the code's label (without its parenthesis); t = tip.
const KINDS: Record<string, { s?: string; pre?: string; g: string; dflt?: string; t: (why: string) => string }> = {
  none: { s: 'No price', g: ' g', t: () => `No sealed price on this market today, so no return is shown. ${more('When a number is missing')}` },
  nu: { pre: '⚠ Price not used: ', g: '', dflt: 'not a real price', t: (why) => `Sealed price not used. ${why} ${more('When a price is not used')}` },
  hid: { pre: 'Not shown: ', g: ' g', dflt: 'not enough reliable prices', t: (why) => `Not shown on this market: ${why}. ${more("When a market isn't shown")}` },
  held: { pre: 'Not shown: ', g: ' g', dflt: 'failed an automatic check', t: (why) => `Held back by an automatic check: ${why}. ${more('Products held back')}` },
};
// Kind -> code -> its words from rules.json (badge.ts).
export type Codes = Record<string, Record<string, { label: string; why: string }>>;

// `cls` below: the market class (e / u) of a two-market row.
// A price or return not used, struck through with an accessible "not used".
export const struck = (x: string, cls = '') => `<s${cls && ` class=${cls}`}>${x}<span class=sr> (not used)</span></s>`;
export const estPill = '<span class=est>Estimate</span>';
// An upcoming product's value: "at least" in words (screen readers), "≥" and the Estimate pill (never a plain number).
export const estimate = (x: string) => `<span class=sr>at least </span><span aria-hidden=true>≥ </span>${x}${estPill}`;
// The grey tag by the name of an upcoming product: its stage in words (DECISIONS 121).
export const stageTag = (stage: string) => `<span class="tag g">${STAGES[stage] ?? stage}</span>`;
export function badgeHtml(codes: Codes, kind: string, code = '', cls = '') {
  const k = KINDS[kind], c = codes[kind]?.[code] ?? { label: code.replace(/_/g, ' '), why: '' };
  const label = esc(c.label || k.dflt || '');
  return `<details class="nub${k.g}${cls && ` ${cls}`}" name=info><summary>${k.s ?? k.pre + label.replace(/\s*\(.*$/, '')}<span aria-hidden=true> ⓘ</span></summary><div class=tip role=note>${k.t(esc(c.why || c.label || k.dflt || ''))}</div></details>`;
}

// The figure cells of a row. An upcoming product's (`up`) value and return are floors (DECISIONS 121).
export const valueHtml = (f: Fig, up: boolean, cur: string) => (up ? estimate(amt(f.value, cur)) : amt(f.value, cur));
// Return, or the one a price not used would give (struck), or nothing.
export const retHtml = (f: Fig, up: boolean) =>
  f.ret != null ? (up ? estimate(fmtRet(f.ret)) : fmtRet(f.ret)) : f.uret != null ? struck(fmtRet(f.uret)) : '';
// The return bar's style attribute (the same length for a struck return).
export const barAttr = (f: Fig | null, up: boolean) => { const v = up ? null : f?.ret ?? f?.uret; return v != null ? ` style=--v:${ratio(v)}` : ''; };
// Sealed price: the amount, or the badge (with the struck price when not used).
export const priceHtml = (codes: Codes, f: Fig, cur: string, cls = '') => {
  if (f.nu) return badgeHtml(codes, 'nu', f.nu, cls) + (f.up != null ? ' ' + struck(amt(f.up, cur), cls) : '');
  if (f.price == null) return badgeHtml(codes, 'none', '', cls);
  return cls ? `<i class=${cls}>${amt(f.price, cur)}</i>` : amt(f.price, cur);
};

// One row of a list in one market: product (with its stage tag and release date when upcoming) · set · sealed · value ·
// return with its bar. `held`: the code of a product held back ('' if unnamed), else null; `hid`: of a market not shown.
export interface ListRow { id: string; name: string; set: string; setName: string; up: { release: string; stage: string } | null; held: string | null; f: Fig | null; hid: string }
export function rowHtml(codes: Codes, r: ListRow, cur: string) {
  const { f, up } = r;
  const h = `<tr><td><a href="/p/${r.id}/">${esc(r.name)}</a>${up ? ` ${stageTag(up.stage)} <span class=muted>${shortDate(up.release)}</span>` : ''}<td><abbr title="${esc(r.setName)}">${esc(r.set)}</abbr>`;
  if (up && !f && !r.hid) return h + '<td>–<td>–<td>–</tr>'; // contents not published
  if (r.held != null) return h + `<td colspan=3 class=na>${badgeHtml(codes, 'held', r.held)}</tr>`;
  if (!f) return h + `<td colspan=3 class=na>${badgeHtml(codes, 'hid', r.hid)}</tr>`;
  const bar = barAttr(f, !!up), ret = retHtml(f, !!up);
  return h + `<td>${priceHtml(codes, f, cur)}<td>${valueHtml(f, !!up, cur)}<td>${bar ? `<span${bar}>${ret}</span>` : ret}</tr>`;
}

// The words of the sort control and of the sentence above the list: each sort's name, its order and the reversed one,
// what the ordered rows have, and the rest.
export const SORTS: Record<string, { label: string; dirs: [string, string]; what?: string; rest?: string }> = {
  return: { label: 'Return', dirs: ['best first', 'worst first'], what: 'ranked', rest: 'not ranked' },
  value: { label: 'Value', dirs: ['highest first', 'lowest first'], what: 'with a value', rest: 'without one' },
  price: { label: 'Price', dirs: ['low to high', 'high to low'], what: 'with a sealed price', rest: 'without one' },
  name: { label: 'Name', dirs: ['A–Z', 'Z–A'] },
  newest: { label: 'Release', dirs: ['newest first', 'oldest first'], what: 'with a release date', rest: 'without one' },
};
// After the name of the sort in force.
export const sortOn = (sort: string, rev = false) => `: ${SORTS[sort].dirs[+rev]} <span aria-hidden=true>⇅</span><span class=sr>, reverse the order</span>`;
// The bulk threshold in sentences.
export const sayBulk = (t: number, cur: string) => (t ? `cards under ${money(t, cur, 0)} count as 0` : `every card counts (bulk threshold ${money(t, cur, 0)})`);
const num = (n: number) => n.toLocaleString('en-US');
// The sentence that states what the list shows, in what order: `n` rows in order, then `rest`; `struck` of the n by a
// price not used; `hidden` by the usable-price checkbox; `all`: the tab with every product.
export interface Said { title: string; label: string; cur: string; sort: string; rev: boolean; t: number; q: string; n: number; rest: number; shown: number; struck: number; hidden: number; all: boolean }
export function sayList(s: Said) {
  const o = SORTS[s.sort], q = esc(s.q), total = s.n + s.rest;
  const hid = s.hidden ? ` Hidden: ${num(s.hidden)} without a usable sealed price on ${s.label}. <a href="?usable=0">Show them</a>` : '';
  if (!total) return (s.q ? `Nothing ${s.hidden ? 'shown ' : ''}in ${s.title.toLowerCase()} matches “${q}”.${s.hidden ? '' : ` Try ${s.all ? '' : 'All, or '}fewer words.`}` : 'No products shown.') + hid;
  return `${s.title} on ${s.label}${s.q ? ` matching “${q}”` : ''}, by ${o.label.toLowerCase()}, ${o.dirs[+s.rev]}, ${sayBulk(s.t, s.cur)}`
    + (o.what ? `: ${num(s.n)} ${o.what}${s.struck ? ` (${num(s.struck)} by a struck price not used)` : ''}${s.rest ? `, then ${num(s.rest)} ${o.rest}, A–Z` : ''}` : '')
    + `. <span class=ln>Showing ${num(s.shown)} of ${num(total)}.${hid}</span>`;
}
