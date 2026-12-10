// Publishes the last full run's summary unchanged at /data/status_all.json (DECISIONS 78; /status/ is built from it).
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';

export function GET() {
  const p = resolve(process.cwd(), '../data/out/status_all.json');
  return new Response(existsSync(p) ? readFileSync(p, 'utf-8') : '{}', {
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
  });
}
