// Which pipeline output the site is built from (v0.7 R1, DECISIONS 83):
//   ../data/full/  every sealed product, fetched from the `data` branch by scripts/fetch-data.mjs (npm prebuild),
//                  used only when it is in the v0.7 layout (index.json + cards/, DECISIONS 79);
//   ../data/out/   the pilot products committed on main, otherwise (or when MTGEV_DATA=out).
// CHK's own files (chk.json, its histories) always come from ../data/out/ (the methodology's worked example).
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';

const FULL = resolve(process.cwd(), '../data/full');
export const OUT_DIR = process.env.MTGEV_OUT ? resolve(process.env.MTGEV_OUT) : resolve(process.cwd(), '../data/out'); // MTGEV_OUT: test fixtures (scripts/test-price-not-used.mjs)
const fullOk = process.env.MTGEV_DATA !== 'out' && existsSync(resolve(FULL, 'index.json')) && existsSync(resolve(FULL, 'cards'));
export const DATA_DIR = fullOk ? FULL : OUT_DIR;
export const DATA_KIND = fullOk ? 'full' : 'pilot';
