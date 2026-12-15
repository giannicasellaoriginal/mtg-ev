// Number and text formatting shared by the product pages (schema 3), lists and the methodology page.

const formats: Record<string, Intl.NumberFormat> = {}; // making one is slow; a list formats hundreds of amounts
export function money(v: number, currency: string, digits = 2): string {
  return (formats[currency + digits] ??= new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency,
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })).format(v);
}

// The exchange rate in words, from a file's `fx`; '' without one.
export const fxText = (fx: any) => (fx?.usd_per_eur ? `1 EUR = ${fx.usd_per_eur.toFixed(4)} USD (European Central Bank, ${fx.date})` : '');
// A return as a whole percentage with its sign.
export const fmtRet = (v: number) => `${v < 0 ? '−' : '+'}${Math.abs(Math.round(v * 100))}%`;
// Bar length: value ÷ sealed price, clamped to 0..2 (the bar is 200% wide, the price tick sits at 100%).
export const ratio = (ret: number) => Math.max(0, Math.min(2, 1 + ret)).toFixed(2).replace(/^0\./, '.');

export function pct(v: number, digits = 1): string {
  return `${(v * 100).toFixed(digits)}%`;
}

// "1 in N packs": N as a whole number below 100, otherwise to 3 significant figures (1 in 89, 1 in 6,160).
export const oneIn = (e: number) => {
  const n = 1 / e;
  const r = n < 100 ? Math.round(n) : Number(n.toPrecision(3));
  return `1 in ${r.toLocaleString('en-US')}`;
};

// Chances as whole percentages, but never "0%" or "100%" for something that does happen or can fail.
export const chance = (p: number) => (p > 0 && p < 0.005 ? '<1%' : p < 1 && p > 0.995 ? '>99%' : pct(p, 0));

export const prettyDate = (d: string) =>
  new Date(`${d}T00:00:00Z`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });

// "16 Dec": a release date in lists.
export const shortDate = (d: string) =>
  new Date(`${d}T00:00:00Z`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });

// Customary one-letter rarity: C, U, R, M (S special, B bonus, T token); "–" when the card has none.
export const rarityLetter = (r?: string) =>
  r ? ({ common: 'C', uncommon: 'U', rare: 'R', mythic: 'M', special: 'S', bonus: 'B', token: 'T' } as Record<string, string>)[r] ?? r : '–';

// "1 product", "2 products": a count with its noun in the right number (plural defaults to noun + "s").
export const plural = (n: number, one: string, many = one + 's') => `${n.toLocaleString('en-US')} ${n === 1 ? one : many}`;

// A threshold in a sentence (values from lib/rules.ts): a share is pct(v, 0) "10%", a ratio "3×", a count "100,000".
export const times = (v: number) => `${v}×`;
export const count = (v: number) => v.toLocaleString('en-US');
