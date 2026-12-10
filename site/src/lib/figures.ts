// Derived figures shared by the main page and the methodology page, so both always show the same numbers.
import { data, history, money } from './data';

// Share of the average pack value that comes from the 10 largest card contributions.
export const top10Share = (m: any): number =>
  m.top_cards.slice(0, 10).reduce((t: number, r: any) => t + r.share, 0);

// Part of the average pack value from foil cards: the three foil sheets' contributions added up.
export const foilEv = (m: any): number =>
  m.slots.filter((s: any) => s.foil).reduce((t: number, s: any) => t + s.contribution, 0);

// One entry per bulk threshold the reader can pick. Each is rendered with class "bk bk-<threshold>";
// a CSS-only switch at the top of the main page hides all but the picked one.
export const variantsOf = (m: any) =>
  (m.bulk_variants ?? []).map((v: any) => ({
    ...v,
    key: `${v.threshold}`,
    cls: `bk bk-${v.threshold}`,
    bulkTxt: money(v.threshold, m.currency),
    bulkShare: m.ev_full ? 1 - v.ev_ex_bulk / m.ev_full : 0,
    foil: m.slots.filter((s: any) => s.foil).reduce((t: number, s: any) => t + v.slots[s.sheet].contribution_ex_bulk, 0),
    nothingSellable: v.mc_ex_bulk.prob_zero,
    deal: packReturn(m, v.ev_ex_bulk, `${v.threshold}`),
  }));

// Where the value sits: commons, uncommons, rares, and all three foil sheets together, as shares of the average.
export const valueSplit = (m: any) => {
  const by = (pred: (s: any) => boolean) =>
    m.slots.filter(pred).reduce((t: number, s: any) => t + s.contribution, 0) / m.ev_full;
  return [
    { key: 'c', label: 'Commons', share: by((s) => s.sheet === 'common') },
    { key: 'u', label: 'Uncommons', share: by((s) => s.sheet === 'uncommon') },
    { key: 'r', label: 'Rares', share: by((s) => s.sheet === 'rare') },
    { key: 'f', label: 'Foils', share: by((s) => s.foil) },
  ];
};

const DAYMS = 86_400_000;
// Change over N days: latest history day vs the latest day on or before (latest − N days).
// `get` reads the figure from one day's history line for this market. null if the history is too short.
export const changeOf = (k: string, get: (hm: any) => number | undefined, days: number) => {
  const hist = history.filter((h) => h.markets?.[k]);
  const latest = hist[hist.length - 1];
  if (!latest) return null;
  const cutoff = new Date(Date.parse(`${latest.date}T00:00:00Z`) - days * DAYMS).toISOString().slice(0, 10);
  const ref = [...hist].reverse().find((h) => h.date <= cutoff);
  const a = ref ? get(ref.markets[k]) : undefined;
  const b = get(latest.markets[k]);
  if (a == null || b == null || a === 0) return null;
  return { pct: b / a - 1, from: a, fromDate: ref.date, to: b, toDate: latest.date };
};

export { signedPct, oneIn } from './format';

// How far apart the two markets are, after converting Cardmarket's euros at the day's ECB rate (comparison only;
// no figure on the site uses this conversion). Cards with a converted price are left out of the per-card ratios.
export const crossMarket = () => {
  const fx = data.sources.fx?.usd_per_eur;
  const cm = data.markets.cardmarket, tc = data.markets.tcgplayer;
  if (!fx || !cm || !tc) return null;
  const rows = data.cards.filter((r: any) => r.prices.cardmarket && r.prices.tcgplayer && !r.converted);
  const ratios = rows.map((r: any) => r.prices.tcgplayer / (r.prices.cardmarket * fx)).sort((a: number, b: number) => a - b);
  const q = (p: number) => ratios[Math.min(ratios.length - 1, Math.floor(p * ratios.length))];
  const gap = tc.ev_full - cm.ev_full * fx;
  const sheetShare = (pred: (s: string) => boolean) =>
    tc.slots.filter((t: any) => pred(t.sheet)).reduce((sum: number, t: any) => {
      const s = cm.slots.find((x: any) => x.sheet === t.sheet);
      return sum + t.contribution - s.contribution * fx;
    }, 0) / gap;
  return {
    fx, fxDate: data.sources.fx.date, n: ratios.length,
    cmInUsd: cm.ev_full * fx, tcg: tc.ev_full, evRatio: tc.ev_full / (cm.ev_full * fx),
    median: q(0.5), q1: q(0.25), q3: q(0.75),
    rareShare: sheetShare((s) => s === 'rare'),
  };
};

// Sealed booster price vs the pack value: what opening one returns. null when the market has no price.
// `value` is the average pack value by default, or the sellable value at a bulk threshold (`key`, e.g. "2").
// diff = value − price; ret = diff ÷ price (−0.77 = you get back 23% of what you paid, on average).
// share = fraction of the simulated packs worth at least the price at that threshold (null when not simulated).
export const packReturn = (m: any, value: number = m.ev_full, key: string = '0') => {
  const p = m.pack_price;
  if (!p || !(p.value > 0)) return null;
  const diff = value - p.value;
  const share = p.share_packs_worth_more_by?.[key] ?? (key === '0' ? p.share_packs_worth_more : null);
  return { ...p, price: p.value, value, diff, ret: diff / p.value, back: value / p.value, share };
};
