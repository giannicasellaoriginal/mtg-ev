// /products/ (v0.8, DECISIONS 95, 100, 101): the one list of every product. One compact row per product is published
// at /data/list.json; public/products.js sorts and filters it in the browser. The page's first view (booster packs by
// return, both markets, bulk threshold 0, first STEP rows) is rendered here with the same rules, so it reads the same
// without JS. The landing tiles and the product pages' rank line use the same order.
// Rules (shared with public/products.js, keep in step):
// - Return order ranks a product only under the ranking rule: checks passed, market shown, a sealed price there,
//   price and value (counting every card) each at least 1 (DECISIONS 86, 101); by return at the chosen bulk threshold
//   to 0.1 point, ties A-Z. The others follow, A-Z. Return at threshold t = (value at t − sealed price) ÷ sealed price.
// - Value order: products with a shown value (at the threshold); price order: products with a sealed price; the rest
//   follow, A-Z.
// - Name: A-Z. Newest: set release date, newest first, ties A-Z.
import { money } from './format';
import { BK, CUR, GROUPS, MARKETS, fig, fmtRet, ratio, rows, sets, type Row } from './sets';
import { nuBadge, nuOf } from './nu';

export const STEP = 100;
export const MIN_VALUE = 1;
export const MIN_PRICE = 1;
export const TYPES = [...GROUPS.map((g) => g.key), 'all'];
export const TYPE_TAB: Record<string, string> = { packs: 'Packs', boxes: 'Boxes', bundles: 'Bundles', decks: 'Decks', collections: 'Collections', all: 'All' };
export const TYPE_TITLE: Record<string, string> = { packs: 'Booster packs', boxes: 'Boxes and cases', bundles: 'Bundles', decks: 'Decks', collections: 'Collections', all: 'All products' };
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
export const typeCount = (t: string) => (t === 'all' ? rows().length : rows().filter((r) => groupKey(r) === t).length);
export const typeHref = (t: string, k = 'cardmarket') => `/products/?type=${t}${k === 'cardmarket' ? '' : `&mkt=${MK[k]}`}`;

const r2 = (v: number) => Math.round(v * 100) / 100;
// One market of a row: [value, sealed price (the reason's code, e.g. "illiquid", when not used; null = none), return, value at 1, at 2, at 5] (the
// last three as rows() rounds them, 4 dp: products.js computes the return at a threshold from them) or 0 (no figures).
const cell = (r: Row, k: string) => {
  const f = fig(r, k);
  if (!f) return 0;
  return [r2(f.value), f.price != null ? r2(f.price) : f.nu ?? null, f.ret != null ? Math.round(f.ret * 10000) / 10000 : null,
    ...BK.filter((t) => t > 0).map((t) => r.sell[k]?.[t] ?? null)];
};
// /data/list.json: { built, groups, sets: {code: [name, released]},
//   rows: [[id, name, set, group index, cardmarket, tcgplayer, held back (1) or 0]] }.
export function listData(built: string): string {
  const S: Record<string, [string, string]> = {};
  for (const s of sets().values()) S[s.code] = [s.name, s.released];
  const R = rows().map((r) => [r.id, r.name, r.set, r.group, ...MARKETS.map((k) => cell(r, k)), r.status === 'ok' ? 0 : 1]);
  return JSON.stringify({ built, groups: GROUPS.map((g) => g.key), sets: S, rows: R });
}

// Ranked by return under the ranking rule (value counting every card, so the same products rank at every threshold).
export const ranks = (r: Row, k: string) => {
  const f = fig(r, k);
  return !!f && !f.nu && f.ret != null && f.price! >= MIN_PRICE && f.value0 >= MIN_VALUE; // never a price not used (105)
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
const retKey = (r: Row, k: string, t: number) => Math.round(fig(r, k, t)!.ret! * 1000);
const memo = new Map<string, { ranked: Row[]; rest: Row[]; total: number }>();
export function byReturn(type: string, k: string, t = 0) {
  const key = `${type}|${k}|${t}`;
  if (memo.has(key)) return memo.get(key)!;
  const list = type === 'all' ? rows() : rows().filter((r) => groupKey(r) === type);
  const ranked: { r: Row; key: number }[] = [], rest: Row[] = [];
  for (const r of list) if (ranks(r, k)) ranked.push({ r, key: retKey(r, k, t) }); else rest.push(r);
  ranked.sort((a, b) => b.key - a.key || byName(a.r, b.r));
  const out = { ranked: ranked.map((x) => x.r), rest: rest.sort(byName), total: list.length };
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
    const { ranked } = byReturn(g, k, t), n = ranked.length;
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
const amt = (v: number, cur: string) => money(v, cur, v >= 100 ? 0 : 2);
// One row at threshold 0: product · set · sealed · value · return with its bar. Same markup as public/products.js row().
export function rowHtml(r: Row, k: string, setNames: Map<string, string>) {
  const f = fig(r, k), cur = CUR[k];
  let h = `<tr><td><a href="/p/${r.id}/">${esc(r.name)}</a><td><abbr title="${esc(setNames.get(r.set) ?? r.set)}">${esc(r.set)}</abbr>`;
  if (r.status !== 'ok') return h + '<td colspan=3 class=na>held back</tr>';
  if (!f) return h + '<td colspan=3 class=na title="not shown on this market">n/a</tr>';
  h += f.price != null ? `<td>${amt(f.price, cur)}` : f.nu ? `<td>${nuBadge(f.nu)}` : '<td class=na>–';
  h += `<td>${amt(f.value, cur)}`;
  h += f.ret != null ? `<td><span style=--v:${ratio(f.ret)}>${fmtRet(f.ret)}</span>` : '<td class=na>–';
  return h + '</tr>';
}

// The bulk threshold in sentences (same words as products.js).
export const sayBulk = (t: number, cur: string) => (t ? `cards under ${money(t, cur, 0)} count as 0 (bulk threshold ${money(t, cur, 0)})` : 'every card counts (bulk threshold 0)');
// The sentence that states what the list shows, in what order (same words as products.js say()).
export const sayReturn = (t: string, label: string, cur: string, n: number, rest: number, shown: number) =>
  `${TYPE_TITLE[t]} on ${label}, best return first, ${sayBulk(0, cur)}: ${n.toLocaleString('en-US')} ranked by return` +
  (rest ? `, then ${rest.toLocaleString('en-US')} not ranked (no sealed price there, or price or value under ${money(1, cur, 0)}), A–Z` : '') +
  `. Showing ${shown.toLocaleString('en-US')} of ${(n + rest).toLocaleString('en-US')}.`;
