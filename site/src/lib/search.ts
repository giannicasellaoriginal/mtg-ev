// /data/search.txt: the lazy search index (DECISIONS 81). One line per set and per product: `path<TAB>name`, sets first
// (A-Z), then products (A-Z). The page script fetches it on the first keystroke only, so a reader who never searches
// pays nothing. Round R1 (set pages): point SET_HREF at `/s/<code>/`.
import { index, product } from './products';

const SET_HREF = (code: string) => `/products/#set-${code.toLowerCase()}`; // anchor on the all-products page until /s/<set>/ exists
const clean = (s: string) => s.replace(/[\t\r\n]+/g, ' ').trim();
const byName = (a: string[], b: string[]) => a[1].localeCompare(b[1]) || a[0].localeCompare(b[0]);

export function searchIndex(): string {
  const sets = new Map<string, string>(); // code -> name, from the first product of each set
  const rows: string[][] = [];
  for (const r of index.products) {
    if (!sets.has(r.set)) sets.set(r.set, clean(product(r.id).set.name));
    rows.push([`/p/${r.id}/`, clean(r.name)]);
  }
  const setRows = [...sets].map(([code, name]) => [SET_HREF(code), `${name} (${code})`]);
  return [...setRows.sort(byName), ...rows.sort(byName)].map((x) => x.join('\t')).join('\n') + '\n';
}
