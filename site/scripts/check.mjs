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
import { BASELINE, DIST, KB, LEGAL, MAX_INDEX, MAX_DATA_FILE, R, T0, TIP_NO_LINK_OK, checkSetting, fail, idsOf, text, typeOf } from './check-lib.mjs';
import { SITE } from '../src/lib/links.js';
import { checkPage } from './check-pages.mjs';
import { checkGlobal } from './check-global.mjs';

// What the pass collects, shared with the per type and cross-page checks.
const S = {
  known: new Set(), // every path a link may point to: files as written, pages as routes
  htmlFiles: [], fontFiles: [], rasterFiles: [], jsFiles: [], bigData: [], jsSizes: new Map(),
  nFiles: 0, distBytes: 0, searchSize: -1, listSize: -1,
  byType: new Map(), // type -> { n, bytes, max, maxRoute }
  pending: new Map(), // target route -> Map of fragments to verify after the pass
  linkedProducts: new Set(), // product routes linked from a set page
  productRoutes: [], nComp: 0, hasHome: false, hasProducts: false, nSetPerT: 0,
  soonIds: [], upIds: new Set(), homeBest: [], homeCounts: [], homePacks: {}, nuCells: new Map(), nBadges: 0, productsLinked: new Set(),
};

const walk = (dir, relDir) => {
  const d = opendirSync(dir);
  let e;
  while ((e = d.readSync())) {
    const abs = join(dir, e.name), rel = relDir + '/' + e.name;
    if (e.isDirectory()) { walk(abs, rel); continue; }
    S.nFiles++;
    const size = statSync(abs).size;
    S.distBytes += size;
    S.known.add(rel);
    if (e.name.endsWith('.html')) {
      S.htmlFiles.push([abs, rel]);
      S.known.add(rel.replace(/index\.html$/, '').replace(/\.html$/, ''));
    }
    if (/\.(woff2?|ttf|otf|eot)$/i.test(e.name)) S.fontFiles.push([rel, size]);
    if (/\.(png|jpe?g|gif|webp|avif|bmp|ico)$/i.test(e.name) && !/favicon/i.test(rel)) S.rasterFiles.push(rel);
    if (/\.js$/.test(e.name)) { S.jsFiles.push(rel); S.jsSizes.set(rel, size); }
    if (rel === '/data/list.json') S.listSize = size;
    if (rel.startsWith('/data/') && size > (rel === '/data/index.json' ? MAX_INDEX : MAX_DATA_FILE)) S.bigData.push([rel, size]);
    if (rel === '/data/search.txt') S.searchSize = size;
  }
  d.closeSync();
};
try { statSync(DIST); walk(DIST.replace(/[\\/]$/, ''), ''); } catch { console.error(`check: ${DIST} not found, run "npm run build" first`); process.exit(1); }
const routeOf = (rel) => rel.replace(/index\.html$/, '').replace(/\.html$/, '');

// ---- 2. One pass over the pages, one page in memory at a time. -------------------------------------------------
for (const [abs, rel] of S.htmlFiles) {
  const r = routeOf(rel);
  const raw = readFileSync(abs, 'utf8');
  const html = raw.includes('<!--') ? raw.replace(/<!--[\s\S]*?-->/g, '') : raw;
  const type = typeOf(r);
  const size = Buffer.byteLength(raw);
  const st = S.byType.get(type) ?? { n: 0, bytes: 0, max: 0, maxRoute: '' };
  S.byType.set(type, st);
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
    if (path && !S.known.has(path)) { fail(r, `broken internal link ${href}`); continue; }
    if (listPage && /^\/p\/[^/]+\/$/.test(path)) S.linkedProducts.add(path);
    if (frag === undefined || frag === '') continue;
    const f = decodeURIComponent(frag);
    if (target === r) { if (!idSet.has(f)) fail(r, `broken anchor ${href} (no id="${frag}" on ${target})`); }
    else { let s = S.pending.get(target); if (!s) S.pending.set(target, (s = new Map())); if (!s.has(f)) s.set(f, r); }
  }

  // Methodology links anywhere in the page must land on an id too.
  for (const [, f] of html.matchAll(/\/methodology\/#([\w-]+)/g)) { let s = S.pending.get('/methodology/'); if (!s) S.pending.set('/methodology/', (s = new Map())); if (!s.has(f)) s.set(f, r); }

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
  // exists, deferred (or a module, which is), with an empty body; no inline event handlers / javascript: URLs.
  const scripts = html.includes('<script') ? [...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/g)] : [];
  for (const s of scripts) {
    const src = (s[1].match(/\ssrc="([^"]*)"/) || [])[1];
    if (src === undefined) continue;
    if (!/^\/[^/]/.test(src)) fail(r, `<script src="${src}"> is not a same-origin path`);
    else if (!/\sdefer\b|\stype="module"/.test(s[1]) || s[2].trim()) fail(r, `<script src="${src}"> must be deferred and empty`);
    else if (!S.known.has(src)) fail(r, `<script src="${src}">: no such file`);
  }
  if ((type === 'products' || type === 'upcoming') && !scripts.some((s) => /\ssrc="\/_astro\/[^"]+\.js"/.test(s[1]))) fail(r, "missing the list's script file (src/scripts/list.ts)");
  if (/\son[a-z]+="/i.test(scripts.length ? html.replace(/<script[\s\S]*?<\/script>/g, '') : html)) fail(r, 'inline event handler attribute (counts as JS)');
  if (/href="javascript:/i.test(html)) fail(r, 'javascript: URL');

  // No third-party requests: external src/srcset/poster, <link> to another origin (except plain navigation), CSS url()/@import.
  for (const [, v] of html.matchAll(/\s(?:src|srcset|poster|data)="([^"]+)"/g)) if (/(^|\s|,)(https?:)?\/\//.test(v)) fail(r, `external resource ${v}`);
  for (const [tag] of html.matchAll(/<link\b[^>]*>/g)) {
    const href = (tag.match(/href="([^"]+)"/) || [])[1] || '';
    if (/^(https?:)?\/\//.test(href) && !(/rel="canonical"/.test(tag) && href.startsWith(`${SITE}/`))) fail(r, `external <link> ${href}`);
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
  const canon = html.split(`<link rel="canonical" href="${SITE}`)[1]?.split('"')[0];
  if (!r.startsWith('/404') && canon !== r) fail(r, `rel=canonical is ${canon}, not the page itself`);
  const og = (k) => html.split(`<meta property="og:${k}" content="`)[1]?.split('"')[0];
  if (!og('title') || !og('description') || og('image') !== `${SITE}/og.png` || !S.known.has('/og.png')) fail(r, 'link preview: no title, description or image');
  checkPage(S, r, html, type);
}

checkGlobal(S);

// ---- 4. Report. ---------------------------------------------------------------------------------------------------
const secs = ((Date.now() - T0) / 1000).toFixed(1);
const rss = Math.round(process.resourceUsage().maxRSS / 1024);
const nPages = S.htmlFiles.length;
for (const [t, s] of S.byType) if (s.max > 2 * (BASELINE[t] ?? BASELINE.other)) fail(s.maxRoute, `${t} page ${(s.max / KB).toFixed(1)} KB > 2x its baseline ${(BASELINE[t] ?? BASELINE.other) / KB} KB`);
const biggest = [...S.byType]
  .map(([t, s]) => `${t} ${s.n}p max ${(s.max / KB).toFixed(1)} KB (${s.maxRoute})`)
  .join(' · ');
const ext = [...S.jsSizes].map(([f, b]) => `${f} ${(b / KB).toFixed(1)} KB`).join(', ');
const summary = `${nPages} pages (${S.nComp} composition blocks), ${S.nFiles} files, ${(S.distBytes / 1e6).toFixed(0)} MB${S.searchSize >= 0 ? `, search.txt ${(S.searchSize / KB).toFixed(0)} KB` : ''}${S.listSize >= 0 ? `, list.json ${(S.listSize / KB).toFixed(0)} KB` : ''}${ext ? `, ${ext}` : ''}; ${biggest}; ${secs} s, peak ${rss} MB`;
for (const w of R.warns) console.warn(`check: WARN ${w}`);
if (R.nErr) {
  console.error(`check: ${R.nErr} problem(s)\n  ` + R.errors.join('\n  ') + (R.nErr > R.errors.length ? `\n  … ${R.nErr - R.errors.length} more` : '') + `\n  (${summary})`);
  process.exit(1);
}
console.log(`check: OK (${summary})`);