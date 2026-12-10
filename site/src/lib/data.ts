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

export { money, pct, rarityLetter } from './format';

// Card page on Scryfall (CHK collector number; Scryfall redirects to the full URL).
export const scryfallUrl = (number: string) => `https://scryfall.com/card/${data.product.set_code.toLowerCase()}/${encodeURIComponent(number)}`;
