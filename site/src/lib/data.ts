// Reads the pipeline output at build time. Cloudflare Pages builds with cwd = site/.
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const path = resolve(process.cwd(), '../data/out/chk.json');
export const data = JSON.parse(readFileSync(path, 'utf-8'));

export type Market = (typeof data.markets)[string];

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
