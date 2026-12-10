// Derived figures shared by the main page and the methodology page, so both always show the same numbers.
import { history, money } from './data';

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

export const signedPct = (v: number) => `${v > 0 ? '+' : v < 0 ? '−' : '±'}${Math.abs(v * 100).toFixed(1)}%`;

// "1 in N packs": N as a whole number below 100, otherwise to 3 significant figures (1 in 89, 1 in 6,160).
export const oneIn = (e: number) => {
  const n = 1 / e;
  const r = n < 100 ? Math.round(n) : Number(n.toPrecision(3));
  return `1 in ${r.toLocaleString('en-US')}`;
};
