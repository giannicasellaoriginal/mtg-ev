// Figures a product-page market panel derives from one market's data (schema 3, docs/product-schema.md).
import { money, oneIn } from './format';
import { BULK_CHOICES, MARKET_LABEL, fixText } from './products';

// One threshold's simulated distribution (DECISIONS 119): 0 is the full value's (mc itself), others mc.sellable_by.<t>.
const distOf = (mc: any, t: number) => (mc?.n ? (t === 0 ? mc : mc.sellable_by?.[t]) : null);

// Bulk variants: one per threshold, shown by the bulk switch.
export const bulkVariants = (m: any, c: string) => BULK_CHOICES.filter((t) => m.sellable_by?.[t] != null).map((t) => ({
  key: `${t}`,
  cls: `bk bk-${t}`,
  bulkTxt: money(t, c, 0),
  name: `${m.mc ? 'Average value' : 'Value'}${t ? `, cards ≥ ${money(t, c, 0)}` : ''}`, // what `sellable` is called all over the page
  sellable: m.sellable_by[t],
  bulkShare: m.value ? 1 - m.sellable_by[t] / m.value : 0,
  foil: m.foil_by?.[t] ?? (t === 0 ? m.foil_value : null), // null: data without the threshold's figure (DECISIONS 128)
  none: m.mc?.zero_share_by?.[t],
  dist: distOf(m.mc, t),
}));
type Variant = ReturnType<typeof bulkVariants>[number];

// Histogram input at a threshold (same shape as mc): shared log range for 1/2/5; null if the data lacks it.
export const chartOf = (mc: any, v: Variant, value: number) => {
  if (v.key === '0') return { ...mc, mean: value };
  const d = v.dist, r = mc.sellable_hist_range;
  if (!d?.hist_shares || !r) return null;
  const n = d.hist_shares.length;
  const edges = Array.from({ length: n + 1 }, (_, i) => r[0] * (r[1] / r[0]) ** (i / n));
  return { n: mc.n, mean: v.sellable, median: d.median, p10: d.p10, p90: d.p90, hist: { edges, shares: d.hist_shares } };
};

// What both halves of a market panel (PanelVerdict, ProductPanel) start from.
export const panelBase = (p: any, k: string) => {
  const m = p.markets[k];
  const c = m.currency;
  const otherK = Object.keys(p.markets).find((x) => x !== k);
  const fx = p.sources?.fx;
  const variants = bulkVariants(m, c);
  const pp = m.pack_price && m.pack_price.value > 0 ? m.pack_price : null;
  return {
    m, c, variants, pp,
    label: MARKET_LABEL[k] ?? k,
    id: (s: string) => `${k}-${s}`,
    other: otherK ? MARKET_LABEL[otherK] : 'the other market',
    fxText: fx ? `1 EUR = ${fx.usd_per_eur.toFixed(4)} USD (European Central Bank, ${fx.date})` : '',
    cov: m.coverage ?? {},
    mc: m.mc && m.mc.n ? m.mc : null,
  };
};

// Headline: sealed price vs the value at each bulk threshold (0 = the full value). One figure set per threshold.
export const dealsOf = (variants: Variant[], pp: any) => pp ? variants.map((v) => {
  const diff = v.sellable - pp.value;
  const barMax = Math.max(pp.value, v.sellable);
  return {
    ...v, diff, ret: diff / pp.value,
    share: pp.share_worth_more_by?.[v.key] ?? (v.key === '0' ? pp.share_worth_more : null),
    barW: (x: number) => `width:${((x / barMax) * 100).toFixed(1)}%`,
  };
}) : [];

// DECISIONS 111: a card links to its market (its product page by id, else a search for the name)
export const cardUrl = (r: any, k: string) => {
  if (!r) return null;
  const q = encodeURIComponent(fixText(String(r.name)));
  return k === 'tcgplayer'
    ? (r.tcg ? `https://www.tcgplayer.com/product/${r.tcg}` : `https://www.tcgplayer.com/search/magic/product?q=${q}`)
    : (r.mcm ? `https://www.cardmarket.com/en/Magic/Products?idProduct=${r.mcm}`
      : `https://www.cardmarket.com/en/Magic/Products/Search?searchString=${q}`);
};
// The exact printing on Scryfall (DECISIONS 111): set code and collector number of the card row.
export const scryfallUrl = (r: any) =>
  r?.set && r.number ? `https://scryfall.com/card/${String(r.set).toLowerCase()}/${encodeURIComponent(fixText(String(r.number)))}` : null;
// Names that appear more than once in a table: their rows show the collector number too.
export const dupNames = (names: string[]) => new Set(names.filter((n, i) => names.indexOf(n) !== i));
export const finishOf = (key: string) => key.split(':').pop();
export const perOf = (noun: { one: string; many: string }) => (e: number) =>
  e < 0.9995 ? `${oneIn(e)} ${noun.many}`
  : Math.abs(e - Math.round(e)) < 0.0005 ? `${Math.round(e)} per ${noun.one}`
  : `${e.toFixed(e < 10 ? 2 : 1)} per ${noun.one}`;

// Chances table: the thresholds where something happens (not all 0% or all 100%), plus one on each side.
export const chanceThresholds = (mc: any) => {
  const tailKeys = mc ? Object.keys(mc.tails).sort((a, b) => Number(a) - Number(b)) : [];
  const live = tailKeys.map((t) => mc.tails[t] > 0.0005 && mc.tails[t] < 0.9995);
  return tailKeys.filter((_, i) => live[i] || live[i - 1] || live[i + 1]);
};

// Where the value is: the slots, largest first within each part; the long tail merged into one row. What a slot adds,
// its cards and their average at each threshold (DECISIONS 82, 128); null where the data lacks it or no card reaches it.
const MAXROWS = 12;
const restN = (rs: any[]) => rs.reduce((t, s) => t + (Number((s.slot.match(/^(\d+) other slots$/) || [])[1]) || 1), 0);
const sumBy = (xs: any[], f: (s: any) => number) => xs.reduce((t: number, s: any) => t + f(s), 0);
export const slotGroups = (m: any, variants: Variant[]) => {
  const parts = [...new Set(m.slots.map((s: any) => s.part).filter(Boolean))] as string[];
  const multiPart = parts.length > 1;
  const groups = (multiPart ? parts : [null]).map((part) => {
    const rows = m.slots.filter((s: any) => !multiPart || s.part === part).slice()
      .sort((a: any, b: any) => b.contribution - a.contribution);
    const byT = (xs: any[], at0: string, at: string) => Object.fromEntries(variants.map((v) => [v.key,
      v.key === '0' ? sumBy(xs, (s) => s[at0]) : xs.every((s) => s[at]?.[v.key] != null) ? sumBy(xs, (s) => s[at][v.key]) : null]));
    const rowOf = (slot: string, xs: any[]) => {
      const adds = byT(xs, 'contribution', 'sellable_by'), cards = byT(xs, 'expected_cards', 'cards_by');
      const avg = Object.fromEntries(variants.map(({ key }) => [key, key === '0' && xs.length === 1 ? xs[0].avg_value : adds[key] != null && cards[key]! > 0 ? adds[key]! / cards[key]! : null]));
      return { slot, adds, cards, avg };
    };
    const own = rows.length > MAXROWS ? rows.slice(0, MAXROWS - 1) : rows, rest = rows.slice(own.length);
    return { part, by: byT(rows, 'contribution', 'sellable_by'),
      rows: [...own.map((s: any) => rowOf(s.slot, [s])), ...(rest.length ? [rowOf(`${restN(rest)} other slots`, rest)] : [])] };
  });
  return { multiPart, groups };
};

// Top-10 table totals per bulk threshold, so the table adds up to the headline (sellable) value:
// top-10 cards worth at least t + every other card worth at least t = sellable value at t (DECISIONS 83). `share`: the
// top-10 chase weight at t (null when nothing reaches it).
export const topRecon = (m: any, variants: Variant[]) => {
  const top = m.top ?? [];
  const recon = variants.map((v) => {
    const inTop = sumBy(top.filter((x: any) => x.price >= Number(v.key) - 1e-9), (x) => x.contribution);
    return { ...v, inTop, other: v.sellable - inTop, share: v.sellable > 0 ? inTop / v.sellable : null };
  });
  return {
    recon,
    otherKeys: recon.filter((r) => Math.abs(r.other) >= 0.005).map((r) => r.key),
  };
};
export const bkCls = (keys: string[]) => `bk ${keys.map((x) => `bk-${x}`).join(' ')}`;
// One cell's HTML per bulk variant, variants that read the same sharing one class list (smaller pages).
export const perBulk = <V extends { key: string }>(variants: V[], f: (v: V) => string) => {
  const by = new Map<string, string[]>();
  for (const v of variants) { const h = f(v); by.set(h, [...(by.get(h) ?? []), v.key]); }
  return [...by].map(([html, keys]) => ({ html, cls: bkCls(keys) }));
};
