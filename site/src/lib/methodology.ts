// Worked example for /methodology/: the CHK booster pack read from the engine's own files (DECISIONS 110), plus the
// figures derived from it. Computed once at build time; the methodology components import what they need.
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { DATA_DIR } from './datadir.js';
import { BULK_CHOICES, MARKET_LABEL, cardRow, historyOf, product } from './products';
import { money, pct } from './format';
import { markets as marketInfo } from './rules';
export const REPO = 'https://github.com/giannicasellaoriginal/mtg-ev';
export const CHK_ID = 'chk-booster-pack';
export const P = product(CHK_ID);
export const history = historyOf(CHK_ID);
export const item = P.contents[0].item; // the one pack
export const sheets: any[] = item.sheets.map((r: any[]) => Object.fromEntries(item.sheet_columns.map((c: string, i: number) => [c, r[i]])));
const sheetOf: Record<string, any> = Object.fromEntries(sheets.map((s) => [s.sheet, s]));
const setFile = resolve(DATA_DIR, 'sets/chk.json');
const setSheets: Record<string, [string, number][]> = existsSync(setFile) ? JSON.parse(readFileSync(setFile, 'utf-8')).sheets : {};
export const keysOf = (sheet: string): string[] => (setSheets[`${item.pack}:${sheet}`] ?? []).map(([key]) => key);

export const sheetLabel: Record<string, string> = {
  common: 'Common', uncommon: 'Uncommon', rare: 'Rare',
  foilCommonOrBasic: 'Foil common or basic land', foilUncommon: 'Foil uncommon', foilRare: 'Foil rare',
};
export const order = Object.keys(sheetLabel);
export const byOrder = (x: string, y: string) => order.indexOf(x) - order.indexOf(y);
// A market's slots with their sheet's name, size and finish, in the usual order.
const slotsOf = (m: any) => m.slots
  .map((sl: any) => { const sheet = sl.slot.split(':').pop(); return { ...sl, sheet, cards: sheetOf[sheet]?.cards, foil: sheetOf[sheet]?.foil }; })
  .sort((x: any, y: any) => byOrder(x.sheet, y.sheet));
export const markets = (Object.entries(P.markets) as [string, any][])
  .filter(([, m]) => m.shown)
  .map(([k, m]) => [k, { ...m, label: MARKET_LABEL[k] ?? k, slotList: slotsOf(m) }]) as [string, any][];
export const f4 = (v: number) => v.toFixed(4);
export const both = (fn: (k: string, m: any) => string) => markets.map(([k, m]) => fn(k, m)).join('; ');
export const choices = BULK_CHOICES;
// A bulk threshold as an amount in each market's currency: "€2 / $2".
export const amt = (t: number) => Object.values(marketInfo).map((m) => money(t, m.currency, 0)).join(' / ');
export const n = P.markets.cardmarket?.mc?.n ?? markets[0][1].mc.n;
export const seed = markets[0][1].mc.seed;
export const refValues = [...new Set(markets.flatMap(([, m]) => Object.keys(m.mc.tails ?? {}).map(Number)))].sort((x, y) => x - y);

// Worked example: expected number of commons per pack, from the slot's mixes (composition) and their chances.
// Shown only when the mixes give back exactly the sheet's expected draws.
export const commonItem = P.composition.items.find((it: any) => (it.sheets ?? []).includes('common'));
const commonMix = (commonItem?.odds ?? []).map((o: any) => ({ n: Number(/^(\d+) common card/.exec(o.text)?.[1]), p: o.p }));
export const commonExact = sheetOf.common?.expected_draws;
export const commonExpr = commonMix.length && commonMix.every((x: any) => x.n >= 0) &&
  Math.abs(commonMix.reduce((t: number, x: any) => t + x.n * x.p, 0) - commonExact) < 1e-4
  ? commonMix.map((x: any) => `${x.n} × ${x.p.toFixed(6)}`).join(' + ') : null;

export const [k0, m0] = markets[0];
export const top0 = m0.top[0];
const top0Row = cardRow(top0.key);
export const top0Sheet = m0.slotList.find((s: any) => keysOf(s.sheet).includes(top0.key));
export const fx = P.sources.fx;
export const sellable = (m: any, t: number) => m.sellable_by?.[`${t}`];
const foilSheets = (m: any) => m.slotList.filter((s: any) => s.foil);
// Cards of a sheet whose price on market k is at least t (the price the engine used: missing = 0).
export const atOrAbove = (sheet: string, k: string, t: number) =>
  keysOf(sheet).filter((key) => (cardRow(key)?.price?.[k] ?? 0) >= t).length;
// Where the value is: commons, uncommons, rares, and the foil sheets together, as shares of the average.
export const valueSplit = (m: any) => {
  const by = (pred: (s: any) => boolean) => m.slotList.filter(pred).reduce((t: number, s: any) => t + s.contribution, 0) / m.value;
  return [
    { label: 'Commons', share: by((s) => s.sheet === 'common') },
    { label: 'Uncommons', share: by((s) => s.sheet === 'uncommon') },
    { label: 'Rares', share: by((s) => s.sheet === 'rare') },
    { label: 'Foils', share: by((s) => s.foil) },
  ];
};

const DAYMS = 86_400_000;
// Change over N days: latest history day vs the latest day on or before (latest − N days). null if too short.
export const changeOf = (k: string, days: number) => {
  const hist = history.filter((h) => h.markets?.[k]?.value != null);
  const latest = hist[hist.length - 1];
  if (!latest) return null;
  const cutoff = new Date(Date.parse(`${latest.date}T00:00:00Z`) - days * DAYMS).toISOString().slice(0, 10);
  const ref = [...hist].reverse().find((h) => h.date <= cutoff);
  const a = ref?.markets[k].value, b = latest.markets[k].value;
  if (a == null || b == null || a === 0) return null;
  return { pct: b / a - 1, from: a, fromDate: ref.date, to: b, toDate: latest.date };
};
export const nBackfill = history.filter((h) => h.source === 'backfill').length;

// The pack's card entries (every sheet), each once, with its row in the card table.
const packKeys = [...new Set(sheets.flatMap((s) => keysOf(s.sheet)))];
export const packRows = packKeys.map((key) => cardRow(key)).filter(Boolean);
export const spikes = packRows.filter((r: any) => r.spike).length;

// How far apart the two markets are, after converting Cardmarket's euros at the day's ECB rate (comparison only;
// no figure on the site uses this conversion). Cards with a converted price are left out of the per-card ratios.
const crossMarket = () => {
  const cm = P.markets.cardmarket, tc = P.markets.tcgplayer;
  if (!fx?.usd_per_eur || !cm?.shown || !tc?.shown || !packRows.length) return null;
  const rate = fx.usd_per_eur;
  const ratios = packRows
    .filter((r: any) => r.price?.cardmarket > 0 && r.price?.tcgplayer > 0 && !r.converted && !r.spike)
    .map((r: any) => r.price.tcgplayer / (r.price.cardmarket * rate)).sort((a: number, b: number) => a - b);
  if (!ratios.length) return null;
  const q = (p: number) => ratios[Math.min(ratios.length - 1, Math.floor(p * ratios.length))];
  const gap = tc.value - cm.value * rate;
  const contrib = (m: any, sheet: string) => m.slots.find((s: any) => s.slot.endsWith(`:${sheet}`))?.contribution ?? 0;
  return {
    fx: rate, fxDate: fx.date, n: ratios.length,
    cmInUsd: cm.value * rate, tcg: tc.value, evRatio: tc.value / (cm.value * rate),
    median: q(0.5), q1: q(0.25), q3: q(0.75),
    rareShare: (contrib(tc, 'rare') - contrib(cm, 'rare') * rate) / gap,
  };
};
export const xm = crossMarket();
// Sealed booster price vs the average pack value (threshold 0), as on the product page. null when not used.
export const packReturn = (m: any) => {
  const pp = m.pack_price && m.pack_price.value > 0 ? m.pack_price : null;
  return pp ? { ...pp, price: pp.value, ret: (m.value - pp.value) / pp.value } : null;
};
