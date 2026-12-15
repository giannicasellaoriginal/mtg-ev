// Figures a product-page market panel derives from one market's data (schema 3, docs/product-schema.md).
import { money, oneIn } from './format';
import { BULK_CHOICES, MARKET_LABEL, fixText } from './products';

// One threshold's simulated distribution (DECISIONS 119): 0 is the full value's (mc itself), others mc.sellable_by.<t>.
const distOf = (mc: any, t: number) => (mc?.n ? (t === 0 ? mc : mc.sellable_by?.[t]) : null);

// Bulk variants: one per threshold, shown by the bulk switch.
export const bulkVariants = (m: any, c: string) => BULK_CHOICES.filter((t) => m.sellable_by?.[t] != null).map((t) => ({
  key: `${t}`,
  cls: `bk bk-${t}`,
  bulkTxt: money(t, c),
  sellable: m.sellable_by[t],
  bulkShare: m.value ? 1 - m.sellable_by[t] / m.value : 0,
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

// The variants a block can show, each with its own `.bk-<t>` class; a threshold the data lacks falls back to the 0
// block (older data, never an estimate).
export const covering = <T extends Variant>(variants: T[], ok: (v: T) => boolean) => {
  const miss = variants.filter((v) => !ok(v)).map((v) => v.key);
  return variants.filter(ok).map((v) => (v.key === '0' ? { ...v, cls: bkCls(['0', ...miss]) } : v));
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

// Where the value is: the slots, largest first within each part; the long tail merged into one row.
const MAXROWS = 12;
const restN = (rs: any[]) => rs.reduce((t, s) => t + (Number((s.slot.match(/^(\d+) other slots$/) || [])[1]) || 1), 0);
const sumBy = (xs: any[], f: (s: any) => number) => xs.reduce((t: number, s: any) => t + f(s), 0);
export const slotGroups = (m: any, variants: Variant[]) => {
  const parts = [...new Set(m.slots.map((s: any) => s.part).filter(Boolean))] as string[];
  const multiPart = parts.length > 1;
  const groups = (multiPart ? parts : [null]).map((part) => {
    let rows = m.slots.filter((s: any) => !multiPart || s.part === part).slice()
      .sort((a: any, b: any) => b.contribution - a.contribution);
    // What a slot adds at each threshold (`slots[].sellable_by`, DECISIONS 82); null where the data lacks it.
    const addsOf = (xs: any[]) => Object.fromEntries(variants.map((v) => [v.key,
      v.key === '0' ? sumBy(xs, (s) => s.contribution) : xs.every((s) => s.sellable_by?.[v.key] != null) ? sumBy(xs, (s) => s.sellable_by[v.key]) : null]));
    if (rows.length > MAXROWS) {
      const rest = rows.slice(MAXROWS - 1);
      const ec = sumBy(rest, (s) => s.expected_cards);
      const con = sumBy(rest, (s) => s.contribution);
      rows = [...rows.slice(0, MAXROWS - 1), { slot: `${restN(rest)} other slots`, expected_cards: ec, avg_value: ec ? con / ec : 0, contribution: con, adds: addsOf(rest) }];
    }
    rows = rows.map((s: any) => (s.adds ? s : { ...s, adds: addsOf([s]) }));
    // Per-part total at each bulk threshold: the sum of the part's slots' sellable values (slots[].sellable_by,
    // DECISIONS 82). Data without it (older data branch) gives the total at threshold 0 only, never an estimate.
    const all = m.slots.filter((s: any) => !multiPart || s.part === part);
    const by = Object.fromEntries(variants.map((v) => [v.key,
      v.key === '0' ? sumBy(all, (s) => s.contribution)
      : all.every((s: any) => s.sellable_by?.[v.key] != null) ? sumBy(all, (s) => s.sellable_by[v.key]) : null]));
    return { part, rows, by };
  });
  const partGap = multiPart && groups.some((g) => Object.values(g.by).some((x) => x == null));
  return { multiPart, groups, partGap };
};

// Top-10 table totals per bulk threshold, so the table adds up to the headline (sellable) value:
// top-10 cards worth at least t + every other card worth at least t = sellable value at t (DECISIONS 83).
export const topRecon = (m: any, variants: Variant[]) => {
  const top = m.top ?? [];
  const recon = variants.map((v) => {
    const inTop = sumBy(top.filter((x: any) => x.price >= Number(v.key) - 1e-9), (x) => x.contribution);
    return { ...v, inTop, other: v.sellable - inTop };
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
