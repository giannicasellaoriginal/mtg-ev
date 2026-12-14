// Published at /data/upcoming.json: list.json's shape for the upcoming products of /upcoming/ (lib/plist.ts listData, DECISIONS 121).
import { listData } from '../../lib/plist';
import { index } from '../../lib/products';

export function GET() {
  return new Response(listData(index.built, true), { headers: { 'Content-Type': 'application/json; charset=utf-8' } });
}
