// Publishes each product file unchanged at /data/products/<id>.json (schema 3, docs/product-schema.md).
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { index } from '../../../lib/products';

export function getStaticPaths() {
  return index.products.map((p: any) => ({ params: { id: p.id } }));
}

export function GET({ params }: { params: { id: string } }) {
  return new Response(readFileSync(resolve(process.cwd(), `../data/out/products/${params.id}.json`), 'utf-8'), {
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
  });
}
