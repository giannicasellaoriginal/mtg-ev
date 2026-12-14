// rules.json (docs/product-schema.md): the pipeline's thresholds, market names and code labels. The one place the site
// reads them from; nothing else restates a number or a label (DECISIONS 116). Read next to the other data, else data/out/.
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { DATA_DIR, OUT_DIR } from './datadir.js';

const file = [DATA_DIR, OUT_DIR].map((d) => resolve(d, 'rules.json')).find(existsSync);
if (!file) throw new Error(`rules.json not found in ${DATA_DIR} or ${OUT_DIR}: the pipeline writes it next to index.json`);
const rules = JSON.parse(readFileSync(file, 'utf-8'));

// A threshold by its name in rules.json ("price_sanity.MIN_PRICE", or "MIN_PRICE" when unambiguous).
export const th = (name: string): any => {
  const key = name in rules.thresholds ? name : Object.keys(rules.thresholds).find((k) => k.endsWith('.' + name));
  if (key == null) throw new Error(`rules.json has no threshold ${name}`);
  return rules.thresholds[key];
};
export const markets: Record<string, { name: string; currency: string; symbol: string }> = rules.markets;
export const BULK_CHOICES: number[] = th('THRESHOLDS');

// Label and why of a published code in any group ("not_used", "warning", "to_check"…); an unknown code reads as its name.
export const codeOf = (code: string, ...groups: string[]): { label: string; why: string } => {
  for (const g of groups) { const c = rules.codes[g]?.[code]; if (c) return { label: c.label, why: c.why ?? '' }; }
  return { label: code.replace(/_/g, ' '), why: '' };
};
// Every code of a group as a plain object (label, why).
export const groupCodes = (...groups: string[]) =>
  Object.fromEntries(groups.flatMap((g) => Object.keys(rules.codes[g] ?? {}).map((c) => [c, codeOf(c, g)])));
// Quick-filter groups of /products/ ("main", "secret_lair") and their labels; none in older data.
export const groupLabels: Record<string, string> = Object.fromEntries(Object.entries(rules.groups ?? {}).map(([k, g]: [string, any]) => [k, g.label]));
