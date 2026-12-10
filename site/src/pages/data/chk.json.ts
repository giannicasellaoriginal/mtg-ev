// Publishes the pipeline output unchanged at /data/chk.json (static file at build time).
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

export function GET() {
  return new Response(readFileSync(resolve(process.cwd(), '../data/out/chk.json'), 'utf-8'), {
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
  });
}
