// Publishes the product index unchanged at /data/index.json (one row per product, schema 3).
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { DATA_DIR } from '../../lib/datadir.js';

export function GET() {
  return new Response(readFileSync(resolve(DATA_DIR, 'index.json'), 'utf-8'), {
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
  });
}
