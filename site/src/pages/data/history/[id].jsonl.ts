// Publishes each product's daily history unchanged at /data/history/<id>.jsonl (schema 3, one day per line).
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { index } from '../../../lib/products';

export function getStaticPaths() {
  return index.products.map((p: any) => ({ params: { id: p.id } }));
}

export function GET({ params }: { params: { id: string } }) {
  const p = resolve(process.cwd(), `../data/out/history/${params.id}.jsonl`);
  return new Response(existsSync(p) ? readFileSync(p, 'utf-8') : '', {
    headers: { 'Content-Type': 'application/x-ndjson; charset=utf-8' },
  });
}
