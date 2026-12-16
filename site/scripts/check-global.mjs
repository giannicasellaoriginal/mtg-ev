// Cross-page checks of check.mjs, after the pass over the pages: links, sitemap, assets, list.json, search index.
import { existsSync, readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { DATA_DIR, OUT_DIR } from '../src/lib/datadir.js';
import { SITE } from '../src/lib/links.js';
import { DIST, KB, MAX_DATA_FILE, MAX_DIST, MAX_FILES, MAX_LIST, MAX_SEARCH, MiB, RANK_GROUPS, R, MAX_EXT_JS, FONT_BUDGET, WARN_DIST, WARN_FILES, fail, idsOf } from './check-lib.mjs';


// The codes of a price not used are the keys of rules.json's "not_used" group.
const NU_CODES = Object.keys(JSON.parse(readFileSync([DATA_DIR, OUT_DIR].map((d) => resolve(d, 'rules.json')).find(existsSync), 'utf8')).codes.not_used);

export function checkGlobal(S) {
if (!S.hasHome) fail('/', 'home page missing');
if (!S.hasProducts) fail('/products/', 'products list missing');
if (S.nSetPerT === 0) fail('/s/', 'no set page has figures per bulk threshold');
for (const p of S.productsLinked) if (!S.productRoutes.includes(p)) fail('/products/', `row links ${p}: no such product page`);
// v0.8 (DECISIONS 100): /sets/ and /rank/ are gone; their URLs redirect (public/_redirects). Every redirect target
// without a placeholder is a page here, and the removed lists stay removed.
for (const r of ['/sets/', '/rank/']) if (S.known.has(r) || S.known.has(r + 'index.html')) fail(r, 'removed list is back');
if (S.known.has('/_redirects')) {
  const lines = readFileSync(join(DIST, '_redirects'), 'utf8').split('\n').filter((l) => l.trim() && !l.startsWith('#'));
  const from = new Set();
  for (const l of lines) {
    const [src, dst, code, ...x] = l.trim().split(/\s+/);
    if (!dst || code !== '301' || x.length) { fail('/_redirects', `malformed line "${l}"`); continue; }
    from.add(src);
    const path = dst.replace(/\?.*$/, '');
    if (!dst.includes(':') && !S.known.has(path)) fail('/_redirects', `${src} -> ${dst}: no such page`);
  }
  for (const s of ['/sets/', '/sets/value-usd/', '/rank/*', '/rank/packs-eur/*', '/s/:code/return-eur/']) if (![...from].some((f) => f === s || (f.endsWith('*') && s.startsWith(f.slice(0, -1))))) fail('/_redirects', `no redirect for ${s}`);
} else fail('/_redirects', 'missing');
if (S.productRoutes.length === 0) fail('/p/', 'no product pages');


// Sitemap: every URL is a page here, and every product page is listed.
if (S.known.has('/sitemap.xml')) {
  const locs = [...readFileSync(join(DIST, 'sitemap.xml'), 'utf8').matchAll(/<loc>([^<]*)<\/loc>/g)].map((m) => decodeURI(m[1].replace(SITE, '')));
  const inMap = new Set(locs);
  for (const l of locs) if (!S.known.has(l)) fail('/sitemap.xml', `${l} is not a page`);
  for (const r of S.productRoutes) if (!inMap.has(r)) { fail('/sitemap.xml', `no <url> for ${r}`); break; }
} else fail('/sitemap.xml', 'missing');

// Anchors on other pages: re-read only the target pages.
for (const [target, frags] of S.pending) {
  const file = S.known.has(target + 'index.html') ? target + 'index.html' : target;
  let ids;
  try { ids = new Set(idsOf(readFileSync(join(DIST, ...file.split('/').filter(Boolean)), 'utf8'))); } catch { continue; } // not an HTML page
  for (const [f, from] of frags) if (!ids.has(f)) fail(from, `broken anchor ${target}#${f} (no such id on ${target})`);
}

// Assets: no raster images except a favicon and the link preview image (no page loads it), at most one woff2 font within budget, no external JS.
for (const f of S.rasterFiles) if (f !== '/og.png') fail(f, 'raster image (only the favicon and og.png may be raster)');
if (S.fontFiles.length > 1) fail('fonts', `${S.fontFiles.length} font files (max 1 woff2)`);
for (const [f, size] of S.fontFiles) {
  if (!f.endsWith('.woff2')) fail(f, 'font must be woff2');
  if (size > FONT_BUDGET) fail(f, `font ${size} B > ${FONT_BUDGET} B`);
}
for (const f of S.jsFiles) {
  if (S.jsSizes.get(f) > MAX_EXT_JS) fail(f, `${(S.jsSizes.get(f) / KB).toFixed(1)} KB > ${MAX_EXT_JS / KB} KB`);
}
// /data/list.json (released) and /data/upcoming.json (DECISIONS 95, 121): one row per product page, each id a product page,
// every market cell well formed; an upcoming row has release and stage, its price is the official price (a return is a floor).
const ids = new Set();
if (S.listSize < 0) fail('/data/list.json', 'missing');
else if (S.listSize > MAX_LIST) fail('/data/list.json', `${(S.listSize / KB).toFixed(0)} KB > ${MAX_LIST / KB} KB`);
for (const [file, up] of [['list.json', false], ['upcoming.json', true]]) {
  const where = `/data/${file}`;
  let L = null;
  try { L = JSON.parse(readFileSync(join(DIST, 'data', file), 'utf8')); } catch { fail(where, 'missing or not JSON'); }
  if (!L) continue;
  const pr = new Set(S.productRoutes);
  if (JSON.stringify(L.groups) !== JSON.stringify(RANK_GROUPS)) fail(where, 'groups differ from the five product types');
  // The home tiles' counts are the list's: rows of the type, or of the quick group (its bit in r[7]).
  if (!up) for (const [g, n] of S.homeCounts) {
    const is = L.groups.includes(g) ? L.rows.filter((x) => L.groups[x[3]] === g).length : L.rows.filter((x) => x[7] & (1 << L.quick.indexOf(g))).length;
    if (n !== is) { fail('/', `the ${g} tile says ${n} products, the list has ${is}`); break; }
  }
  // The typical-booster line counts exactly the packs with a usable price (a return in the market's cell).
  if (!up) for (const [c, n] of Object.entries(S.homePacks)) {
    const want = L.rows.filter((x) => x[3] === 0 && !x[6] && typeof x['eu'.indexOf(c) + 4]?.[2] === 'number').length;
    if (n !== want) fail('/', `typical-booster line counts ${n} packs, ${want} have a usable price`);
  }
  for (const row of L.rows) {
    const [id, name, set, g, ...m] = row;
    ids.add(`/p/${id}/`);
    if (!pr.has(`/p/${id}/`)) { fail(where, `${id}: no product page`); continue; }
    if (typeof name !== 'string' || !L.sets[set] || !(g >= 0 && g < 5) || row.length !== (up ? 10 : 8)) fail(where, `${id}: malformed row`);
    if (up) {
      S.upIds.add(id);
      if (!/^\d{4}-\d\d-\d\d$/.test(row[8]) || !['upcoming', 'just_released'].includes(row[9])) fail(where, `${id}: upcoming row with a release not YYYY-MM-DD or an unknown stage`);
    }
    // Market cell (DECISIONS 100): [value (cents), price, return, value at bulk 1, 2, 5 (4 dp)], each ≤ the one before.
    // Sealed price: a number > 0, null (none) or the code of a rule that set it aside (then no return; DECISIONS 105).
    m.slice(0, 2).forEach((c, i) => {
      if (!Array.isArray(c)) return;
      if (typeof c[1] === 'string') { S.nuCells.set(`${'eu'[i]} ${id}`, c[1]); if (up || !NU_CODES.includes(c[1]) || c[2] !== null) fail(where, `${id}: unknown price-not-used code ${c[1]} or a return with it`); }
      else if (!(c[1] === null || c[1] > 0)) fail(where, `${id}: sealed price ${c[1]}`);
    });
    // A market not shown is 0 (absent) or the code of its reason; a price not used adds its price and return (8 long).
    for (const c of m.slice(0, 2)) if (c !== 0 && typeof c !== 'string' && !(Array.isArray(c) && (c.length === 6 || c.length === 8 && typeof c[1] === 'string' && c[6] > 0) && typeof c[0] === 'number' && c.slice(3, 6).every((v, i) => v === null || (typeof v === 'number' && v <= (i ? c[2 + i] ?? Infinity : c[0] + 0.005) + 1e-3)))) fail(where, `${id}: malformed market cell`);
  }
}
for (const p of S.productRoutes) if (!ids.has(p)) { fail('/data/list.json', `no row for ${p}`); break; }
if (S.nuCells.size && !S.nBadges) fail("/", "prices not used in list.json but no warning badge on any page");
for (const [, id] of S.homeBest) if (S.upIds.has(id)) fail('/', `best-3 tile lists upcoming product ${id}`);
for (const id of S.soonIds) if (!S.upIds.has(id)) fail('/', `"Coming soon" lists ${id}, which is not upcoming`);
for (const [c, id] of S.homeBest) if (S.nuCells.has(`${c} ${id}`)) fail('/', `best-3 tile lists ${id}, whose ${c === 'e' ? 'Cardmarket' : 'TCGplayer'} price is not used`);

// Every product page is reachable from its set page, an upcoming one from /upcoming/ (v0.7, DECISIONS 121).
for (const r of S.productRoutes) if (!S.linkedProducts.has(r) && !(S.upIds.has(r.split('/')[2]) && S.productsLinked.has(r))) fail(r, 'not linked from a set page or /upcoming/');

// Global guards.
if (S.nFiles > MAX_FILES) fail('dist', `${S.nFiles} files > ${MAX_FILES} (Cloudflare Pages limit 20,000)`);
else if (S.nFiles > WARN_FILES) R.warns.push(`${S.nFiles} files > ${WARN_FILES}: move per-product data to the data branch before the 20,000 limit`);
if (S.distBytes > MAX_DIST) fail('dist', `${(S.distBytes / 1e6).toFixed(0)} MB > ${MAX_DIST / 1e6} MB`);
else if (S.distBytes > WARN_DIST) R.warns.push(`dist ${(S.distBytes / 1e6).toFixed(0)} MB > ${WARN_DIST / 1e6} MB`);
for (const [f, size] of S.bigData) fail(f, `data file ${(size / MiB).toFixed(2)} MiB > ${MAX_DATA_FILE / MiB} MiB`);
if (S.searchSize > MAX_SEARCH) fail('/data/search.txt', `${(S.searchSize / KB).toFixed(0)} KB > ${MAX_SEARCH / KB} KB`);

// Search index (lib/search.ts): line 1 `#<TAB>type…`; then `path<TAB>name` per set, `path<TAB>name<TAB>set<TAB>type number`
// per product; every product page is in it; every path exists.
if (S.searchSize >= 0) {
  const lines = readFileSync(join(DIST, 'data', 'search.txt'), 'utf8').split('\n');
  if (lines.pop() !== '') fail('/data/search.txt', 'must end with a newline');
  const types = lines.shift().split('\t');
  if (types[0] !== '#') fail('/data/search.txt', 'line 1 is not "#<TAB>type…"');
  const inSearch = new Set();
  lines.forEach((l, i) => {
    const [p, name, set, ty, ...x] = l.split('\t');
    if (!p || !name || x.length || (set != null && !(set && +ty > 0 && types[+ty]))) { fail('/data/search.txt', `line ${i + 2} is not "path<TAB>name[<TAB>set<TAB>type]"`); return; }
    inSearch.add(p);
    const base = p.split('#')[0];
    if (!S.known.has(base)) fail('/data/search.txt', `line ${i + 1}: ${p} is not a page`);
    else if (p.includes('#')) { const s = S.pending.get(base) ?? new Map(); if (!s.has(p.split('#')[1])) s.set(p.split('#')[1], '/data/search.txt'); S.pending.set(base, s); }
  });
  for (const r of S.productRoutes) if (!inSearch.has(r)) fail('/data/search.txt', `no line for ${r}`);
  // anchors named by search lines (none since R1: sets link set pages) are verified here, after the pass above.
  for (const [target, frags] of S.pending) {
    if (![...frags.values()].includes('/data/search.txt')) continue;
    const file = S.known.has(target + 'index.html') ? target + 'index.html' : target;
    const ids = new Set(idsOf(readFileSync(join(DIST, ...file.split('/').filter(Boolean)), 'utf8')));
    for (const [f, from] of frags) if (from === '/data/search.txt' && !ids.has(f)) fail(from, `${target}#${f}: no such id`);
  }
}
}
