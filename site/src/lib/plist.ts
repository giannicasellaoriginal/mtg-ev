// /products/ (v0.8, DECISIONS 95, 100, 101): the one list of every product. One compact row per product is published
// at /data/list.json; public/products.js sorts and filters it in the browser. The page's first view (all products by
// return, both markets, bulk threshold 0, first STEP rows) is rendered here with the same rules, so it reads the same
// without JS. The landing tiles and the product pages' rank line use the same order.
// Rules (shared with public/products.js, keep in step):
// - Return order ranks a product only under the ranking rule: checks passed, market shown, a sealed price there,
//   price and value (counting every card) each at least 1 (DECISIONS 86, 101); by return at the chosen bulk threshold
//   to 0.1 point, ties A-Z. The others follow, A-Z. Return at threshold t = (value at t − sealed price) ÷ sealed price.
//   A price not used is ranked by the return it would give (`unused_return`, shown struck through, DECISIONS 117), its
//   price held to the same minimum; the home tiles and rank lines count only returns of prices in use (`used`).
// - Value order: products with a shown value (at the threshold); price order: products with a sealed price; the rest
//   follow, A-Z.
// - Name: A-Z. Newest: set release date, newest first, ties A-Z.
import { money, shortDate } from './format';
import { BK, CUR, GROUPS, MARKETS, fig, listRows, type Row } from './sets';
import { badge, nuOf, stageTag } from './badge';
import { priceCell, retBar, retCell, valueCell } from './cells';
import { groupLabels } from './rules';

export const STEP = 100;
export const MIN_VALUE = 1;
export const MIN_PRICE = 1;
// Quick tabs (DECISIONS 117): the groups of rules.json `groups` and "to check", in this order (list.json `quick`).
export const QUICK: [string, string][] = [...Object.entries(groupLabels), ['to_check', 'To check']];
// The tabs of /products/ in order (quick tabs, then All, the default, and the types) and their labels; TYPE_TITLE names the tab in sentences.
export const TYPES = [...QUICK.map(([q]) => q), 'all', ...GROUPS.map((g) => g.key)];
export const TYPE_TAB: Record<string, string> = { ...Object.fromEntries(QUICK), packs: 'Packs', boxes: 'Boxes', bundles: 'Bundles', decks: 'Decks', collections: 'Collections', all: 'All' };
export const TYPE_TITLE: Record<string, string> = { ...Object.fromEntries(QUICK), packs: 'Booster packs', boxes: 'Boxes and cases', bundles: 'Bundles', decks: 'Decks', collections: 'Collections', all: 'All products' };
// Group names in sentences ("12th best return of 515 booster packs").
export const GROUP_NOUN: Record<string, { one: string; many: string }> = {
  packs: { one: 'booster pack', many: 'booster packs' },
  boxes: { one: 'box or case', many: 'boxes and cases' },
  bundles: { one: 'bundle', many: 'bundles' },
  decks: { one: 'deck', many: 'decks' },
  collections: { one: 'collection', many: 'collections' },
};
export const MK: Record<string, string> = { cardmarket: 'eur', tcgplayer: 'usd' };
export const groupKey = (r: Row) => GROUPS[r.group].key;
export const inQuick = (r: Row, q: string) => (q === 'to_check' ? r.toCheck : r.groups.includes(q));
// A tab's rows: a product type, a quick tab or all.
export const inType = (r: Row, t: string) => t === 'all' || groupKey(r) === t || inQuick(r, t);
export const typeCount = (t: string) => listRows().filter((r) => inType(r, t)).length;
// A sealed price in use on the market: what "Hide products without a usable sealed price" keeps (DECISIONS 106).
export const usable = (r: Row, k: string) => fig(r, k)?.price != null;
export const typeHref = (t: string, k = 'cardmarket') => `/products/?type=${t}${k === 'cardmarket' ? '' : `&mkt=${MK[k]}`}`;

const r2 = (v: number) => Math.round(v * 100) / 100;
// One market of a row: [value, sealed price (the reason's code, e.g. "markets_disagree", when not used; null = none), return, value at 1, at 2, at 5] (the
// last three as rows() rounds them, 4 dp: products.js computes the return at a threshold from them) or 0 (no figures).
// A market not shown: the code of its reason (string, '' if none); absent: 0. A price not used adds [price, return] at
// the end (the return at threshold 0; products.js computes the others from the value).
const r4 = (v: number) => Math.round(v * 10000) / 10000;
const cell = (r: Row, k: string) => {
  const f = fig(r, k);
  if (!f) return k in r.markets ? r.hid[k] ?? '' : 0;
  return [r2(f.value), f.price != null ? r2(f.price) : f.nu ?? null, f.ret != null ? r4(f.ret) : null,
    ...BK.filter((t) => t > 0).map((t) => r.sell[k]?.[t] ?? null), ...(f.up != null ? [r2(f.up), f.uret != null ? r4(f.uret) : null] : [])];
};
// /data/list.json: { built, groups, quick, sets: {code: [name, released]},
//   rows: [[id, name, set, group index, cardmarket, tcgplayer, held back (its reason code, or 1) or 0, quick filters (bit i = quick[i]),
//   release date, stage (upcoming rows only)]] }. /data/list.json has the released products, /data/upcoming.json the upcoming
//   ones (DECISIONS 121): there the price is the official price and the return a floor.
export function listData(built: string, up = false): string {
  const S: Record<string, [string, string]> = {};
  const list = listRows(up);
  for (const r of list) S[r.set] = [r.setName, r.released];
  const R = list.map((r) => [r.id, r.name, r.set, r.group, ...MARKETS.map((k) => cell(r, k)), r.status === 'ok' || r.status === 'upcoming' ? 0 : r.held || 1,
    QUICK.reduce((b, [q], i) => b | (inQuick(r, q) ? 1 << i : 0), 0), ...(r.up ? [r.up.release, r.up.stage] : [])]);
  return JSON.stringify({ built, groups: GROUPS.map((g) => g.key), quick: QUICK.map(([q]) => q), sets: S, rows: R });
}

// Ranked by return under the ranking rule (value counting every card, so the same products rank at every threshold);
// a price not used ranks by its struck return (117).
const ranks = (r: Row, k: string) => {
  const f = fig(r, k);
  return !!f && (f.ret ?? f.uret) != null && (f.price ?? f.up)! >= MIN_PRICE && f.value0 >= MIN_VALUE;
};
// Why a product isn't ranked by return on a market, or null when it is.
export function whyNot(r: Row, k: string): string | null {
  if (r.status !== 'ok') return 'its figures are held back';
  const f = fig(r, k);
  if (!f) return `its value isn't shown on that market`;
  if (f.nu) return `its sealed price there is not used (${nuOf(f.nu).label.toLowerCase()})`;
  if (f.price == null || f.ret == null) return 'it has no sealed price there';
  if (!(f.price >= MIN_PRICE)) return `its sealed price there is under ${money(MIN_PRICE, CUR[k], 0)}`;
  if (!(f.value0 >= MIN_VALUE)) return `its cards are worth under ${money(MIN_VALUE, CUR[k], 0)}`;
  return null;
}

// The return order of one type, market and threshold: ranked first, then the rest A-Z.
const byName = (a: Row, b: Row) => a.name.localeCompare(b.name, 'en') || a.id.localeCompare(b.id);
const retKey = (r: Row, k: string, t: number) => { const f = fig(r, k, t)!; return Math.round((f.ret ?? f.uret!) * 1000); };
// Soonest release first (upcoming products, DECISIONS 121).
export const byRelease = (a: Row, b: Row) => a.up!.release.localeCompare(b.up!.release) || byName(a, b);
const memo = new Map<string, { ranked: Row[]; used: Row[]; rest: Row[]; total: number }>();
export function byReturn(type: string, k: string, t = 0, up = false) {
  const key = `${type}|${k}|${t}|${up}`;
  if (memo.has(key)) return memo.get(key)!;
  const list = listRows(up).filter((r) => inType(r, type));
  const ranked: { r: Row; key: number }[] = [], rest: Row[] = [];
  for (const r of list) if (ranks(r, k)) ranked.push({ r, key: retKey(r, k, t) }); else rest.push(r);
  ranked.sort((a, b) => b.key - a.key || byName(a.r, b.r));
  const rr = ranked.map((x) => x.r);
  const out = { ranked: rr, used: rr.filter((r) => !fig(r, k)!.nu), rest: rest.sort(byName), total: list.length };
  memo.set(key, out);
  return out;
}

// Where a product stands by return in its type (product-page rank line): standard competition ranking on the return
// to 0.1 point (1, 2, 2, 4), and from the bottom the same way; `pos` = its place in the /products/ list.
type Standing = { n: number; rank: number; worst: number; tied: boolean; pos: number };
const stMemo = new Map<string, Map<Row, Standing>>();
export function standing(r: Row, k: string, t: number): Standing | null {
  const g = groupKey(r), key = `${g}|${k}|${t}`;
  let m = stMemo.get(key);
  if (!m) {
    const ranked = byReturn(g, k, t).used, n = ranked.length;
    const keys = ranked.map((x) => retKey(x, k, t)); // descending
    m = new Map();
    let first = 0;
    for (let i = 0; i < n; i++) {
      if (i > 0 && keys[i] !== keys[i - 1]) first = i;
      let last = i;
      while (last + 1 < n && keys[last + 1] === keys[i]) last++;
      m.set(ranked[i], { n, rank: first + 1, worst: n - last, tied: last > first, pos: i + 1 });
    }
    stMemo.set(key, m);
  }
  return m.get(r) ?? null;
}
export const ordinal = (n: number) =>
  n.toLocaleString('en-US') + (n % 100 >= 11 && n % 100 <= 13 ? 'th' : (['th', 'st', 'nd', 'rd'][n % 10] ?? 'th'));

const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
// One row at threshold 0: product (with its stage tag and release date when upcoming) · set · sealed · value · return with its
// bar. Same markup as public/products.js row(). An upcoming product's value and return are floors (lib/cells.ts).
export function rowHtml(r: Row, k: string, setNames: Map<string, string>) {
  const f = fig(r, k);
  const h = `<tr><td><a href="/p/${r.id}/">${esc(r.name)}</a>${r.up ? ` ${stageTag(r.up.stage)} <span class=muted>${shortDate(r.up.release)}</span>` : ''}<td><abbr title="${esc(setNames.get(r.set) ?? r.set)}">${esc(r.set)}</abbr>`;
  if (r.up && !f && !r.hid[k]) return h + '<td>–<td>–<td>–</tr>'; // contents not published
  if (r.status !== 'ok') return h + `<td colspan=3 class=na>${badge('held', r.held)}</tr>`;
  if (!f) return h + `<td colspan=3 class=na>${badge('hid', r.hid[k] ?? '')}</tr>`;
  const bar = retBar(r, k, 0), ret = retCell(r, k, 0);
  return h + `<td>${priceCell(r, k)}<td>${valueCell(r, k, 0)}<td>${bar ? `<span${bar}>${ret}</span>` : ret}</tr>`;
}

// The words of the sort control and of the sentence above the list: each sort's name, its order and the reversed one,
// what the ordered rows have, the rest, the bulk threshold ({m} = the amount). One place for this file, ProductList and
// public/products.js (data-say on the list's table).
export const SAY = {
  sort: { return: ['Return', 'best first', 'worst first'], value: ['Value', 'highest first', 'lowest first'],
    price: ['Price', 'low to high', 'high to low'], name: ['Name', 'A–Z', 'Z–A'], newest: ['Release', 'newest first', 'oldest first'] } as Record<string, string[]>,
  what: { return: 'ranked', value: 'with a value', price: 'with a sealed price', newest: 'with a release date' } as Record<string, string>,
  rest: { return: 'not ranked', value: 'without one', price: 'without one', newest: 'without one' } as Record<string, string>,
  struck: 'by a struck price not used',
  on: ': {d} <span aria-hidden=true>⇅</span><span class=sr>, reverse the order</span>', // after the name of the sort in force
  hid: ' Hidden: {n} without a usable sealed price on {m}. <a href="?usable=0">Show them</a>',
  bulk: ['every card counts (bulk threshold {m})', 'cards under {m} count as 0'],
};
// The bulk threshold in sentences.
export const sayBulk = (t: number, cur: string) => SAY.bulk[t ? 1 : 0].replace('{m}', money(t, cur, 0));
// The sentence that states what the list shows, in what order (same as products.js render()).
const nf = (n: number) => n.toLocaleString('en-US');
export const sayReturn = (title: string, label: string, cur: string, n: number, rest: number, shown: number, struck = 0, hidden = 0) =>
  (n + rest ? `${title} on ${label}, by ${SAY.sort.return[0].toLowerCase()}, ${SAY.sort.return[1]}, ${sayBulk(0, cur)}: ${nf(n)} ${SAY.what.return}` + (struck ? ` (${nf(struck)} ${SAY.struck})` : '') +
  (rest ? `, then ${nf(rest)} ${SAY.rest.return}, A–Z` : '') + `. Showing ${nf(shown)} of ${nf(n + rest)}.` : 'No products shown.') +
  (hidden ? SAY.hid.replace('{n}', nf(hidden)).replace('{m}', label) : '');
