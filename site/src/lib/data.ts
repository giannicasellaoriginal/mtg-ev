// Reads the pipeline output at build time. Cloudflare Pages builds with cwd = site/.
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const path = resolve(process.cwd(), '../data/out/chk.json');
export const data = JSON.parse(readFileSync(path, 'utf-8'));

// Daily snapshots written by the pipeline, oldest first (one JSON object per line).
const histPath = resolve(process.cwd(), '../data/out/history/chk.jsonl');
export const history: any[] = existsSync(histPath)
  ? readFileSync(histPath, 'utf-8').split('\n').filter((l) => l.trim()).map((l) => JSON.parse(l))
  : [];

export type Market = (typeof data.markets)[string];

export const sheetLabel: Record<string, string> = {
  common: 'Common',
  uncommon: 'Uncommon',
  rare: 'Rare',
  foilCommonOrBasic: 'Foil common or basic land',
  foilUncommon: 'Foil uncommon',
  foilRare: 'Foil rare',
};

export function money(v: number, currency: string, digits = 2): string {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency,
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(v);
}

export function pct(v: number, digits = 1): string {
  return `${(v * 100).toFixed(digits)}%`;
}
