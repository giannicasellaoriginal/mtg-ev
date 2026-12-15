// /products/ (v0.8, DECISIONS 95, 100, 101): the one list of every product. One compact row per product is published
// at /data/list.json; scripts/list.ts sorts and filters it in the browser. The page's first view (all products by
// return, both markets, bulk threshold 0, first STEP rows) is rendered here with the same rules, so it reads the same
// without JS. The landing tiles and the product pages' rank line use the same order.
// Rules (their code is lib/listrow.ts, shared with the browser):
// - Return order ranks a product only under the ranking rule: checks passed, market shown, a sealed price there,
//   price and value (counting every card) each at least 1 (DECISIONS 86, 101); by return at the chosen bulk threshold
//   to 0.1 point, ties A-Z. The others follow, A-Z. Return at threshold t = (value at t − sealed price) ÷ sealed price.
//   A price not used is ranked by the return it would give (`unused_return`, shown struck through, DECISIONS 117), its
//   price held to the same minimum; the home tiles and rank lines count only returns of prices in use (`used`).
// - Value order: products with a shown value (at the threshold); price order: products with a sealed price; the rest
//   follow, A-Z.
// - Name: A-Z. Newest: set release date, newest first, ties A-Z.
import { money } from './format';
import { BK, CUR, GROUPS, MARKETS, fig, listRows, type Row } from './sets';
import { CODES, nuOf } from './badge';
import { MIN_PRICE, MIN_VALUE, retKey, rowHtml as listRowHtml, sayList } from './listrow';
import { groupLabels } from './rules';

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
export const typeCount = (t: string) => listRows(false).filter((r) => inType(r, t)).length;
// A sealed price in use on the market: what "Hide products without a usable sealed price" keeps (DECISIONS 106).
export const usable = (r: Row, k: string) => fig(r, k)?.price != null;
export const typeHref = (t: string, k = 'cardmarket') => `/products/?type=${t}${k === 'cardmarket' ? '' : `&mkt=${MK[k]}`}`;

const r2 = (v: number) => Math.round(v * 100) / 100;
// One market of a row: [value, sealed price (the reason's code, e.g. "markets_disagree", when not used; null = none), return, value at 1, at 2, at 5] (the
// last three as rows() rounds them, 4 dp: listrow.ts figOf computes the return at a threshold from them) or 0 (no figures).
// A market not shown: the code of its reason (string, '' if none); absent: 0. A price not used adds [price, return] at
// the end (the return at threshold 0; figOf computes the others from the value).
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
// Soonest release first (upcoming products, DECISIONS 121).
export const byRelease = (a: Row, b: Row) => a.up!.release.localeCompare(b.up!.release) || byName(a, b);
const memo = new Map<string, { ranked: Row[]; used: Row[]; rest: Row[]; total: number }>();
export function byReturn(type: string, k: string, t = 0, up = false) {
  const key = `${type}|${k}|${t}|${up}`;
  if (memo.has(key)) return memo.get(key)!;
  const list = listRows(up).filter((r) => inType(r, type));
  const ranked: { r: Row; key: number }[] = [], rest: Row[] = [];
  for (const r of list) { const key = retKey(fig(r, k, t)); if (key != null) ranked.push({ r, key }); else rest.push(r); }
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
    const keys = ranked.map((x) => retKey(fig(x, k, t))!); // descending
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

// One row of the static first view (threshold 0).
export const rowHtml = (r: Row, k: string, setNames: Map<string, string>) => listRowHtml(CODES, {
  id: r.id, name: r.name, set: r.set, setName: setNames.get(r.set) ?? r.set, up: r.up,
  held: r.status === 'ok' || r.status === 'upcoming' ? null : r.held, f: fig(r, k), hid: r.hid[k] ?? '',
}, CUR[k]);

// The sentence above that view.
export const sayReturn = (title: string, label: string, cur: string, n: number, rest: number, shown: number, struck = 0, hidden = 0) =>
  sayList({ title, label, cur, sort: 'return', rev: false, t: 0, q: '', n, rest, shown, struck, hidden, all: true });
