// Rankings (v0.7 R3, DECISIONS 86): per product group and market, every eligible product by return, value and price.
// Eligible (PM ruling 2): passes its checks, the market is shown, a sealed price on that market (its own price, never
// converted), sealed price and value each at least 1 (EUR or USD; the floor on the price is Iris6's addition,
// DECISIONS 86: a 0.02 sealed price made a +49,881,124% "best deal"). Ranks: standard competition ranking on the figure as shown (return to
// 0.1 point, money to the cent): equal figures share a rank, the next rank skips (1, 2, 2, 4); ties listed A-Z.
// One ranking computed once per build and shared by /rank/ pages, product-page rank lines and home.
import { chance, money } from './format';
import { CUR, GROUPS, MARKETS, MKT, fig, ratio, rows, type Row } from './sets';

export const PAGE = 250; // rows per full-list page
export const TOP = 50; // best and worst on a group page
export const MIN_VALUE = 1;
export const MIN_PRICE = 1;

// Group names in sentences ("12th best return of 515 booster packs").
export const GROUP_NOUN: Record<string, { one: string; many: string; title: string }> = {
  packs: { one: 'booster pack', many: 'booster packs', title: 'Booster packs' },
  boxes: { one: 'box or case', many: 'boxes and cases', title: 'Boxes & cases' },
  bundles: { one: 'bundle', many: 'bundles', title: 'Bundles' },
  decks: { one: 'deck', many: 'decks', title: 'Decks' },
  collections: { one: 'collection', many: 'collections', title: 'Collections' },
};
export const RANK_SORTS = [
  { key: 'return', label: 'Return', order: 'by return, best first' },
  { key: 'value', label: 'Value', order: 'by value of the cards, highest first' },
  { key: 'price', label: 'Price', order: 'by sealed price, cheapest first' },
] as const;

export const rankHref = (g: string, k: string) => `/rank/${g}-${MKT[k]}/`;
export const allHref = (g: string, k: string, sort = 'return', page = 1) =>
  `${rankHref(g, k)}all/${sort === 'return' ? '' : `${sort}/`}${page > 1 ? `${page}/` : ''}`;

export interface Entry { r: Row; price: number; value: number; ret: number; chance: number | null; rank: number; pos: number }
export interface Ranking {
  g: string; k: string; total: number;
  orders: Record<string, Entry[]>; // return / value / price, each with its own rank and pos (1-based)
  out: { held: number; hidden: number; noPrice: number; notUsed: number; cheap: number; low: number };
}

const shown = (r: Row, k: string) => r.status === 'ok' && !!r.markets[k] && r.markets[k].shown !== false;
const byName = (a: Entry, b: Entry) => a.r.name.localeCompare(b.r.name, 'en') || a.r.id.localeCompare(b.r.id);
const KEYS: Record<string, (e: Omit<Entry, 'rank' | 'pos'>) => number> = {
  return: (e) => -Math.round(e.ret * 1000), // as shown: 0.1 point
  value: (e) => -Math.round(e.value * 100),
  price: (e) => Math.round(e.price * 100),
};

let _all: Map<string, Ranking> | null = null;
export function rankings(): Map<string, Ranking> {
  if (_all) return _all;
  _all = new Map();
  for (const G of GROUPS) for (const k of MARKETS) {
    const members = rows().filter((r) => GROUPS[r.group].key === G.key);
    const out = { held: 0, hidden: 0, noPrice: 0, notUsed: 0, cheap: 0, low: 0 };
    const base: Omit<Entry, 'rank' | 'pos'>[] = [];
    for (const r of members) {
      if (r.status !== 'ok') { out.held++; continue; }
      if (!shown(r, k)) { out.hidden++; continue; }
      const f = fig(r, k)!;
      if (f.price == null || f.ret == null) { if (f.nu) out.notUsed++; else out.noPrice++; continue; }
      if (!(f.price >= MIN_PRICE)) { out.cheap++; continue; }
      if (!(f.value >= MIN_VALUE)) { out.low++; continue; }
      const sw = r.markets[k].share_worth_more;
      base.push({ r, price: f.price, value: f.value, ret: f.ret, chance: r.rnd[k] && sw != null ? sw : null });
    }
    const orders: Record<string, Entry[]> = {};
    for (const s of RANK_SORTS) {
      const key = KEYS[s.key];
      const list = base.map((e) => ({ ...e, rank: 0, pos: 0 })).sort((a, b) => key(a) - key(b) || byName(a, b));
      list.forEach((e, i) => { e.pos = i + 1; e.rank = i > 0 && key(list[i - 1]) === key(e) ? list[i - 1].rank : i + 1; });
      orders[s.key] = list;
    }
    _all.set(`${G.key}-${k}`, { g: G.key, k, total: members.length, orders, out });
  }
  return _all;
}
export const ranking = (g: string, k: string) => rankings().get(`${g}-${k}`)!;
export const pagesOf = (n: number) => Math.max(1, Math.ceil(n / PAGE));

// Where a product stands by return in one market (product-page rank line), or why it isn't ranked.
export function standing(id: string, groupKey: string, k: string) {
  const R = ranking(groupKey, k);
  const list = R.orders.return;
  const e = list.find((x) => x.r.id === id);
  if (!e) return { R, e: null as Entry | null, href: '' };
  // Worst-side rank: how many rank strictly below, + 1 (ties share it too).
  const worse = list.filter((x) => x.rank > e.rank).length;
  return { R, e, worst: worse + 1, tied: list.some((x) => x !== e && x.rank === e.rank), href: `${allHref(groupKey, k, 'return', Math.ceil(e.pos / PAGE))}#n${e.pos}` };
}

// Why a product of a ranking's group isn't in it (one market), or null when it is.
export function whyNot(r: Row, k: string): string | null {
  if (r.status !== 'ok') return 'its figures are held back';
  if (!shown(r, k)) return `its value isn't shown on that market`;
  const f = fig(r, k)!;
  if (f.nu) return 'its sealed price there is not used (clearly not a real price)';
  if (f.price == null) return 'it has no sealed price there';
  if (!(f.price >= MIN_PRICE)) return `its sealed price there is under ${money(MIN_PRICE, CUR[k], 0)}`;
  if (!(f.value >= MIN_VALUE)) return `its cards are worth under ${money(MIN_VALUE, CUR[k], 0)}`;
  return null;
}

export const ordinal = (n: number) =>
  n.toLocaleString('en-US') + (n % 100 >= 11 && n % 100 <= 13 ? 'th' : (['th', 'st', 'nd', 'rd'][n % 10] ?? 'th'));

// The eligibility sentence every ranking page states, with the count of products not ranked and why.
export function outText(R: Ranking): string {
  const cur = CUR[R.k];
  const parts = [
    R.out.noPrice && `${R.out.noPrice} with no sealed price there`,
    R.out.notUsed && `${R.out.notUsed} with a sealed price not used (clearly not a real price)`,
    R.out.hidden && `${R.out.hidden} not shown on that market (too many unpriced cards)`,
    R.out.cheap && `${R.out.cheap} with a sealed price under ${money(MIN_PRICE, cur, 0)}`,
    R.out.low && `${R.out.low} worth under ${money(MIN_VALUE, cur, 0)}`,
    R.out.held && `${R.out.held} held back by a check`,
  ].filter(Boolean) as string[];
  return parts.join(', ');
}

const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const sret = (v: number) => {
  const t = Math.abs(Math.round(v * 1000) / 10).toFixed(1);
  return `${t === '0.0' ? '±' : v > 0 ? '+' : '−'}${t}%`;
};
// One single-market row (budget 230 B, DECISIONS 86): rank, product, set, sealed, value, return with its bar, chance.
// `anchor`: an id on the row (full lists) so a product page can link to it. Optional </td> left out.
export const rowHtml = (e: Entry, k: string, anchor = false, ch = true) => {
  const cur = CUR[k];
  return `<tr${anchor ? ` id="n${e.pos}"` : ''}><td>${e.rank}<td><a href="/p/${e.r.id}/">${esc(e.r.name)}</a><td>${e.r.set}`
    + `<td>${money(e.price, cur)}<td>${money(e.value, cur)}<td><span style=--v:${ratio(e.ret)}>${sret(e.ret)}</span>`
    + (ch ? `<td>${e.chance == null ? 'fixed' : chance(e.chance)}` : '') + '</tr>';
};
export const rowsHtml = (es: Entry[], k: string, anchor = false, ch = true) => es.map((e) => rowHtml(e, k, anchor, ch)).join('');
export { MARKETS, MKT, GROUPS };
