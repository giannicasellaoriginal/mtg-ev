// Publishes the card table unchanged at /data/cards/<xx>.json (xx = first two characters of the card key,
// `<uuid>:<finish>`; prices per card for every product, DECISIONS 79).
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { DATA_DIR } from '../../../lib/datadir.js';

const DIR = resolve(DATA_DIR, 'cards');

export function getStaticPaths() {
  return existsSync(DIR) ? readdirSync(DIR).filter((f) => f.endsWith('.json')).map((f) => ({ params: { shard: f.slice(0, -5) } })) : [];
}

export function GET({ params }: { params: { shard: string } }) {
  return new Response(readFileSync(resolve(DIR, `${params.shard}.json`), 'utf-8'), {
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
  });
}
