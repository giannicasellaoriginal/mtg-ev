// /products/ (v0.8 sketch, DECISIONS 95): the one list of every product. One compact row per product is published at
// /data/list.json; public/products.js sorts and filters it in the browser. The page's first view (booster packs by
// return, both markets, first STEP rows) is rendered here with the same rules, so it reads the same without JS.
// Rules (shared with public/products.js, keep in step):
// - Return order ranks a product only under the rankings' rule (lib/rank.ts): checks passed, market shown, a sealed
//   price there, price and value each at least 1; by return to 0.1 point, ties A-Z. The others follow, A-Z.
// - Value order: products with a shown value; price order: products with a sealed price; the rest follow, A-Z.
// - Name: A-Z. Newest: set release date, newest first, ties A-Z.
import { money } from './format';
import { CUR, GROUPS, MARKETS, fig, fmtRet, ratio, rows, sets, type Row } from './sets';
import { MIN_PRICE, MIN_VALUE } from './rank';

export const STEP = 100;
export const TYPES = [...GROUPS.map((g) => g.key), 'all'];
export const TYPE_TAB: Record<string, string> = { packs: 'Packs', boxes: 'Boxes', bundles: 'Bundles', decks: 'Decks', collections: 'Collections', all: 'All' };
export const TYPE_TITLE: Record<string, string> = { packs: 'Booster packs', boxes: 'Boxes and cases', bundles: 'Bundles', decks: 'Decks', collections: 'Collections', all: 'All products' };
export const MK: Record<string, string> = { cardmarket: 'eur', tcgplayer: 'usd' };
export const groupKey = (r: Row) => GROUPS[r.group].key;
export const typeCount = (t: string) => (t === 'all' ? rows().length : rows().filter((r) => groupKey(r) === t).length);
export const typeHref = (t: string, k = 'cardmarket') => `/products/?type=${t}${k === 'cardmarket' ? '' : `&mkt=${MK[k]}`}`;

const r2 = (v: number) => Math.round(v * 100) / 100;
// One market of a row: [value, sealed price (0 = price not used, null = none), return] or 0 (no figures).
const cell = (r: Row, k: string) => {
  const f = fig(r, k);
  if (!f) return 0;
  return [r2(f.value), f.price != null ? r2(f.price) : f.nu ? 0 : null, f.ret != null ? Math.round(f.ret * 10000) / 10000 : null];
};
// /data/list.json: { built, groups, sets: {code: [name, released]},
//   rows: [[id, name, set, group index, cardmarket, tcgplayer, held back (1) or 0]] }.
export function listData(built: string): string {
  const S: Record<string, [string, string]> = {};
  for (const s of sets().values()) S[s.code] = [s.name, s.released];
  const R = rows().map((r) => [r.id, r.name, r.set, r.group, ...MARKETS.map((k) => cell(r, k)), r.status === 'ok' ? 0 : 1]);
  return JSON.stringify({ built, groups: GROUPS.map((g) => g.key), sets: S, rows: R });
}

// The default view, server side: one type, one market, by return (rankings' rule), ranked first then the rest A-Z.
const byName = (a: Row, b: Row) => a.name.localeCompare(b.name, 'en') || a.id.localeCompare(b.id);
export function byReturn(t: string, k: string) {
  const list = t === 'all' ? rows() : rows().filter((r) => groupKey(r) === t);
  const ranked: { r: Row; key: number }[] = [], rest: Row[] = [];
  for (const r of list) {
    const f = fig(r, k);
    if (f && f.ret != null && f.price! >= MIN_PRICE && f.value >= MIN_VALUE) ranked.push({ r, key: Math.round(f.ret * 1000) });
    else rest.push(r);
  }
  ranked.sort((a, b) => b.key - a.key || byName(a.r, b.r));
  return { ranked: ranked.map((x) => x.r), rest: rest.sort(byName), total: list.length };
}

const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const amt = (v: number, cur: string) => money(v, cur, v >= 100 ? 0 : 2);
// One row: product · set · sealed · value · return with its bar. Same markup as public/products.js row().
export function rowHtml(r: Row, k: string, setNames: Map<string, string>) {
  const f = fig(r, k), cur = CUR[k];
  let h = `<tr><td><a href="/p/${r.id}/">${esc(r.name)}</a><td><abbr title="${esc(setNames.get(r.set) ?? r.set)}">${esc(r.set)}</abbr>`;
  if (r.status !== 'ok') return h + '<td colspan=3 class=na>held back</tr>';
  if (!f) return h + '<td colspan=3 class=na title="not shown on this market">n/a</tr>';
  h += f.price != null ? `<td>${amt(f.price, cur)}` : f.nu ? '<td class=na title="price not used">–' : '<td class=na>–';
  h += `<td>${amt(f.value, cur)}`;
  h += f.ret != null ? `<td><span style=--v:${ratio(f.ret)}>${fmtRet(f.ret)}</span>` : '<td class=na>–';
  return h + '</tr>';
}

// The sentence that states what the list shows, in what order (same words as products.js say()).
export const sayReturn = (t: string, label: string, cur: string, n: number, rest: number, shown: number) =>
  `${TYPE_TITLE[t]} on ${label}, best return first: ${n.toLocaleString('en-US')} ranked by return` +
  (rest ? `, then ${rest.toLocaleString('en-US')} not ranked (no sealed price there, or price or value under ${money(1, cur, 0)}), A–Z` : '') +
  `. Showing ${shown.toLocaleString('en-US')} of ${(n + rest).toLocaleString('en-US')}.`;
