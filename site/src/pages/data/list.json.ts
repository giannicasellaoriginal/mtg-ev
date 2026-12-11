// Published at /data/list.json: one compact row per product for /products/ (lib/plist.ts listData, DECISIONS 95).
import { listData } from '../../lib/plist';
import { index } from '../../lib/products';

export function GET() {
  return new Response(listData(index.built), { headers: { 'Content-Type': 'application/json; charset=utf-8' } });
}
