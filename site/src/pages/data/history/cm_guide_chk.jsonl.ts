// Publishes the daily history unchanged at /data/history/cm_guide_chk.jsonl (JSON Lines, one day per line).
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';

export function GET() {
  const p = resolve(process.cwd(), '../data/out/history/cm_guide_chk.jsonl');
  return new Response(existsSync(p) ? readFileSync(p, 'utf-8') : '', {
    headers: { 'Content-Type': 'application/x-ndjson; charset=utf-8' },
  });
}
