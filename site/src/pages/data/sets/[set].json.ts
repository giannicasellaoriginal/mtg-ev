// Publishes each set's card table unchanged at /data/sets/<set>.json (prices per card, shared by its products).
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { DATA_DIR } from '../../../lib/datadir.js';
import { index } from '../../../lib/products';
import { safeStem } from '../../../lib/safename.js';

export function getStaticPaths() {
  const sets = [...new Set(index.products.map((p: any) => String(p.set).toLowerCase()))];
  return sets
    .filter((s) => existsSync(resolve(DATA_DIR, `sets/${safeStem(s)}.json`)))
    .map((set) => ({ params: { set: safeStem(set) } }));
}

export function GET({ params }: { params: { set: string } }) {
  return new Response(readFileSync(resolve(DATA_DIR, `sets/${safeStem(params.set)}.json`), 'utf-8'), {
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
  });
}
