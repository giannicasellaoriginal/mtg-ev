// /data/search.txt: the lazy search index (DECISIONS 81). One line per set and per product: `path<TAB>name`, sets first
// (A-Z), then products (A-Z). The page script fetches it on the first keystroke only, so a reader who never searches
// pays nothing. Sets point to their set page (v0.7 R1).
import { rows, setHref, sets } from './sets';

const SET_HREF = setHref;
const clean = (s: string) => s.replace(/[\t\r\n]+/g, ' ').trim();
const byName = (a: string[], b: string[]) => a[1].localeCompare(b[1]) || a[0].localeCompare(b[0]);

export function searchIndex(): string {
  const setRows = [...sets().values()].map((s) => [SET_HREF(s.code), `${clean(s.name)} (${s.code})`]);
  const prodRows = rows().map((r) => [`/p/${r.id}/`, clean(r.name)]);
  return [...setRows.sort(byName), ...prodRows.sort(byName)].map((x) => x.join('\t')).join('\n') + '\n';
}
