// Lists of products and sets (v0.7 R1, DECISIONS 83): one slim row per product (index.json figures plus the few
// fields of the product file a list needs), the five product groups, the order inside a set page, and the headline
// booster pack of each set. Built once per build and shared by set pages, product pages and search.
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { DATA_DIR } from './datadir.js';
import { index, typeLabel } from './products';
import { BULK_CHOICES, markets } from './rules';
import { safeStem } from './safename.js';

export const MARKETS = ['cardmarket', 'tcgplayer'] as const;
export const CUR: Record<string, string> = Object.fromEntries(Object.entries(markets).map(([k, m]) => [k, m.currency]));
// Short class names of the two markets in two-market rows (switch rules in components/Settings.astro).
export const SHORT: Record<string, string> = { cardmarket: 'e', tcgplayer: 'u' };

// The five groups of a set page, in page order (MTGJSON sealed-product categories).
export const GROUPS: { key: string; label: string; cats: string[] }[] = [
  { key: 'packs', label: 'Packs', cats: ['booster_pack'] },
  { key: 'boxes', label: 'Boxes & cases', cats: ['booster_box', 'booster_case', 'limited_aid_case'] },
  { key: 'bundles', label: 'Bundles', cats: ['bundle', 'bundle_case'] },
  { key: 'decks', label: 'Decks', cats: ['deck', 'deck_box', 'multiple_decks'] },
  { key: 'collections', label: 'Collections', cats: ['box_set', 'subset', 'limited_aid_tool', 'kit'] },
];
// v0.8 (DECISIONS 102): a `deck_box` whose name has the word "Case" or "Display" is a sealed case or display of decks
// (157 of 169 on 2026-12-11, e.g. "… Commander Deck Display", "… Starter Kit Case"): it goes with Boxes & cases. The
// other deck_box products (sets of decks, World Championship deck boxes) stay with Decks.
const BOXED = /\b(case|display)\b/i;
export const groupOf = (category: string, name = '') => {
  if (category === 'deck_box' && BOXED.test(name)) return 1;
  const i = GROUPS.findIndex((g) => g.cats.includes(category));
  return i < 0 ? GROUPS.length - 1 : i;
};

// Bulk thresholds (DECISIONS 57, 99) and the class of a figure at one market and threshold in list rows and lines:
// e0 e1 e2 e5 (Cardmarket), u0 … u5 (TCGplayer); the site-wide setting (components/Settings.astro) shows one.
export const BK = BULK_CHOICES;
export const vc = (k: string, t: number) => SHORT[k] + t;
// The variants of a line per threshold in one market: one (class e / u) when all four read the same, else four.
export const perT = (k: string, sig: (t: number) => string) => {
  const s = BK.map(sig);
  return s.every((x) => x === s[0]) ? [{ cls: SHORT[k], t: 0 }] : BK.map((t) => ({ cls: vc(k, t), t }));
};
// A list cell whose figure depends on market and threshold, as compact HTML: one bare string when every variant reads
// the same and has no digits ("–", "n/a"); else per market one <i class=e> when its four thresholds read the same,
// or one <i class=e0> … <i class=e5> each. `only`: the markets to render. `attr`: extra attributes per variant (the return bar's style). A badge
// (lib/badge.ts, starts with <details) is not phrasing content: it takes the variant's class instead of the <i>.
export function vary(f: (k: string, t: number) => string, attr: (k: string, t: number) => string = () => '', only: readonly string[] = MARKETS): string {
  const ks = MARKETS.filter((k) => only.includes(k));
  const all = ks.flatMap((k) => BK.map((t) => f(k, t) + attr(k, t)));
  if (all.every((x) => x === all[0]) && !/\d/.test(all[0])) return all[0];
  const wrap = (cls: string, x: string, a: string) => (x.startsWith('<details class="') ? x.replace('<details class="', `<details class="${cls} `) : `<i class=${cls}${a}>${x}</i>`);
  return ks.map((k) => {
    const xs = BK.map((t) => f(k, t)), as = BK.map((t) => attr(k, t));
    if (xs.every((x, i) => x === xs[0] && as[i] === as[0])) return wrap(SHORT[k], xs[0], as[0]);
    return BK.map((t, i) => wrap(vc(k, t), xs[i], as[i])).join('');
  }).join('');
}

export interface Row {
  id: string; name: string; short: string; set: string; setName: string; released: string;
  category: string; subtype: string | null; type: string; group: number; status: string; reasons: string[];
  held: string; // code of the first reason a held-back product failed a check ('' if none)
  hid: Record<string, string>; // per market not shown: code of its reason ('' if none)
  groups: string[]; toCheck: boolean; // quick filters of /products/ (index row `groups`, `to_check`)
  markets: Record<string, any>; // index.json figures per market: shown, value, pack_price, return, ...
  sell: Record<string, Record<number, number | null>>; // per market, per bulk threshold 1/2/5: sellable value (4 dp)
  up: { release: string; stage: string; priced: boolean; store?: Record<string, string> } | null; // upcoming (DECISIONS 121): lives on /upcoming/ only
  rnd: Record<string, boolean>; // per market: random contents (simulated: chart and chances), not fixed
}

export const setHref = (code: string) => `/s/${safeStem(code.toLowerCase())}/`;
export const SLD = 'SLD';
export const SLD_PAGE = 250;
export const sldHref = (n: number) => (n <= 1 ? setHref(SLD) : `${setHref(SLD)}${n}/`);

// Product name without the set name in front ("Murders at Karlov Manor Play Booster" -> "Play Booster"), used in
// lists inside a set. Sets whose products all start with the same words that differ from the set name ("The Lord of
// the Rings Tales of Middle earth Commander Deck ...") lose those words instead, up to the first word that says what
// the product is (Commander, Deck, Booster, ...), so a row never reads as a bare "Pack" or "Box".
const TYPE_WORDS = new Set(['commander', 'deck', 'decks', 'kit', 'kits', 'booster', 'boosters', 'pack', 'packs', 'box',
  'boxes', 'bundle', 'bundles', 'case', 'set', 'play', 'draft', 'collector', 'jumpstart', 'prerelease', 'theme', 'intro',
  'starter', 'gift', 'fat', 'display', 'event', 'challenger', 'welcome', 'planeswalker', 'duel', 'guild', 'deluxe', 'minimal', 'edition']);
const commonPrefix = (names: string[]) => {
  const ws = names.map((n) => n.split(' '));
  let k = 0;
  while (ws.every((w) => w.length > k + 1 && w[k] === ws[0][k] && !TYPE_WORDS.has(w[k].toLowerCase()))) k++;
  return k ? ws[0].slice(0, k).join(' ') + ' ' : '';
};
const shorten = (name: string, setName: string) =>
  name.startsWith(setName + ' ') && name.length > setName.length + 3 ? name.slice(setName.length + 1) : name;

let _rows: Row[] | null = null;
export function rows(): Row[] {
  if (_rows) return _rows;
  _rows = index.products.map((r: any) => {
    const file = resolve(DATA_DIR, `products/${safeStem(r.id)}.json`);
    const p = existsSync(file) ? JSON.parse(readFileSync(file, 'utf-8')) : {}; // an upcoming product without contents has no file
    const setName = p.set?.name ?? r.set_name ?? r.set;
    return {
      id: r.id, name: r.name, short: shorten(r.name, setName), set: r.set, setName, released: p.set?.released ?? '',
      category: r.category, subtype: p.subtype ?? null, type: typeLabel(r.category, p.subtype), group: groupOf(r.category, r.name),
      status: r.status, reasons: (p.reasons ?? []).map((x: any) => String(x.message).replace(/^not available( yet)?:\s*/i, '')),
      held: p.reasons?.[0]?.code ?? '',
      hid: Object.fromEntries(Object.entries(p.markets ?? {}).filter(([, m]: [string, any]) => m?.shown === false).map(([k, m]: [string, any]) => [k, m.reasons?.[0]?.code ?? ''])),
      groups: r.groups ?? [], toCheck: (r.to_check ?? []).length > 0,
      markets: r.markets ?? {},
      // index.json's sellable_1/_2/_5 (DECISIONS 99), else the product file's sellable_by, rounded as index.json is,
      // so /products/ (list.json) and the pages built here use the very same numbers.
      sell: Object.fromEntries(Object.keys(r.markets ?? {}).map((k) => [k, Object.fromEntries(BK.filter((t) => t > 0).map((t) => {
        const v = r.markets[k]?.[`sellable_${t}`] ?? p.markets?.[k]?.sellable_by?.[String(t)];
        return [t, v == null ? null : Math.round(v * 1e4) / 1e4];
      }))])),
      up: r.upcoming ?? null,
      rnd: Object.fromEntries(Object.entries(p.markets ?? {}).map(([k, m]: [string, any]) => [k, !!m?.mc?.n])),
    };
  });
  return _rows!;
}

// Figures of a row in one market at bulk threshold t, or null when the market isn't shown. Threshold 0: index.json's
// value and return. Above 0: the sellable value, and return = (sellable value − sealed price) ÷ sealed price (76).
// `value0`: the value counting every card (the lists' ranking rule uses it at every threshold, DECISIONS 101).
// A price not used (117): `nu` its code, `up` the price and `uret` the return it would give (`unused_*`, else null).
export const fig = (r: Row, k: string, t = 0) => {
  const m = r.markets[k];
  if (!m || m.shown === false || r.status !== 'ok') return null;
  // An upcoming product (DECISIONS 121, 122): its official price stands for the sealed price, its return is a floor.
  const price = m.pack_price > 0 ? m.pack_price : r.up && m.official_price > 0 ? (m.official_price as number) : null;
  const ret0 = r.up ? (m.official_return ?? null) : price != null && m.return != null ? (m.return as number) : null;
  const value = t ? r.sell[k]?.[t] ?? null : (m.value as number);
  if (value == null) return null;
  const nu = price == null && m.price_not_used ? (m.price_not_used as string) : null;
  const up = nu && m.unused_price > 0 ? (m.unused_price as number) : null;
  return {
    value, value0: m.value as number, price,
    ret: ret0 == null ? null : t ? (value - price!) / price! : ret0,
    nu, up, uret: up == null || m.unused_return == null ? null : t ? (value - up) / up : (m.unused_return as number),
  };
};

// The rows of /products/ (released) or of /upcoming/ (DECISIONS 121).
export const listRows = (up: boolean) => rows().filter((r) => !!r.up === up);

export interface SetInfo { code: string; name: string; released: string; rows: Row[]; up: number } // up: upcoming products of the set
let _sets: Map<string, SetInfo> | null = null;
export function sets(): Map<string, SetInfo> {
  if (_sets) return _sets;
  _sets = new Map();
  for (const r of listRows(false)) {
    let s = _sets.get(r.set);
    if (!s) _sets.set(r.set, (s = { code: r.set, name: r.setName, released: r.released, rows: [], up: 0 }));
    s.rows.push(r);
  }
  for (const r of listRows(true)) if (_sets.has(r.set)) _sets.get(r.set)!.up++;
  for (const s of _sets.values()) {
    s.rows.sort(setOrder());
    const pre = s.rows.length > 1 ? commonPrefix(s.rows.map((r) => r.name)) : '';
    if (pre.length > s.name.length + 1 || !s.rows.every((r) => r.short !== r.name))
      if (pre) for (const r of s.rows) r.short = r.name.slice(pre.length);
  }
  return _sets;
}

// Set page order: group; then the market's sealed price (cheapest first), a price not used, no price, not shown; then name A-Z.
const noNumber = (r: Row, k: string) => { const f = fig(r, k); return !f ? 3 : f.price != null ? 0 : f.nu ? 1 : 2; };
export const setOrder = (k = 'cardmarket') => (a: Row, b: Row) => {
  if (a.group !== b.group) return a.group - b.group;
  return noNumber(a, k) - noNumber(b, k) || (fig(a, k)?.price ?? 0) - (fig(b, k)?.price ?? 0) || a.name.localeCompare(b.name);
};

// Headline booster pack of a set in one market (PM ruling 3): play > draft > set > the plain booster > any other
// booster, collector boosters excluded; the first with a shown value and a sealed price on that market; ties A-Z.
const PACK_RANK: Record<string, number> = { play: 0, draft: 1, set: 2, default: 3 };
export const headline = (s: SetInfo, k: string) =>
  s.rows
    .filter((r) => r.category === 'booster_pack' && r.subtype !== 'collector' && fig(r, k)?.ret != null)
    .sort((a, b) => (PACK_RANK[a.subtype ?? ''] ?? 4) - (PACK_RANK[b.subtype ?? ''] ?? 4) || a.name.localeCompare(b.name))[0] ?? null;

export const fmtRet = (v: number) => `${v < 0 ? '−' : '+'}${Math.abs(Math.round(v * 100))}%`;
// Bar length: value ÷ sealed price, clamped to 0..2 (the bar is 200% wide, the price tick sits at 100%).
export const ratio = (ret: number) => Math.max(0, Math.min(2, 1 + ret)).toFixed(2).replace(/^0\./, '.');

// ---- Home headline (v0.7 R2, DECISIONS 84): every priced booster pack in one market. ------------------------------
// A pack counts when it is a booster pack (any kind, collector included), passes its checks, its market is shown and
// it has a sealed price there: exactly the packs whose return the product pages show. Median of an even count = the
// mean of the two middle returns.
export const packReturns = (k: string, t = 0) => {
  const rets = listRows(false).filter((r) => r.category === 'booster_pack').map((r) => fig(r, k, t)?.ret).filter((v): v is number => v != null).sort((a, b) => a - b);
  const n = rets.length;
  const median = n ? (n % 2 ? rets[(n - 1) / 2] : (rets[n / 2 - 1] + rets[n / 2]) / 2) : null;
  return { rets, n, median, pos: rets.filter((v) => v > 0).length };
};
