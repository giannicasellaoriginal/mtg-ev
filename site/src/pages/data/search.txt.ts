// Published at /data/search.txt (see src/lib/search.ts). Budget: 400 KB (check.mjs).
import { searchIndex } from '../../lib/search';

export function GET() {
  return new Response(searchIndex(), { headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
}
