// Schema 3 product data (docs/product-schema.md), read at build time from data/full/ or data/out/ (lib/datadir.js).
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { DATA_DIR, OUT_DIR } from './datadir.js';
import { prettyDate } from './format';
import { safeStem } from './safename.js';
import { BULK_CHOICES, codeOf, markets } from './rules';

const OUT = DATA_DIR;
const readJson = (p: string) => JSON.parse(readFileSync(resolve(OUT, p), 'utf-8'));

export const index = readJson('index.json');
export const status = existsSync(resolve(OUT, 'status.json')) ? readJson('status.json') : null;
// The last `build_products.py --all` run (every sealed product), slimmed for /status/ (DECISIONS 78). The data folder's own (a branch preview), else main's in data/out/.
export const statusAll = [DATA_DIR, OUT_DIR].map((d) => resolve(d, 'status_all.json')).filter(existsSync).map((f) => JSON.parse(readFileSync(f, 'utf-8')))[0] ?? null;

// Not cached: 4,112 product files are ~42 MB of JSON; each page reads its own once. Lists use lib/sets.ts rows.
export const product = (id: string) => readJson(`products/${safeStem(id)}.json`);

// One card table for every product (data/out/cards/<xx>.json, xx = first two characters of the card key; DECISIONS 79).
// Row: name, number, set, rarity, mcm (Cardmarket id), price per market, `converted`. A shard loads on first use.
const shards = new Map<string, any>();
export const cardRow = (key: string) => {
  const sh = key.slice(0, 2);
  if (!shards.has(sh)) shards.set(sh, existsSync(resolve(OUT, `cards/${sh}.json`)) ? readJson(`cards/${sh}.json`).cards : {});
  return shards.get(sh)[key] ?? null;
};

export const historyOf = (id: string): any[] => {
  const p = resolve(OUT, `history/${safeStem(id)}.jsonl`);
  return existsSync(p) ? readFileSync(p, 'utf-8').split('\n').filter((l) => l.trim()).map((l) => JSON.parse(l)) : [];
};

// The official price's source, named on the link to its store page (DECISIONS 122).
export const STORE_LABEL = 'Secret Lair store';
export const MARKET_LABEL: Record<string, string> = Object.fromEntries(Object.entries(markets).map(([k, m]) => [k, m.name]));
export { BULK_CHOICES };

// The price date of each market (DECISIONS 120): `prices_dates` of a product's `sources`, index.json or status. null: the
// market's file stated no date, so its prices are not used; never replaced by another date.
type Dates = Record<string, string | null>;
export const priceDates = (src: any): Dates => Object.fromEntries(Object.keys(markets).map((k) => [k, src?.prices_dates?.[k] ?? null]));
export const UNDATED = 'price_date_unknown'; // the reason code of a market hidden for it
export const undatedLabel = codeOf(UNDATED, 'hidden_market').label;
// "Cardmarket 12 Dec 2026 · TCGplayer 13 Dec 2026"; an undated market says why instead.
export const datesText = (d: Dates) => Object.entries(d).map(([k, v]) => `${MARKET_LABEL[k]} ${v ? prettyDate(v) : `(${undatedLabel})`}`).join(' · ');
export const BULK_DEFAULT = 0;

// What one unit of the product is called in sentences ("a sealed box costs…", "1 in 12 boxes").
export const nounOf = (p: any): { one: string; many: string } => {
  const c = p.category;
  if (c === 'booster_pack') return { one: 'pack', many: 'packs' };
  if (c === 'booster_box') return { one: 'box', many: 'boxes' };
  if (c === 'bundle') return { one: 'bundle', many: 'bundles' };
  if (c === 'deck') return { one: 'deck', many: 'decks' };
  return { one: 'copy', many: 'copies' };
};

const TYPE_LABEL: Record<string, string> = {
  booster_pack: 'Booster pack', booster_box: 'Booster box', bundle: 'Bundle', deck: 'Deck', box_set: 'Box set',
};
const SUBTYPE_LABEL: Record<string, string> = {
  draft: 'Draft', play: 'Play', collector: 'Collector', jumpstart: 'Jumpstart', set: 'Set', commander: 'Commander',
  secret_lair: 'Secret Lair',
};
export const typeLabel = (category: string, subtype?: string) => {
  const t = TYPE_LABEL[category] ?? category.replace(/_/g, ' ');
  const s = subtype && SUBTYPE_LABEL[subtype];
  return s ? `${s} ${t.toLowerCase()}` : t;
};

// Some MTGJSON collector numbers arrive double-encoded (UTF-8 read as Windows-1252, e.g. "310â€ " for "310†").
const CP1252: Record<string, number> = { '€': 0x80, '‚': 0x82, 'ƒ': 0x83, '„': 0x84, '…': 0x85, '†': 0x86, '‡': 0x87,
  'ˆ': 0x88, '‰': 0x89, 'Š': 0x8a, '‹': 0x8b, 'Œ': 0x8c, 'Ž': 0x8e, '‘': 0x91, '’': 0x92, '“': 0x93, '”': 0x94,
  '•': 0x95, '–': 0x96, '—': 0x97, '˜': 0x98, '™': 0x99, 'š': 0x9a, '›': 0x9b, 'œ': 0x9c, 'ž': 0x9e, 'Ÿ': 0x9f };
export const fixText = (s: string) => {
  if (!s || !/[Â-ô][\u0080-¿Œ-™]/.test(s)) return s;
  const bytes: number[] = [];
  for (const ch of s) {
    const c = ch.codePointAt(0)!;
    if (c < 256) bytes.push(c);
    else if (CP1252[ch] != null) bytes.push(CP1252[ch]);
    else return s;
  }
  const out = Buffer.from(bytes).toString('utf8');
  return out.includes('�') ? s : out;
};

// "MKM/play:rareMythicWithShowcase" → "Rare mythic with showcase"; "mainBoard" → "Main board".
export const slotLabel = (slot: string) => {
  const name = slot.includes(':') ? slot.split(':').pop()! : slot;
  if (/^\d+ other slots$/.test(name)) return name;
  const words = name.replace(/([a-z])([A-Z0-9])/g, '$1 $2').replace(/([0-9])([A-Za-z])/g, '$1 $2').toLowerCase();
  return words.charAt(0).toUpperCase() + words.slice(1);
};

// A tidy label for a part of a composite product ("36 x Murders at Karlov Manor Play Booster Pack" → "36 × …").
export const partLabel = (part: string | null, setName: string) => {
  if (!part) return 'Other';
  return part
    .replace(/^(\d+) x /, '$1 × ')
    .replace(/^pack [A-Z0-9]+\//, 'Pack: ')
    .replace(/^deck /, 'Deck: ')
    .replace(/^card /, 'Card: ');
};

// The "What's inside" list: one line per top-level entry of `contents`.
export const insideList = (p: any): string[] => {
  const line = (n: any): string => {
    const it = n.item;
    const cnt = n.count > 1 ? `${n.count} × ` : '';
    if (it && !Array.isArray(it)) {
      if (it.deck) return `${cnt}Deck: ${it.deck} (${it.cards} cards)`;
      if (it.card) return `${cnt}${n.label.replace(/^card /, '')}${it.card.endsWith(':foil') ? ' (foil)' : it.card.endsWith(':etched') ? ' (etched)' : ''}`;
      if (it.pack) return `${cnt}${it.name}`;
      if (it.other || it.name) return `${cnt}${it.name ?? n.label} (not a card, valued at 0)`;
    }
    return `${cnt}${n.label.replace(/^(pack|deck|card|sealed) /, '')}`;
  };
  return (p.contents ?? []).map(line);
};
