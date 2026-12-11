#!/usr/bin/env node
// Post-build guard for site/dist: links, trust features, hard budgets. Zero dependencies.
// Run: npm run build && npm run check   (exit code 1 on any failure)
//
// Built for ~14,500 files / ~400 MB (DECISIONS 81): files are listed once (a Set of paths), HTML pages are read one at
// a time and only small facts are kept (counts, the biggest page per type, linked product ids), so memory stays flat.
// Cross-page anchors are verified at the end by re-reading the few target pages, not by keeping every page.
import { opendirSync, readFileSync, statSync } from 'node:fs';
import { join, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const T0 = Date.now();
const DIST = fileURLToPath(new URL('../dist/', import.meta.url));
const KB = 1000;
const MiB = 1024 * 1024;

// ---- Budgets (DECISIONS 62, 81). Uncompressed HTML bytes per page type; all hard. -------------------------------
// A page type is named by typeOf(route). Types that don't exist yet are declared here so each build round is checked
// automatically (v0.7 plan: docs/v0.7-proposal.md, "Pascal review and PM rulings").
const HTML_BUDGET = {
  home: 60 * KB, // v0.7 R2 home (DECISIONS 84): target ~45 KB
  methodology: 70 * KB, status: 50 * KB, notfound: 30 * KB,
  product: 110 * KB, // /p/<id>/: max 98.1 KB measured, ~101 KB with the v0.7 additions
  sets: 90 * KB, // /sets/ and /sets/<sort>-<eur|usd>/: 347 rows x 230 B
  set: 30 * KB, // /s/<set>/ and its sort variants: <= 37 products x 340 B
  sld: 90 * KB, // /s/sld/ and /s/sld/<n>/: 250 rows x 330 B
  rankhub: 30 * KB, // /rank/
  rank: 40 * KB, // /rank/<group>-<eur|usd>/ top and bottom 50
  rankall: 75 * KB, // /rank/<group>-<mkt>/all/, /all/2/ ...: 250 rows x 260 B
  movers: 30 * KB, // /movers/<eur|usd>/
  products: 120 * KB, // /products/ (v0.8 sketch, DECISIONS 95): 2 x 100 static rows; loose guard (DECISIONS 92)
  other: 30 * KB,
};
// Average bytes per list row (<tr> with <td>, per page) and the largest single row (2x the average budget).
// Single-market rows are the market-in-the-URL lists; two-market rows carry both markets (CSS switch).
const ROW_SINGLE = 230, ROW_TWO = 340;
const ROW_BUDGET = { sets: ROW_SINGLE, rankhub: ROW_SINGLE, rank: ROW_SINGLE, rankall: ROW_SINGLE, movers: ROW_SINGLE, set: ROW_TWO, sld: ROW_TWO };
const JS_BUDGET = 1024; // total inline JS per page, bytes
// External scripts (DECISIONS 92, 95): same-origin, deferred, only these files on these pages.
const EXT_JS = { '/products.js': ['/products/'] };
const MAX_EXT_JS = 12 * KB; // per file
const MAX_LIST = 1 * MiB; // /data/list.json
const FONT_BUDGET = 35 * 1024; // one woff2, bytes
const MAX_FILES = 18000, WARN_FILES = 16000; // Cloudflare Pages free plan: 20,000
const MAX_DIST = 500 * 1e6, WARN_DIST = 450 * 1e6;
const MAX_DATA_FILE = 2 * MiB; // any file under /data/
const MAX_SEARCH = 400 * KB; // /data/search.txt
// Footer legal text that must survive any redesign (whitespace-insensitive).
const LEGAL = [
  'No ads, no affiliate links, no sponsorship.',
  'MTGJSON',
  'mtg-ev is unofficial Fan Content permitted under the Fan Content Policy. Not approved/endorsed by Wizards.',
  'Portions of the materials used are property of Wizards of the Coast. ©Wizards of the Coast LLC.',
  'mtg-ev is not affiliated with, sponsored or endorsed by Wizards of the Coast, Cardmarket, TCGplayer or MTGJSON.',
  'Figures are estimates for information only, not financial advice.',
];
const TIP_NO_LINK_OK = ['data built']; // ⓘ tips allowed without a "How it's calculated" link (by label)

const typeOf = (r) => {
  if (r === '/') return 'home';
  if (r === '/products/') return 'products';
  if (r === '/methodology/') return 'methodology';
  if (r === '/status/') return 'status';
  if (r === '/404') return 'notfound';
  if (/^\/p\/[^/]+\/$/.test(r)) return 'product';
  if (r === '/sets/' || r.startsWith('/sets/')) return 'sets';
  if (r === '/s/sld/' || r.startsWith('/s/sld/')) return 'sld';
  if (r.startsWith('/s/')) return 'set';
  if (r === '/rank/') return 'rankhub';
  if (r.startsWith('/rank/')) return /\/all\//.test(r) ? 'rankall' : 'rank';
  if (r === '/movers/' || r.startsWith('/movers/')) return 'movers';
  return 'other';
};

const errors = [];
let nErr = 0;
const fail = (where, msg) => { nErr++; if (errors.length < 60) errors.push(`${where}: ${msg}`); };
const warns = [];

// ---- 1. List every file once (names and sizes only). -----------------------------------------------------------
const known = new Set(); // every path a link may point to: files as written, pages as routes
const htmlFiles = []; // [absolute path, rel path]
const fontFiles = [], rasterFiles = [], jsFiles = [], bigData = [];
let nFiles = 0, distBytes = 0, searchSize = -1, listSize = -1;
const jsSizes = new Map();
const walk = (dir, relDir) => {
  const d = opendirSync(dir);
  let e;
  while ((e = d.readSync())) {
    const abs = join(dir, e.name), rel = relDir + '/' + e.name;
    if (e.isDirectory()) { walk(abs, rel); continue; }
    nFiles++;
    const size = statSync(abs).size;
    distBytes += size;
    known.add(rel);
    if (e.name.endsWith('.html')) {
      htmlFiles.push([abs, rel]);
      known.add(rel.replace(/index\.html$/, '').replace(/\.html$/, ''));
    }
    if (/\.(woff2?|ttf|otf|eot)$/i.test(e.name)) fontFiles.push([rel, size]);
    if (/\.(png|jpe?g|gif|webp|avif|bmp|ico)$/i.test(e.name) && !/favicon/i.test(rel)) rasterFiles.push(rel);
    if (/\.js$/.test(e.name)) { jsFiles.push(rel); jsSizes.set(rel, size); }
    if (rel === '/data/list.json') listSize = size;
    if (rel.startsWith('/data/') && size > MAX_DATA_FILE) bigData.push([rel, size]);
    if (rel === '/data/search.txt') searchSize = size;
  }
  d.closeSync();
};
try { statSync(DIST); walk(DIST.replace(/[\\/]$/, ''), ''); } catch { console.error(`check: ${DIST} not found, run "npm run build" first`); process.exit(1); }
const routeOf = (rel) => rel.replace(/index\.html$/, '').replace(/\.html$/, '');

const text = (h) => h.replace(/<[^>]+>/g, ' ').replace(/&amp;/g, '&').replace(/&#39;|&apos;/g, "'").replace(/\s+/g, ' ');
const idsOf = (html) => [...html.matchAll(/\sid="([^"]+)"/g)].map((m) => m[1]);

// Market panels and the CSS-only switches (one rule per radio, one panel per market, figures per threshold):
// on home and on every product page that shows figures (a quarantined product has no switches and no panels).
// Set pages have the market switch only, with figures per market in one-letter classes (.e, .u; DECISIONS 83).
const checkSwitches = (r, h, { panels = true, bulk = true } = {}) => {
  const css = [...h.matchAll(/<style\b[^>]*>([\s\S]*?)<\/style>/g)].map((m) => m[1]).join('\n');
  const radios = (name) => [...h.matchAll(new RegExp(`<input[^>]*name="${name}"[^>]*>`, 'g'))].map((m) => (m[0].match(/id="([^"]+)"/) || [])[1]);
  const mk = radios('market');
  if (mk.length < 2) fail(r, `market switch: ${mk.length} radio(s), expected ≥ 2`);
  for (const id of mk) {
    const k = id.replace(/^mk-/, '');
    if (panels && !new RegExp(`class="panel mk mk-${k}\\b`).test(h)) fail(r, `missing market panel for "${k}"`);
    if (!panels && !new RegExp(`class="?${SHORT[k]}[\\s">]`).test(h)) fail(r, `no figures for market "${k}" (class "${SHORT[k]}")`);
    if (!panels && !Object.entries(SHORT).every(([o, c]) => o === k || new RegExp(`body:has\\(#${id}:checked\\) :is\\([^)]*\\.${c}\\b`).test(css))) fail(r, `missing short-class switch rule for #${id}`);
    if (!css.includes(`body:has(#${id}:checked) .mk:not(.mk-${k})`)) fail(r, `missing switch rule for #${id}`);
  }
  const bk = radios('bulk');
  if (bulk) {
    if (bk.length < 2) fail(r, `bulk switch: ${bk.length} radio(s), expected ≥ 2`);
    for (const id of bk) {
      const t = id.replace(/^bulk-/, '');
      if (!css.includes(`body:has(#${id}:checked) .bk:not(.bk-${t})`)) fail(r, `missing switch rule for #${id}`);
      if (!new RegExp(`class="[^"]*\\bbk-${t}\\b`).test(h)) fail(r, `no figures for bulk threshold ${t}`);
    }
  }
  const nSwitches = (mk.length ? 1 : 0) + (bk.length ? 1 : 0);
  if ((h.match(/<input[^>]*checked/g) || []).length !== nSwitches) fail(r, 'expected exactly one checked radio per switch');
};

// ---- 2. One pass over the pages, one page in memory at a time. -------------------------------------------------
const byType = new Map(); // type -> { n, bytes, max, maxRoute, rowMax }
const pending = new Map(); // target route -> Set of fragments to verify after the pass
const linkedProducts = new Set(); // product routes linked from a set page
const productRoutes = [];
let nComp = 0; // product pages with a composition block (DECISIONS 88)
const SHORT = { cardmarket: 'e', tcgplayer: 'u' }; // two-market row classes (src/lib/sets.ts)
let hasHome = false, hasSets = false, nRows = 0, hasRankHub = false, hasProducts = false;
const productsLinked = new Set(); // product routes in the static rows of /products/
const rankRoutes = new Set(); // /rank/<group>-<mkt>/ and their /all/ pages (DECISIONS 86)
const RANK_GROUPS = ['packs', 'boxes', 'bundles', 'decks', 'collections'];
const setsRoutes = new Set(), setVariants = [], setDefaultsWithSorts = [];

for (const [abs, rel] of htmlFiles) {
  const r = routeOf(rel);
  const raw = readFileSync(abs, 'utf8');
  const html = raw.includes('<!--') ? raw.replace(/<!--[\s\S]*?-->/g, '') : raw;
  const type = typeOf(r);
  const size = Buffer.byteLength(raw);
  const st = byType.get(type) ?? { n: 0, bytes: 0, max: 0, maxRoute: '', rowMax: 0, rowAvg: 0 };
  byType.set(type, st);
  st.n++; st.bytes += size;
  if (size > st.max) { st.max = size; st.maxRoute = r; }

  // Duplicate ids break anchors, aria-describedby and the radio switches.
  const ids = idsOf(html);
  const idSet = new Set(ids);
  if (idSet.size !== ids.length) { const seen = new Set(); for (const id of ids) { if (seen.has(id)) fail(r, `duplicate id="${id}"`); seen.add(id); } }

  // Links: in-page #x and internal /path/#x must resolve to a file and an id on the target page.
  const listPage = type === 'set' || type === 'sld';
  for (const [, href] of html.matchAll(/\shref="([^"]*)"/g)) {
    if (/^(https?:)?\/\//.test(href) || /^(mailto|tel):/.test(href)) continue;
    const h = href.indexOf('#');
    const path = (h < 0 ? href : href.slice(0, h)).replace(/\?.*$/, ''); // a query (/products/?type=…) is read by the page's script
    const frag = h < 0 ? undefined : href.slice(h + 1);
    const target = path === '' ? r : path;
    if (path && !known.has(path)) { fail(r, `broken internal link ${href}`); continue; }
    if (listPage && /^\/p\/[^/]+\/$/.test(path)) linkedProducts.add(path);
    if (frag === undefined || frag === '') continue;
    const f = decodeURIComponent(frag);
    if (target === r) { if (!idSet.has(f)) fail(r, `broken anchor ${href} (no id="${frag}" on ${target})`); }
    else { let s = pending.get(target); if (!s) pending.set(target, (s = new Map())); if (!s.has(f)) s.set(f, r); }
  }

  // A block element inside <p> makes the parser close the <p> early: tips and layout silently break.
  for (const [para] of html.matchAll(/<p\b[^>]*>[\s\S]*?<\/p>/g))
    if (/<(details|div|ul|ol|table|section|fieldset|figure|h[1-6]|p)\b/.test(para.slice(2)))
      fail(r, `block element inside <p>: "${text(para).trim().slice(0, 60)}…"`);

  // Every ⓘ tip explains itself with a methodology link, except the allow-listed ones.
  if (html.includes('<details class="info"'))
    for (const [tip] of html.matchAll(/<details class="info"[\s\S]*?<\/details>/g)) {
      const label = (tip.match(/aria-label="What is “([^”]*)”\?"/) || [])[1] ?? '?';
      if (TIP_NO_LINK_OK.includes(label)) continue;
      if (!/<a class="more" href="\/methodology\/#[^"]+"/.test(tip)) fail(r, `ⓘ tip "${label}" has no "How it's calculated" link`);
    }

  // HTML budget per page type.
  const budget = HTML_BUDGET[type];
  if (size > budget) fail(r, `${type} HTML ${(size / KB).toFixed(1)} KB > budget ${budget / KB} KB`);

  // Row budget: average bytes of <tr> with <td> on this page, and the largest row.
  const rb = ROW_BUDGET[type];
  if (rb) {
    let n = 0, tot = 0, max = 0;
    for (const [row] of html.matchAll(/<tr\b[^>]*>[\s\S]*?<\/tr>/g)) {
      if (!row.includes('<td')) continue;
      const b = Buffer.byteLength(row);
      n++; tot += b; if (b > max) max = b;
    }
    if (n) {
      nRows += n;
      const avg = tot / n;
      if (avg > st.rowAvg) st.rowAvg = avg;
      if (max > st.rowMax) st.rowMax = max;
      if (avg > rb) fail(r, `average row ${avg.toFixed(0)} B > budget ${rb} B (${n} rows)`);
      if (max > 2 * rb) fail(r, `largest row ${max} B > ${2 * rb} B (2x the budget)`);
    }
  }

  // JavaScript: at most one inline <script>, ≤ 1 KB; external scripts only as allowed by EXT_JS (same-origin,
  // deferred, empty body); no inline event handlers / javascript: URLs.
  const scripts = html.includes('<script') ? [...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/g)] : [];
  const inline = scripts.filter((s) => !/\ssrc=/.test(s[1]));
  if (inline.length > 1) fail(r, `${inline.length} inline <script> elements (max 1)`);
  const js = inline.reduce((t, s) => t + Buffer.byteLength(s[2].trim()), 0);
  if (js > JS_BUDGET) fail(r, `inline JS ${js} B > ${JS_BUDGET} B`);
  for (const s of scripts) {
    const src = (s[1].match(/\ssrc="([^"]*)"/) || [])[1];
    if (src === undefined) continue;
    if (!EXT_JS[src]?.includes(r)) fail(r, `external <script src="${src}"> not allowed on this page`);
    else if (!/\sdefer\b/.test(s[1]) || s[2].trim()) fail(r, `<script src="${src}"> must be deferred and empty`);
    else if (!known.has(src)) fail(r, `<script src="${src}">: no such file`);
  }
  for (const [src, pages] of Object.entries(EXT_JS)) if (pages.includes(r) && !scripts.some((s) => s[1].includes(`src="${src}"`))) fail(r, `missing <script defer src="${src}">`);
  if (/\son[a-z]+="/i.test(scripts.length ? html.replace(/<script[\s\S]*?<\/script>/g, '') : html)) fail(r, 'inline event handler attribute (counts as JS)');
  if (/href="javascript:/i.test(html)) fail(r, 'javascript: URL');

  // No third-party requests: external src/srcset/poster, <link> to another origin (except plain navigation), CSS url()/@import.
  for (const [, v] of html.matchAll(/\s(?:src|srcset|poster|data)="([^"]+)"/g)) if (/(^|\s|,)(https?:)?\/\//.test(v)) fail(r, `external resource ${v}`);
  for (const [tag] of html.matchAll(/<link\b[^>]*>/g)) {
    const href = (tag.match(/href="([^"]+)"/) || [])[1] || '';
    if (/^(https?:)?\/\//.test(href) && !(/rel="canonical"/.test(tag) && href.startsWith('https://mtg-ev.pages.dev/'))) fail(r, `external <link> ${href}`);
    if (/rel="[^"]*stylesheet/.test(tag)) fail(r, `render-blocking stylesheet <link> ${href} (styles must be inlined)`);
  }
  for (const [, css] of html.matchAll(/<style\b[^>]*>([\s\S]*?)<\/style>/g)) {
    if (/@import/.test(css)) fail(r, '@import in CSS');
    for (const [, u] of css.matchAll(/url\(\s*['"]?([^'")]+)/g)) if (/^(https?:)?\/\//.test(u)) fail(r, `external CSS url(${u})`);
    for (const [ff] of css.matchAll(/@font-face\s*{[^}]*}/g)) if (!/font-display:\s*(swap|optional)/.test(ff)) fail(r, '@font-face without font-display: swap|optional');
  }
  // Raster images (favicon excepted) and <iframe>.
  for (const [, v] of html.matchAll(/<img\b[^>]*src="([^"]+)"/g)) if (!/\.svg(\?|$)/.test(v)) fail(r, `raster <img> ${v}`);
  if (/<iframe\b/.test(html)) fail(r, '<iframe>');

  // Footer legal text.
  const fs = html.indexOf('<footer');
  const foot = fs < 0 ? '' : html.slice(fs, html.indexOf('</footer>', fs) + 9);
  if (!foot) fail(r, 'no <footer>');
  else { const t = text(foot); for (const s of LEGAL) if (!t.includes(s)) fail(r, `footer legal text missing: "${s.slice(0, 50)}…"`); }

  // Trust: every page links to the methodology.
  if (r !== '/methodology/' && !/href="\/methodology\/(#[^"]*)?"/.test(html)) fail(r, 'no link to /methodology/');

  // Switches: every product page that shows figures (CSS radios), set pages (market only, short classes), and the
  // /sets/ lists (market in the URL: a pair of links, the current one marked).
  // Sort variants (DECISIONS 84): a variant names its order, carries rel=canonical to its default, and its row of
  // order links has every order once with the current one marked; a default page has no canonical.
  const canon = (html.match(/<link rel="canonical" href="https:\/\/mtg-ev\.pages\.dev([^"]*)"/) || [])[1];
  if (canon && !known.has(canon)) fail(r, `rel=canonical to ${canon}: no such page`);
  const linkRow = (label) => {
    const p = html.match(new RegExp(`<p class="mklinks">${label}:[\\s\\S]*?</p>`));
    return p ? { cur: (p[0].match(/aria-current="page"/g) || []).length, n: (p[0].match(/<a |<strong/g) || []).length } : null;
  };
  if (r === '/') {
    hasHome = true;
    // Home (R2): CSS market switch with figures per market (.e/.u); the headline names booster packs, links to the
    // chart it summarises and explains itself (ⓘ to the methodology).
    checkSwitches(r, html, { panels: false, bulk: false });
    if (!/typical booster pack returns/.test(text(html))) fail(r, 'headline does not name "booster pack"');
    // v0.8 sketch (DECISIONS 95): the headline numbers link to the booster-pack list they summarise, per market; one
    // tile per product type links to its list.
    for (const q of ['type=packs"', 'type=packs&amp;mkt=usd"']) if (!html.includes(`href="/products/?${q}`)) fail(r, `headline numbers do not link to the packs list (/products/?${q.replace(/"$/, '')})`);
    for (const g of RANK_GROUPS) if (!html.includes(`href="/products/?type=${g}"`)) fail(r, `no link to the ${g} list`);
    if (!/href="\/methodology\/#typical-booster"/.test(html)) fail(r, 'headline has no methodology link (#typical-booster)');
  } else if (type === 'products') {
    // /products/ (DECISIONS 95): market switch; type tabs (6, counts, one current); sort links (5 + reverse, one
    // current); the sentence that states type, market and order; static rows that link product pages.
    hasProducts = true;
    checkSwitches(r, html, { panels: false, bulk: false });
    const tabs = html.match(/<nav id="tabs"[\s\S]*?<\/nav>/)?.[0] ?? '';
    const nt = (tabs.match(/<a /g) || []).length, ct = (tabs.match(/aria-current="page"/g) || []).length;
    if (nt !== 6 || ct !== 1 || (tabs.match(/<span>[\d,]+<\/span>/g) || []).length !== 6) fail(r, `type tabs: ${nt} tabs, ${ct} current (expected 6 with counts, 1 current)`);
    const so = html.match(/<p class="mklinks" id="sorts">[\s\S]*?<\/p>/)?.[0] ?? '';
    if ((so.match(/data-s=/g) || []).length !== 5 || (so.match(/aria-current="page"/g) || []).length !== 1 || !/id="rev"/.test(so)) fail(r, 'sort links: expected 5, one current, and a reverse link');
    const say = text(html.match(/<p id="say"[\s\S]*?<\/p>/)?.[0] ?? '');
    for (const m of ['Cardmarket', 'TCGplayer']) if (!new RegExp(`Booster packs on ${m}, best return first: [\\d,]+ ranked by return`).test(say)) fail(r, `sentence does not state type, market (${m}) and order`);
    if (!/href="\/methodology\/#rankings"/.test(html)) fail(r, 'no link to /methodology/#rankings');
    for (const [, id] of html.matchAll(/<td><a href="(\/p\/[^"]+\/)"/g)) productsLinked.add(id);
    if (productsLinked.size === 0) fail(r, 'no product rows');
  } else if (type === 'product') {
    productRoutes.push(r);
    if (/name="market"/.test(html)) checkSwitches(r, html);
    else if (!/Not available yet/.test(html)) fail(r, 'no market switch and no "Not available yet" reason');
    // Rank line (DECISIONS 86): one per market on a page with figures (CSS switch classes), one plain line otherwise;
    // each links to the rankings (the full-list row anchors are verified with the other cross-page anchors).
    const rl = [...html.matchAll(/<p class="note rkl( [eu])?">([\s\S]*?)<\/p>/g)];
    if (/name="market"/.test(html) ? !(rl.some((x) => x[1] === ' e') && rl.some((x) => x[1] === ' u')) : rl.length !== 1) fail(r, `rank line: ${rl.length} found`);
    for (const x of rl) if (!/href="\/rank\//.test(x[2])) fail(r, 'rank line without a link to the rankings');
    // Composition (DECISIONS 88): a product whose data file has `composition` renders the block (with its methodology
    // link); a product without it shows no block (the contents list instead), so nothing is ever written by hand.
    const df = html.match(/href="(\/data\/products\/[^"]+\.json)"/);
    let comp = null;
    try { comp = df ? JSON.parse(readFileSync(join(DIST, ...decodeURI(df[1]).split('/').filter(Boolean)), 'utf8')).composition : null; } catch { fail(r, `product data file ${df?.[1]} unreadable`); }
    const hasComp = comp && (comp.items?.length || comp.parts?.length);
    const block = /<section class="comp"/.test(html);
    if (hasComp && !block) fail(r, '`composition` in the data file but no composition block');
    if (!hasComp && block) fail(r, 'composition block without `composition` in the data file');
    if (block) { nComp++; if (!/href="\/methodology\/#composition"/.test(html)) fail(r, 'composition block without its methodology link (#composition)'); }
  } else if (type === 'set' || type === 'sld') {
    checkSwitches(r, html, { panels: false, bulk: false });
    if (!/Order: /.test(text(html))) fail(r, 'list does not name its order ("Order: …")');
    const m = r.match(/^(\/s\/[^/]+\/)(return-eur|return-usd|name)\/$/);
    const row = linkRow('Sort within each type');
    if (m) {
      setVariants.push(r);
      if (canon !== m[1]) fail(r, `sort variant without rel=canonical to ${m[1]}`);
      if (!row) fail(r, 'sort variant without its row of order links');
    } else if (canon) fail(r, `default page with rel=canonical to ${canon}`);
    if (row && (row.n !== 4 || row.cur !== 1)) fail(r, `order links: ${row.n} entries, ${row.cur} current (expected 4 and 1)`);
    if (row && !m) setDefaultsWithSorts.push(r);
  } else if (type === 'sets') {
    if (r === '/sets/') hasSets = true;
    setsRoutes.add(r);
    const mk = linkRow('Market'), so = linkRow('Sort');
    if (!mk || mk.cur !== 1 || mk.n !== 2) fail(r, 'no market links (2) with the current one marked');
    if (!so || so.cur !== 1 || so.n !== 5) fail(r, 'no order links (5) with the current one marked');
    if (!/Order: /.test(text(html))) fail(r, 'list does not name its order ("Order: …")');
    if (r === '/sets/' ? canon : canon !== '/sets/') fail(r, r === '/sets/' ? 'canonical on the default list' : 'variant without rel=canonical to /sets/');
  }
  else if (type === 'rankhub') {
    hasRankHub = true;
    checkSwitches(r, html, { panels: false, bulk: false });
    if (canon) fail(r, 'rankings hub with rel=canonical');
    if (!/href="\/methodology\/#rankings"/.test(html)) fail(r, 'no link to /methodology/#rankings');
  } else if (type === 'rank' || type === 'rankall') {
    // Group page /rank/<g>-<mkt>/ and full lists /all/[<value|price>/][<n>/]: the rule and the count left out are
    // stated; Group (5) and Market (2) links, Sort (3) on full lists, one current each; value/price lists carry
    // rel=canonical to /all/, the rest none.
    rankRoutes.add(r);
    const m = r.match(/^\/rank\/([a-z]+)-(eur|usd)\/(?:all\/(?:(value|price)\/)?(?:(\d+)\/)?)?$/);
    if (!m || !RANK_GROUPS.includes(m[1])) fail(r, 'unexpected ranking URL');
    else {
      const t = text(html);
      if (!/ ranked on (Cardmarket|TCGplayer)/.test(t) || !/(not ranked: |Every one is ranked)/.test(t)) fail(r, 'eligibility rule or count of products not ranked missing');
      if (!/Order: /.test(t)) fail(r, 'list does not name its order ("Order: …")');
      if (!/href="\/methodology\/#rankings"/.test(html)) fail(r, 'no link to /methodology/#rankings');
      const gr = linkRow('Group'), mk = linkRow('Market');
      if (!gr || gr.n !== 5 || gr.cur !== 1) fail(r, 'no group links (5) with the current one marked');
      if (!mk || mk.n !== 2 || mk.cur !== 1) fail(r, 'no market links (2) with the current one marked');
      if (type === 'rankall') {
        const so = linkRow('Sort');
        if (!so || so.n !== 3 || so.cur !== 1) fail(r, 'no order links (3) with the current one marked');
        const want = m[3] ? `/rank/${m[1]}-${m[2]}/all/` : undefined;
        if (canon !== want) fail(r, want ? `order variant without rel=canonical to ${want}` : `default list with rel=canonical to ${canon}`);
      } else if (canon) fail(r, `group page with rel=canonical to ${canon}`);
    }
  }
  const nav = html.match(/<nav>([\s\S]*?)<\/nav>/)?.[1] ?? '';
  if ([...nav.matchAll(/href="([^"]+)"/g)].map((m) => m[1]).join(' ') !== '/products/ /methodology/') fail(r, 'header nav is not Products, Methodology');
  if (!/<footer[\s\S]*href="\/status\/"/.test(html)) fail(r, 'no link to /status/ in the footer');
  if (type === 'home' && !/<header[\s\S]*?<\/header>/.test(html)) fail(r, 'no <header>');
}

// ---- 3. Cross-page checks. ---------------------------------------------------------------------------------------
if (!hasHome) fail('/', 'home page missing');
if (!hasProducts) fail('/products/', 'products list missing');
for (const p of productsLinked) if (!productRoutes.includes(p)) fail('/products/', `row links ${p}: no such product page`);
if (!hasSets) fail('/sets/', 'sets list missing');
if (!hasRankHub) fail('/rank/', 'rankings hub missing');
for (const g of RANK_GROUPS) for (const m of ['eur', 'usd']) for (const p of ['', 'all/', 'all/value/', 'all/price/'])
  if (!rankRoutes.has(`/rank/${g}-${m}/${p}`)) fail(`/rank/${g}-${m}/${p}`, 'ranking page missing');
// The 10 lists: /sets/ plus 9 /sets/<sort>-<mkt>/ (return-eur is /sets/ itself).
for (const s of ['return', 'value', 'price', 'name', 'newest']) for (const m of ['eur', 'usd'])
  if (!(s === 'return' && m === 'eur') && !setsRoutes.has(`/sets/${s}-${m}/`)) fail(`/sets/${s}-${m}/`, 'sets list variant missing');
// Each set page with order links has its 3 variants (the links themselves are checked as internal links above).
const nSetVariants = setVariants.length;
if (nSetVariants !== 3 * setDefaultsWithSorts.length) fail('/s/', `${nSetVariants} set sort variants for ${setDefaultsWithSorts.length} sets with orders (expected 3 each)`);
if (productRoutes.length === 0) fail('/p/', 'no product pages');
// Every product page is reachable from its set page (v0.7).
for (const r of productRoutes) if (!linkedProducts.has(r)) fail(r, 'not linked from a set page');

// Sitemap: every URL is a page here, and every product page is listed.
if (known.has('/sitemap.xml')) {
  const locs = [...readFileSync(join(DIST, 'sitemap.xml'), 'utf8').matchAll(/<loc>https:\/\/mtg-ev\.pages\.dev([^<]*)<\/loc>/g)].map((m) => decodeURI(m[1]));
  const inMap = new Set(locs);
  for (const l of locs) if (!known.has(l)) fail('/sitemap.xml', `${l} is not a page`);
  for (const r of productRoutes) if (!inMap.has(r)) { fail('/sitemap.xml', `no <url> for ${r}`); break; }
} else fail('/sitemap.xml', 'missing');

// Anchors on other pages: re-read only the target pages.
for (const [target, frags] of pending) {
  const file = known.has(target + 'index.html') ? target + 'index.html' : target;
  let ids;
  try { ids = new Set(idsOf(readFileSync(join(DIST, ...file.split('/').filter(Boolean)), 'utf8'))); } catch { continue; } // not an HTML page
  for (const [f, from] of frags) if (!ids.has(f)) fail(from, `broken anchor ${target}#${f} (no such id on ${target})`);
}

// Assets: no raster images except a favicon, at most one woff2 font within budget, no external JS.
for (const f of rasterFiles) fail(f, 'raster image (only the favicon may be raster)');
if (fontFiles.length > 1) fail('fonts', `${fontFiles.length} font files (max 1 woff2)`);
for (const [f, size] of fontFiles) {
  if (!f.endsWith('.woff2')) fail(f, 'font must be woff2');
  if (size > FONT_BUDGET) fail(f, `font ${size} B > ${FONT_BUDGET} B`);
}
for (const f of jsFiles) {
  if (!EXT_JS[f]) fail(f, 'external JS file in dist (not in EXT_JS)');
  else if (jsSizes.get(f) > MAX_EXT_JS) fail(f, `${(jsSizes.get(f) / KB).toFixed(1)} KB > ${MAX_EXT_JS / KB} KB`);
}
// /data/list.json (DECISIONS 95): one row per product page, each id a product page, every market cell well formed.
if (listSize < 0) fail('/data/list.json', 'missing');
else {
  if (listSize > MAX_LIST) fail('/data/list.json', `${(listSize / KB).toFixed(0)} KB > ${MAX_LIST / KB} KB`);
  let L = null;
  try { L = JSON.parse(readFileSync(join(DIST, 'data', 'list.json'), 'utf8')); } catch { fail('/data/list.json', 'not JSON'); }
  if (L) {
    const pr = new Set(productRoutes), ids = new Set();
    if (JSON.stringify(L.groups) !== JSON.stringify(RANK_GROUPS)) fail('/data/list.json', 'groups differ from the five product types');
    for (const row of L.rows) {
      const [id, name, set, g, ...m] = row;
      ids.add(`/p/${id}/`);
      if (!pr.has(`/p/${id}/`)) { fail('/data/list.json', `${id}: no product page`); continue; }
      if (typeof name !== 'string' || !L.sets[set] || !(g >= 0 && g < 5) || row.length !== 7) fail('/data/list.json', `${id}: malformed row`);
      for (const c of m.slice(0, 2)) if (c !== 0 && !(Array.isArray(c) && c.length === 3 && typeof c[0] === 'number')) fail('/data/list.json', `${id}: malformed market cell`);
    }
    for (const p of productRoutes) if (!ids.has(p)) { fail('/data/list.json', `no row for ${p}`); break; }
  }
}

// Global guards.
if (nFiles > MAX_FILES) fail('dist', `${nFiles} files > ${MAX_FILES} (Cloudflare Pages limit 20,000)`);
else if (nFiles > WARN_FILES) warns.push(`${nFiles} files > ${WARN_FILES}: move per-product data to the data branch before the 20,000 limit`);
if (distBytes > MAX_DIST) fail('dist', `${(distBytes / 1e6).toFixed(0)} MB > ${MAX_DIST / 1e6} MB`);
else if (distBytes > WARN_DIST) warns.push(`dist ${(distBytes / 1e6).toFixed(0)} MB > ${WARN_DIST / 1e6} MB`);
for (const [f, size] of bigData) fail(f, `data file ${(size / MiB).toFixed(2)} MiB > ${MAX_DATA_FILE / MiB} MiB`);
if (searchSize > MAX_SEARCH) fail('/data/search.txt', `${(searchSize / KB).toFixed(0)} KB > ${MAX_SEARCH / KB} KB`);

// Search index: one `path<TAB>name` line per product and set; every product page is in it; every path exists.
if (searchSize >= 0) {
  const lines = readFileSync(join(DIST, 'data', 'search.txt'), 'utf8').split('\n');
  if (lines.pop() !== '') fail('/data/search.txt', 'must end with a newline');
  const inSearch = new Set();
  lines.forEach((l, i) => {
    const [p, name, ...x] = l.split('\t');
    if (!p || !name || x.length) { fail('/data/search.txt', `line ${i + 1} is not "path<TAB>name"`); return; }
    inSearch.add(p);
    const base = p.split('#')[0];
    if (!known.has(base)) fail('/data/search.txt', `line ${i + 1}: ${p} is not a page`);
    else if (p.includes('#')) { const s = pending.get(base) ?? new Map(); if (!s.has(p.split('#')[1])) s.set(p.split('#')[1], '/data/search.txt'); pending.set(base, s); }
  });
  for (const r of productRoutes) if (!inSearch.has(r)) fail('/data/search.txt', `no line for ${r}`);
  // anchors named by search lines (none since R1: sets link set pages) are verified here, after the pass above.
  for (const [target, frags] of pending) {
    if (![...frags.values()].includes('/data/search.txt')) continue;
    const file = known.has(target + 'index.html') ? target + 'index.html' : target;
    const ids = new Set(idsOf(readFileSync(join(DIST, ...file.split('/').filter(Boolean)), 'utf8')));
    for (const [f, from] of frags) if (from === '/data/search.txt' && !ids.has(f)) fail(from, `${target}#${f}: no such id`);
  }
}

// ---- 4. Report. ---------------------------------------------------------------------------------------------------
const secs = ((Date.now() - T0) / 1000).toFixed(1);
const rss = Math.round(process.resourceUsage().maxRSS / 1024);
const nPages = htmlFiles.length;
const biggest = [...byType]
  .map(([t, s]) => `${t} ${s.n}p max ${(s.max / KB).toFixed(1)}/${HTML_BUDGET[t] / KB} KB${s.rowAvg ? ` row ${s.rowAvg.toFixed(0)}/${ROW_BUDGET[t]} B` : ''}`)
  .join(' · ');
const ext = [...jsSizes].map(([f, b]) => `${f} ${(b / KB).toFixed(1)} KB`).join(', ');
const summary = `${nPages} pages (${nComp} composition blocks), ${nFiles} files, ${(distBytes / 1e6).toFixed(0)} MB${searchSize >= 0 ? `, search.txt ${(searchSize / KB).toFixed(0)} KB` : ''}${listSize >= 0 ? `, list.json ${(listSize / KB).toFixed(0)} KB` : ''}${ext ? `, ${ext}` : ''}; ${biggest}; ${secs} s, peak ${rss} MB`;
for (const w of warns) console.warn(`check: WARN ${w}`);
if (nErr) {
  console.error(`check: ${nErr} problem(s)\n  ` + errors.join('\n  ') + (nErr > errors.length ? `\n  … ${nErr - errors.length} more` : '') + `\n  (${summary})`);
  process.exit(1);
}
console.log(`check: OK (${summary})`);
