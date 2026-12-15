// /data/search.txt: the lazy search index (DECISIONS 81). Line 1: `#<TAB>type<TAB>type…` (the product types); then one
// line per set, `path<TAB>name` (A-Z), then per product `path<TAB>name<TAB>set code<TAB>type number` (A-Z), so the
// results read "Play booster box · MKM". The page script fetches it on the first keystroke only. Sets link set pages.
import { rows, setHref, sets } from './sets';

const clean = (s: string) => s.replace(/[\t\r\n]+/g, ' ').trim();
const byName = (a: string[], b: string[]) => a[1].localeCompare(b[1]) || a[0].localeCompare(b[0]);

export function searchIndex(): string {
  const rs = rows(), types = ['#', ...new Set(rs.map((r) => clean(r.type)))];
  const setRows = [...sets().values()].map((s) => [setHref(s.code), `${clean(s.name)} (${s.code})`]);
  const prodRows = rs.map((r) => [`/p/${r.id}/`, clean(r.name), clean(r.set), String(types.indexOf(clean(r.type)))]);
  return [types, ...setRows.sort(byName), ...prodRows.sort(byName)].map((x) => x.join('\t')).join('\n') + '\n';
}
