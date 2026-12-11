// Lists of products and sets (v0.7 R1, DECISIONS 83): one slim row per product (index.json figures plus the few
// fields of the product file a list needs), the five product groups, the order inside a set page, and the headline
// booster pack of each set. Built once per build and shared by set pages, /sets/, product pages and search.
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { DATA_DIR } from './datadir.js';
import { index, typeLabel } from './products';
import { safeStem } from './safename.js';

export const MARKETS = ['cardmarket', 'tcgplayer'] as const;
export const CUR: Record<string, string> = { cardmarket: 'EUR', tcgplayer: 'USD' };
// Short class names of the two markets in two-market rows (switch rules in components/Switches.astro).
export const SHORT: Record<string, string> = { cardmarket: 'e', tcgplayer: 'u' };

// The five groups of a set page, in page order (MTGJSON sealed-product categories).
export const GROUPS: { key: string; label: string; cats: string[] }[] = [
  { key: 'packs', label: 'Packs', cats: ['booster_pack'] },
  { key: 'boxes', label: 'Boxes & cases', cats: ['booster_box', 'booster_case', 'limited_aid_case'] },
  { key: 'bundles', label: 'Bundles', cats: ['bundle', 'bundle_case'] },
  { key: 'decks', label: 'Decks', cats: ['deck', 'deck_box', 'multiple_decks'] },
  { key: 'collections', label: 'Collections', cats: ['box_set', 'subset', 'limited_aid_tool', 'kit'] },
];
export const groupOf = (category: string) => {
  const i = GROUPS.findIndex((g) => g.cats.includes(category));
  return i < 0 ? GROUPS.length - 1 : i;
};

export interface Row {
  id: string; name: string; short: string; set: string; setName: string; released: string;
  category: string; subtype: string | null; type: string; group: number; status: string; reasons: string[];
  markets: Record<string, any>; // index.json figures per market: shown, value, pack_price, return, ...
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
    const p = JSON.parse(readFileSync(resolve(DATA_DIR, `products/${safeStem(r.id)}.json`), 'utf-8'));
    const setName = p.set?.name ?? r.set;
    return {
      id: r.id, name: r.name, short: shorten(r.name, setName), set: r.set, setName, released: p.set?.released ?? '',
      category: r.category, subtype: p.subtype ?? null, type: typeLabel(r.category, p.subtype), group: groupOf(r.category),
      status: r.status, reasons: (p.reasons ?? []).map((x: any) => String(x.message).replace(/^not available( yet)?:\s*/i, '')),
      markets: r.markets ?? {},
    };
  });
  return _rows!;
}

// Figures of a row in one market, or null when the market isn't shown.
export const fig = (r: Row, k: string) => {
  const m = r.markets[k];
  if (!m || m.shown === false || r.status !== 'ok') return null;
  const price = m.pack_price > 0 ? m.pack_price : null;
  return { value: m.value as number, price, ret: price != null && m.return != null ? (m.return as number) : null };
};

export interface SetInfo { code: string; name: string; released: string; rows: Row[] }
let _sets: Map<string, SetInfo> | null = null;
export function sets(): Map<string, SetInfo> {
  if (_sets) return _sets;
  _sets = new Map();
  for (const r of rows()) {
    let s = _sets.get(r.set);
    if (!s) _sets.set(r.set, (s = { code: r.set, name: r.setName, released: r.released, rows: [] }));
    s.rows.push(r);
  }
  for (const s of _sets.values()) {
    s.rows.sort(setOrder);
    const pre = s.rows.length > 1 ? commonPrefix(s.rows.map((r) => r.name)) : '';
    if (pre.length > s.name.length + 1 || !s.rows.every((r) => r.short !== r.name))
      if (pre) for (const r of s.rows) r.short = r.name.slice(pre.length);
  }
  return _sets;
}

// Set page order: group, then Cardmarket sealed price (cheapest first), unpriced last, then name A-Z.
export const setOrder = (a: Row, b: Row) => {
  if (a.group !== b.group) return a.group - b.group;
  const pa = fig(a, 'cardmarket')?.price ?? Infinity, pb = fig(b, 'cardmarket')?.price ?? Infinity;
  return pa !== pb ? pa - pb : a.name.localeCompare(b.name);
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
