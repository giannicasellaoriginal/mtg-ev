// Publishes each product file unchanged at /data/products/<id>.json (schema 3, docs/product-schema.md).
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { DATA_DIR } from '../../../lib/datadir.js';
import { index } from '../../../lib/products';
import { safeStem } from '../../../lib/safename.js';

export function getStaticPaths() {
  return index.products.filter((p: any) => p.status !== 'upcoming').map((p: any) => ({ params: { id: safeStem(p.id) } }));
}

export function GET({ params }: { params: { id: string } }) {
  return new Response(readFileSync(resolve(DATA_DIR, `products/${safeStem(params.id)}.json`), 'utf-8'), {
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
  });
}
