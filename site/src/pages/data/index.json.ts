// Publishes the product index unchanged at /data/index.json (one row per product, schema 3).
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

export function GET() {
  return new Response(readFileSync(resolve(process.cwd(), '../data/out/index.json'), 'utf-8'), {
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
  });
}
