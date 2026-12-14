#!/usr/bin/env node
// Post-build guard for site/dist: links, trust features, correctness; one loose size guard per page type (DECISIONS
// 92, 103). Zero dependencies.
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

// ---- Size guard (DECISIONS 92, 103): no per-type budgets; a page type fails only when its largest page is more than
// twice its baseline below (uncompressed bytes, measured on full data at the v0.8 build, 2026-12-11). Re-measure and
// update a baseline when a page grows on purpose.
const BASELINE = {
  home: 53 * KB, products: 62 * KB, methodology: 58 * KB, status: 39 * KB, notfound: 16 * KB,
  product: 120 * KB, set: 41 * KB, sld: 144 * KB, other: 16 * KB,
};
// External scripts (DECISIONS 92, 103): any same-origin file, deferred, with an empty body.
const MAX_EXT_JS = 16 * KB; // per file (sanity: products.js is ~11 KB)
const MAX_LIST = 1 * MiB; // /data/list.json
const FONT_BUDGET = 35 * 1024; // one woff2, bytes
const MAX_FILES = 18000, WARN_FILES = 16000; // Cloudflare Pages free plan: 20,000
const MAX_DIST = 700 * 1e6, WARN_DIST = 600 * 1e6;   // own guard; Cloudflare caps files (20,000) and file size, not the total
const MAX_DATA_FILE = 2 * MiB; // any file under /data/
const MAX_INDEX = 4 * MiB; // /data/index.json: ≤ 1 KB per product (docs/product-schema.md); 2.05 MiB on 2026-12-11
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
  if (r === '/s/sld/' || r.startsWith('/s/sld/')) return 'sld';
  if (r.startsWith('/s/')) return 'set';
  return 'other';
};

const errors = [];
let nErr = 0;
const fail = (where, msg) => { nErr++; if (errors.length < 60 && !errors.includes(`${where}: ${msg}`)) errors.push(`${where}: ${msg}`); };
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
    if (rel.startsWith('/data/') && size > (rel === '/data/index.json' ? MAX_INDEX : MAX_DATA_FILE)) bigData.push([rel, size]);
    if (rel === '/data/search.txt') searchSize = size;
  }
  d.closeSync();
};
try { statSync(DIST); walk(DIST.replace(/[\\/]$/, ''), ''); } catch { console.error(`check: ${DIST} not found, run "npm run build" first`); process.exit(1); }
const routeOf = (rel) => rel.replace(/index\.html$/, '').replace(/\.html$/, '');

const text = (h) => h.replace(/<[^>]+>/g, ' ').replace(/&amp;/g, '&').replace(/&#39;|&apos;/g, "'").replace(/\s+/g, ' ');
const idsOf = (html) => [...html.matchAll(/\sid="([^"]+)"/g)].map((m) => m[1]);

// The site-wide setting (DECISIONS 99, 100): on every page, the header holds the market radios (2) and the bulk
// radios (4), exactly one checked each, the stored-setting script, and the CSS rules that show one market and one
// threshold. Pages with figures carry them per market (panels .mk-<k> or short classes .e/.u) and per threshold
// (.bk-<t> in panels, .e<t>/.u<t> in rows and lines).
const BULK = ['0', '1', '2', '5'];
const checkSetting = (r, h) => {
  const head = h.match(/<header[\s\S]*?<\/header>/)?.[0] ?? '';
  const radios = (name) => [...head.matchAll(new RegExp(`<input[^>]*name="${name}"[^>]*>`, 'g'))].map((m) => m[0]);
  const mk = radios('market'), bk = radios('bulk');
  if (mk.map((x) => (x.match(/id="([^"]+)"/) || [])[1]).join() !== 'mk-cardmarket,mk-tcgplayer') fail(r, 'header: market radios are not Cardmarket, TCGplayer');
  if (bk.map((x) => (x.match(/id="([^"]+)"/) || [])[1]).join() !== BULK.map((t) => `bulk-${t}`).join()) fail(r, 'header: bulk radios are not 0, 1, 2, 5');
  if (mk.filter((x) => /\schecked/.test(x)).length !== 1 || bk.filter((x) => /\schecked/.test(x)).length !== 1) fail(r, 'header: expected exactly one checked radio per switch');
  if (!/<input[^>]*id="mk-cardmarket"[^>]*checked/.test(head) || !/<input[^>]*id="bulk-0"[^>]*checked/.test(head)) fail(r, 'header: defaults are not Cardmarket and 0');
  if (!/href="\/methodology\/#sellable-value"/.test(head)) fail(r, 'header: bulk threshold without its ⓘ to #sellable-value');
  if (!/<script>[^<]*localStorage[^<]*<\/script>/.test(head)) fail(r, 'header: no stored-setting script');
  if ((h.match(/name="(market|bulk)"/g) || []).length !== 6) fail(r, 'market or bulk radios outside the header');
  const css = [...h.matchAll(/<style\b[^>]*>([\s\S]*?)<\/style>/g)].map((m) => m[1]).join('\n');
  for (const [k, o] of [['cardmarket', 'tcgplayer'], ['tcgplayer', 'cardmarket']]) {
    if (!css.includes(`body:has(#mk-${k}:checked) .mk:not(.mk-${k})`)) fail(r, `missing switch rule for #mk-${k}`);
    if (!css.includes(`body:has(#mk-${k}:checked) :is(.${SHORT[o]},${BULK.map((t) => `.${SHORT[o]}${t}`).join(',')})`)) fail(r, `missing short-class switch rule for #mk-${k}`);
  }
  for (const t of BULK) {
    const others = BULK.filter((x) => x !== t);
    if (!css.includes(`body:has(#bulk-${t}:checked) .bk:not(.bk-${t})`) || !css.includes(`body:has(#bulk-${t}:checked) :is(${['e', 'u'].flatMap((c) => others.map((x) => `.${c}${x}`)).join(',')})`)) fail(r, `missing switch rule for #bulk-${t}`);
  }
};
// Figures per market (panels or short classes) and per threshold, on pages that show figures.
const checkFigures = (r, h, { panels = false, perT = true } = {}) => {
  for (const k of ['cardmarket', 'tcgplayer']) {
    if (panels && !new RegExp(`class="panel mk mk-${k}\\b`).test(h)) fail(r, `missing market panel for "${k}"`);
    if (!panels && !new RegExp(`class="?(st )?${SHORT[k]}\\d?[\\s">]`).test(h)) fail(r, `no figures for market "${k}" (class "${SHORT[k]}")`);
  }
  if (perT) for (const t of BULK) if (!new RegExp(panels ? `class="[^"]*\\bbk-${t}\\b` : `class="?[eu]${t}[\\s">]`).test(h)) fail(r, `no figures for bulk threshold ${t}`);
};

// ---- 2. One pass over the pages, one page in memory at a time. -------------------------------------------------
const byType = new Map(); // type -> { n, bytes, max, maxRoute, rowMax }
const pending = new Map(); // target route -> Set of fragments to verify after the pass
const linkedProducts = new Set(); // product routes linked from a set page
const productRoutes = [];
let nComp = 0; // product pages with a composition block (DECISIONS 88)
const SHORT = { cardmarket: 'e', tcgplayer: 'u' }; // two-market row classes (src/lib/sets.ts)
let hasHome = false, hasProducts = false, nSetPerT = 0;
const soonIds = [], upIds = new Set(); // upcoming: home box ids; ids of upcoming rows in list.json
const homeBest = [], nuCells = new Map(); let nBadges = 0; // DECISIONS 105
const NU_CODES = ['price_under_1', 'price_far_below_value', 'illiquid', 'no_offers', 'markets_disagree', 'price_below_parts'];
const productsLinked = new Set(); // product routes in the static rows of /products/
const RANK_GROUPS = ['packs', 'boxes', 'bundles', 'decks', 'collections'];
// The /products/ tabs: the quick tabs of list.json, the five types, all (DECISIONS 117).
const QUICK_N = (() => { try { return JSON.parse(readFileSync(join(DIST, 'data', 'list.json'), 'utf8')).quick.length; } catch { return 0; } })();
const N_TABS = QUICK_N + RANK_GROUPS.length + 1;

for (const [abs, rel] of htmlFiles) {
  const r = routeOf(rel);
  const raw = readFileSync(abs, 'utf8');
  const html = raw.includes('<!--') ? raw.replace(/<!--[\s\S]*?-->/g, '') : raw;
  const type = typeOf(r);
  const size = Buffer.byteLength(raw);
  const st = byType.get(type) ?? { n: 0, bytes: 0, max: 0, maxRoute: '' };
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

  // JavaScript (DECISIONS 92, 103): inline scripts are free; an external script must be a same-origin file that
  // exists, deferred, with an empty body; no inline event handlers / javascript: URLs.
  const scripts = html.includes('<script') ? [...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/g)] : [];
  for (const s of scripts) {
    const src = (s[1].match(/\ssrc="([^"]*)"/) || [])[1];
    if (src === undefined) continue;
    if (!/^\/[^/]/.test(src)) fail(r, `<script src="${src}"> is not a same-origin path`);
    else if (!/\sdefer\b/.test(s[1]) || s[2].trim()) fail(r, `<script src="${src}"> must be deferred and empty`);
    else if (!known.has(src)) fail(r, `<script src="${src}">: no such file`);
  }
  if (r === '/products/' && !scripts.some((s) => s[1].includes('src="/products.js"'))) fail(r, 'missing <script defer src="/products.js">');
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

  checkSetting(r, html);
  const canon = (html.match(/<link rel="canonical" href="https:\/\/mtg-ev\.pages\.dev([^"]*)"/) || [])[1];
  if (canon && !known.has(canon)) fail(r, `rel=canonical to ${canon}: no such page`);
  if (r === '/') {
    hasHome = true;
    // Home (R2): CSS market switch with figures per market (.e/.u); the headline names booster packs, links to the
    // chart it summarises and explains itself (ⓘ to the methodology).
    checkFigures(r, html);
    if (!/typical booster pack returns/.test(text(html))) fail(r, 'headline does not name "booster pack"');
    for (const c of ['e', 'u']) for (const t of BULK) if (!new RegExp(`<div class="${c}${t}">[^<]*Today the typical booster pack returns`).test(html)) fail(r, `no typical-booster line for ${c}${t}`);
    // v0.8 sketch (DECISIONS 95): the headline numbers link to the booster-pack list they summarise, per market; one
    // tile per product type links to its list.
    for (const q of ['type=packs"', 'type=packs&amp;mkt=usd"']) if (!html.includes(`href="/products/?${q}`)) fail(r, `headline numbers do not link to the packs list (/products/?${q.replace(/"$/, '')})`);
    for (const g of RANK_GROUPS) if (!html.includes(`href="/products/?type=${g}"`)) fail(r, `no link to the ${g} list`);
    if (!/href="\/methodology\/#typical-booster"/.test(html)) fail(r, 'headline has no methodology link (#typical-booster)');
    // Tiles' best 3 per market (checked against list.json below): never a product whose sealed price is not used (105).
    for (const [, c, ol] of html.matchAll(/<div class="([eu])\d?">\s*<ol class="best">([\s\S]*?)<\/ol>/g))
      for (const [, id] of ol.matchAll(/href="\/p\/([^"]+)\/"/g)) homeBest.push([c, id]);
    if (!homeBest.length) fail(r, 'no best-3 products in the tiles');
  } else if (type === 'products') {
    // /products/ (DECISIONS 95): market switch; type tabs (N_TABS, counts, one current); sort links (5 + reverse, one
    // current); the sentence that states type, market and order; static rows that link product pages.
    hasProducts = true;
    checkFigures(r, html, { perT: false });
    const tabs = html.match(/<nav id="tabs"[\s\S]*?<\/nav>/)?.[0] ?? '';
    const nt = (tabs.match(/<a /g) || []).length, ct = (tabs.match(/aria-current="page"/g) || []).length;
    if (nt !== N_TABS || ct !== 1 || (tabs.match(/<span>[\d,]+<\/span>/g) || []).length !== nt) fail(r, `type tabs: ${nt} tabs, ${ct} current (expected ${N_TABS} with counts, 1 current)`);
    const so = html.match(/<p class="mklinks" id="sorts">[\s\S]*?<\/p>/)?.[0] ?? '';
    if ((so.match(/data-s=/g) || []).length !== 5 || (so.match(/aria-current="page"/g) || []).length !== 1 || !/id="rev"/.test(so)) fail(r, 'sort links: expected 5, one current, and a reverse link');
    const say = text(html.match(/<p id="say"[\s\S]*?<\/p>/)?.[0] ?? '');
    for (const m of ['Cardmarket', 'TCGplayer']) if (!new RegExp(`Booster packs on ${m}, best return first, every card counts \\(bulk threshold 0\\): [\\d,]+ ranked by return`).test(say)) fail(r, `sentence does not state type, market (${m}), threshold and order`);
    const more = html.match(/<button id="more"[^>]*>([^<]*)</);
    if (!more || !/\shidden/.test(more[0]) || /Show (0|-\d+) more/.test(more[1])) fail(r, '"Show N more" button: must start hidden and never say 0');
    if (!/href="\/methodology\/#rankings"/.test(html)) fail(r, 'no link to /methodology/#rankings');
    for (const [, id] of html.matchAll(/<td><a href="(\/p\/[^"]+\/)"/g)) productsLinked.add(id);
    if (productsLinked.size === 0) fail(r, 'no product rows');
  } else if (type === 'product') {
    productRoutes.push(r);
    const figs = /class="panel mk/.test(html);
    // Upcoming (DECISIONS 121): the banner; no rank, chart, chances or shop link; every value "at least" with the pill.
    const upbox = /<div class="upbox"/.test(html), listedPage = upbox && /Contents not published yet/.test(html);
    if (figs) checkFigures(r, html, { panels: true, perT: !upbox });
    else if (!/Not available yet/.test(html) && !listedPage) fail(r, 'no market panels and no "Not available yet" reason');
    if (upbox) {
      if (!/Not on sale yet: release \d+ \w+ \d{4}/.test(html)) fail(r, 'upcoming page without its release banner');
      if (/Value over time|worth more than|See on |class="big"|class="note rkl/.test(html)) fail(r, 'upcoming page shows a chart, chance, rank, shop link or plain return');
      const says = (html.match(/Cards inside: at least /g) || []).length, pills = (html.match(/Cards inside: at least <strong>[^<]*<\/strong><span class=est>Estimate<\/span>/g) || []).length;
      if (says !== pills || (figs && !says)) fail(r, `upcoming values: ${says} "at least" figures, ${pills} with the Estimate pill`);
    }
    // Rank line (DECISIONS 86, 101): on a page with figures, one per market (.e/.u) or per market and threshold
    // (.e0 … .u5); one plain line otherwise; each links to its type's list on /products/.
    const rl = [...html.matchAll(/<p class="note rkl( ([eu])(\d?))?">([\s\S]*?)<\/p>/g)];
    if (upbox) { if (rl.length) fail(r, 'upcoming product with a rank line'); }
    else if (figs) {
      for (const c of ['e', 'u']) {
        const mine = rl.filter((x) => x[2] === c);
        if (!(mine.length === 1 && mine[0][3] === '' || mine.length === 4 && BULK.every((t) => mine.some((x) => x[3] === t)))) fail(r, `rank line for "${c}": ${mine.length} found (1 or one per threshold)`);
      }
    } else if (rl.length !== 1) fail(r, `rank line: ${rl.length} found`);
    for (const x of rl) if (!/href="\/products\/\?type=(packs|boxes|bundles|decks|collections)(&amp;mkt=usd)?"/.test(x[4])) fail(r, 'rank line without a link to its type on /products/');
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
    // Sealed price not used (DECISIONS 105): an amber box per such market at the top, before the market panels.
    let pd = null;
    try { pd = df ? JSON.parse(readFileSync(join(DIST, ...decodeURI(df[1]).split('/').filter(Boolean)), 'utf8')) : null; } catch {}
    if (pd && pd.status === 'ok') for (const [k, m] of Object.entries(pd.markets ?? {})) {
      const want = m && m.shown !== false && !(m.pack_price?.value > 0) && m.pack_price_not_used?.value > 0;
      const at = html.indexOf(`<div class="nubox mk mk-${k}"`);
      if (want && (at < 0 || at > html.indexOf('class="panel mk'))) fail(r, `${k}: sealed price not used but no warning box above the figures`);
      if (!want && at >= 0) fail(r, `${k}: warning box without a price not used`);
    }
  } else if (type === 'set' || type === 'sld') {
    // A set whose figures read the same at every threshold (or are all held back) has no per-threshold classes;
    // at least one set page must have them.
    if (!/This set is not released yet/.test(html)) checkFigures(r, html, { perT: false }); // a set of listed products has no figures
    if (/class="?[eu][0125][\s">]/.test(html)) nSetPerT++;
    if (!/Order: /.test(text(html))) fail(r, 'list does not name its order ("Order: …")');
    if (canon) fail(r, `set page with rel=canonical to ${canon}`);
  }
  // Upcoming rows (DECISIONS 121): "–" or "≥ value" with the Estimate pill, never a return or a bar.
  if (html.includes('Upcoming · '))
    for (const [row] of html.matchAll(/<tr>[\s\S]*?<\/tr>/g)) {
      if (!row.includes('Upcoming · ')) continue;
      if (!(/<td>–<td>/.test(row) || (row.includes('<span class=est>Estimate</span>') && row.includes('aria-hidden=true>≥ '))) || /\d%|<s>|style=--v/.test(row)) { fail(r, `upcoming row without "≥ value" and the Estimate pill, or with a return: ${text(row).trim().slice(0, 80)}`); break; }
    }
  if (r === '/') {
    const soon = html.match(/<section class="soon"[\s\S]*?<\/section>/)?.[0] ?? '';
    if (soon && (!/href="\/products\/\?type=upcoming"/.test(soon) || (soon.match(/<li>/g) || []).length > 6)) fail(r, '"Coming soon": more than 6 rows or no link to the Upcoming tab');
    for (const [, id] of soon.matchAll(/href="\/p\/([^"]+)\/"/g)) soonIds.push(id);
  }
  const nav = html.match(/<nav>([\s\S]*?)<\/nav>/)?.[1] ?? '';
  if ([...nav.matchAll(/href="([^"]+)"/g)].map((m) => m[1]).join(' ') !== '/products/ /methodology/') fail(r, 'header nav is not Products, Methodology');
  if (!/<footer[\s\S]*href="\/status\/"/.test(html)) fail(r, 'no link to /status/ in the footer');
  if (type === 'home' && !/<header[\s\S]*?<\/header>/.test(html)) fail(r, 'no <header>');
  // Every badge for no number (DECISIONS 105, 117): amber "⚠ Price not used: label" with a link to #price-sanity; grey
  // (class g) "No price" or "Not shown: reason"; each with its ⓘ, one tip and a methodology link.
  for (const [b] of html.matchAll(/<details class="[^"]*\bnub\b[\s\S]*?<\/details>/g)) {
    const amber = !/^<details class="[^"]*\bg\b/.test(b);
    if (amber) nBadges++;
    const ok = /<span aria-hidden=true> ⓘ<\/span><\/summary><div class=tip role=note>\S[^<]*[\s\S]*href="\/methodology\/#[\w-]+"/.test(b)
      && (amber ? /<summary>⚠ Price not used: [A-Za-z]/.test(b) && b.includes('href="/methodology/#price-sanity"') && /role=note>Sealed price not used\. \S/.test(b)
        : /<summary>(No price|Not shown: \S[^<]*|Upcoming · \d+ \w+)<span/.test(b));
    if (!ok) { fail(r, 'badge without its words, ⓘ, reason or methodology link: ' + b.slice(0, 160)); break; }
  }
}

// ---- 3. Cross-page checks. ---------------------------------------------------------------------------------------
if (!hasHome) fail('/', 'home page missing');
if (!hasProducts) fail('/products/', 'products list missing');
if (nSetPerT === 0) fail('/s/', 'no set page has figures per bulk threshold');
for (const p of productsLinked) if (!productRoutes.includes(p)) fail('/products/', `row links ${p}: no such product page`);
// v0.8 (DECISIONS 100): /sets/ and /rank/ are gone; their URLs redirect (public/_redirects). Every redirect target
// without a placeholder is a page here, and the removed lists stay removed.
for (const r of ['/sets/', '/rank/']) if (known.has(r) || known.has(r + 'index.html')) fail(r, 'removed list is back');
if (known.has('/_redirects')) {
  const lines = readFileSync(join(DIST, '_redirects'), 'utf8').split('\n').filter((l) => l.trim() && !l.startsWith('#'));
  const from = new Set();
  for (const l of lines) {
    const [src, dst, code, ...x] = l.trim().split(/\s+/);
    if (!dst || code !== '301' || x.length) { fail('/_redirects', `malformed line "${l}"`); continue; }
    from.add(src);
    const path = dst.replace(/\?.*$/, '');
    if (!dst.includes(':') && !known.has(path)) fail('/_redirects', `${src} -> ${dst}: no such page`);
  }
  for (const s of ['/sets/', '/sets/value-usd/', '/rank/*', '/rank/packs-eur/*', '/s/:code/return-eur/']) if (![...from].some((f) => f === s || (f.endsWith('*') && s.startsWith(f.slice(0, -1))))) fail('/_redirects', `no redirect for ${s}`);
} else fail('/_redirects', 'missing');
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
  if (jsSizes.get(f) > MAX_EXT_JS) fail(f, `${(jsSizes.get(f) / KB).toFixed(1)} KB > ${MAX_EXT_JS / KB} KB`);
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
      if (typeof name !== 'string' || !L.sets[set] || !(g >= 0 && g < 5) || (row.length !== 8 && row.length !== 9)) fail('/data/list.json', `${id}: malformed row`);
      if (row[8]) { upIds.add(id); if (!/^\d{4}-\d\d-\d\d$/.test(row[8]) || m.slice(0, 2).some((c) => Array.isArray(c) && (c[1] !== null || c[2] !== null))) fail('/data/list.json', `${id}: upcoming row with a date not YYYY-MM-DD, a sealed price or a return`); }
      // Market cell (DECISIONS 100): [value (cents), price, return, value at bulk 1, 2, 5 (4 dp)], each ≤ the one before.
      // Sealed price: a number > 0, null (none) or the code of a rule that set it aside (then no return; DECISIONS 105).
      m.slice(0, 2).forEach((c, i) => {
        if (!Array.isArray(c)) return;
        if (typeof c[1] === 'string') { nuCells.set(`${'eu'[i]} ${id}`, c[1]); if (!NU_CODES.includes(c[1]) || c[2] !== null) fail('/data/list.json', `${id}: unknown price-not-used code ${c[1]} or a return with it`); }
        else if (!(c[1] === null || c[1] > 0)) fail('/data/list.json', `${id}: sealed price ${c[1]}`);
      });
      // A market not shown is 0 (absent) or the code of its reason; a price not used adds its price and return (8 long).
      for (const c of m.slice(0, 2)) if (c !== 0 && typeof c !== 'string' && !(Array.isArray(c) && (c.length === 6 || c.length === 8 && typeof c[1] === 'string' && c[6] > 0) && typeof c[0] === 'number' && c.slice(3, 6).every((v, i) => v === null || (typeof v === 'number' && v <= (i ? c[2 + i] ?? Infinity : c[0] + 0.005) + 1e-3)))) fail('/data/list.json', `${id}: malformed market cell`);
    }
    for (const p of productRoutes) if (!ids.has(p)) { fail('/data/list.json', `no row for ${p}`); break; }
    if (nuCells.size && !nBadges) fail("/", "prices not used in list.json but no warning badge on any page");
    for (const [, id] of homeBest) if (upIds.has(id)) fail('/', `best-3 tile lists upcoming product ${id}`);
    for (const id of soonIds) if (!upIds.has(id)) fail('/', `"Coming soon" lists ${id}, which is not upcoming`);
    for (const [c, id] of homeBest) if (nuCells.has(`${c} ${id}`)) fail('/', `best-3 tile lists ${id}, whose ${c === 'e' ? 'Cardmarket' : 'TCGplayer'} price is not used`);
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
for (const [t, s] of byType) if (s.max > 2 * (BASELINE[t] ?? BASELINE.other)) fail(s.maxRoute, `${t} page ${(s.max / KB).toFixed(1)} KB > 2x its baseline ${(BASELINE[t] ?? BASELINE.other) / KB} KB`);
const biggest = [...byType]
  .map(([t, s]) => `${t} ${s.n}p max ${(s.max / KB).toFixed(1)} KB (${s.maxRoute})`)
  .join(' · ');
const ext = [...jsSizes].map(([f, b]) => `${f} ${(b / KB).toFixed(1)} KB`).join(', ');
const summary = `${nPages} pages (${nComp} composition blocks), ${nFiles} files, ${(distBytes / 1e6).toFixed(0)} MB${searchSize >= 0 ? `, search.txt ${(searchSize / KB).toFixed(0)} KB` : ''}${listSize >= 0 ? `, list.json ${(listSize / KB).toFixed(0)} KB` : ''}${ext ? `, ${ext}` : ''}; ${biggest}; ${secs} s, peak ${rss} MB`;
for (const w of warns) console.warn(`check: WARN ${w}`);
if (nErr) {
  console.error(`check: ${nErr} problem(s)\n  ` + errors.join('\n  ') + (nErr > errors.length ? `\n  … ${nErr - errors.length} more` : '') + `\n  (${summary})`);
  process.exit(1);
}
console.log(`check: OK (${summary})`);
