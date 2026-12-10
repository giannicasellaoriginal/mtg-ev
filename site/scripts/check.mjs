#!/usr/bin/env node
// Post-build guard for site/dist: links, trust features, hard budgets. Zero dependencies.
// Run: npm run build && npm run check   (exit code 1 on any failure)
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const DIST = fileURLToPath(new URL('../dist/', import.meta.url));
const KB = 1000;
// Uncompressed HTML budgets per page (bytes). Home is the PM's hard budget; the others leave ~10-25% headroom.
// /products/ grows by ~1 KB per product; 60 KB holds ~45 products, past that it must be split (by set or type).
// /status/ grows by ~0.25 KB per held-back product: 24 KB with 16 (2026-12-10); 50 KB holds ~120.
const HTML_BUDGET = { '/': 110 * KB, '/cards/': 215 * KB, '/methodology/': 70 * KB, '/products/': 60 * KB, '/status/': 50 * KB };
const HTML_BUDGET_DEFAULT = 30 * KB;
const PRODUCT_BUDGET = 110 * KB; // every /p/<id>/ page: same hard budget as home
const budgetOf = (r) => HTML_BUDGET[r] ?? (/^\/p\/[^/]+\/$/.test(r) ? PRODUCT_BUDGET : HTML_BUDGET_DEFAULT);
const JS_BUDGET = 1024; // total inline JS per page, bytes
const FONT_BUDGET = 35 * 1024; // one woff2, bytes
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

const errors = [];
const fail = (where, msg) => errors.push(`${where}: ${msg}`);

const walk = (d) => readdirSync(d).flatMap((f) => (statSync(join(d, f)).isDirectory() ? walk(join(d, f)) : [join(d, f)]));
let files;
try { files = walk(DIST); } catch { console.error(`check: ${DIST} not found, run "npm run build" first`); process.exit(1); }
const rel = (f) => '/' + relative(DIST, f).split(sep).join('/');
const route = (f) => rel(f).replace(/index\.html$/, '').replace(/\.html$/, '');

const pages = new Map(); // route -> { html (comments stripped), raw, ids }
for (const f of files.filter((f) => f.endsWith('.html'))) {
  const raw = readFileSync(f, 'utf8');
  const html = raw.replace(/<!--[\s\S]*?-->/g, '');
  const ids = [...html.matchAll(/\sid="([^"]+)"/g)].map((m) => m[1]);
  pages.set(route(f), { html, raw, ids: new Set(ids), idList: ids });
}
const text = (h) => h.replace(/<[^>]+>/g, ' ').replace(/&amp;/g, '&').replace(/&#39;|&apos;/g, "'").replace(/\s+/g, ' ');

for (const [r, p] of pages) {
  const { html } = p;
  // Duplicate ids break anchors, aria-describedby and the radio switches.
  const seen = new Set();
  for (const id of p.idList) { if (seen.has(id)) fail(r, `duplicate id="${id}"`); seen.add(id); }

  // Links: in-page #x and internal /path/#x must resolve to an id on the target page.
  for (const [, href] of html.matchAll(/\shref="([^"]*)"/g)) {
    if (/^(https?:)?\/\//.test(href) || /^(mailto|tel):/.test(href)) continue;
    const [path, frag] = href.split('#');
    const target = path === '' ? r : path;
    if (path && !pages.has(target) && !files.some((f) => rel(f) === path)) fail(r, `broken internal link ${href}`);
    if (frag !== undefined && pages.has(target) && !pages.get(target).ids.has(decodeURIComponent(frag)))
      fail(r, `broken anchor ${href} (no id="${frag}" on ${target})`);
  }

  // A block element inside <p> makes the parser close the <p> early: tips and layout silently break.
  for (const [para] of html.matchAll(/<p\b[^>]*>[\s\S]*?<\/p>/g))
    if (/<(details|div|ul|ol|table|section|fieldset|figure|h[1-6]|p)\b/.test(para.slice(2)))
      fail(r, `block element inside <p>: "${text(para).trim().slice(0, 60)}…"`);

  // Every ⓘ tip explains itself with a methodology link, except the allow-listed ones.
  for (const [tip] of html.matchAll(/<details class="info"[\s\S]*?<\/details>/g)) {
    const label = (tip.match(/aria-label="What is “([^”]*)”\?"/) || [])[1] ?? '?';
    if (TIP_NO_LINK_OK.includes(label)) continue;
    if (!/<a class="more" href="\/methodology\/#[^"]+"/.test(tip)) fail(r, `ⓘ tip "${label}" has no "How it's calculated" link`);
  }

  // HTML budget.
  const size = Buffer.byteLength(p.raw);
  const budget = budgetOf(r);
  if (size > budget) fail(r, `HTML ${(size / KB).toFixed(1)} KB > budget ${budget / KB} KB`);

  // JavaScript: at most one inline <script>, ≤ 1 KB, no src, no inline event handlers / javascript: URLs.
  const scripts = [...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/g)];
  if (scripts.length > 1) fail(r, `${scripts.length} <script> elements (max 1)`);
  const js = scripts.reduce((t, s) => t + Buffer.byteLength(s[2].trim()), 0);
  if (js > JS_BUDGET) fail(r, `inline JS ${js} B > ${JS_BUDGET} B`);
  for (const s of scripts) if (/\ssrc=/.test(s[1])) fail(r, 'external <script src>');
  if (/\son[a-z]+="/i.test(html.replace(/<script[\s\S]*?<\/script>/g, ''))) fail(r, 'inline event handler attribute (counts as JS)');
  if (/href="javascript:/i.test(html)) fail(r, 'javascript: URL');

  // No third-party requests: external src/srcset/poster, <link> to another origin (except plain navigation), CSS url()/@import.
  for (const [, v] of html.matchAll(/\s(?:src|srcset|poster|data)="([^"]+)"/g)) if (/(^|\s|,)(https?:)?\/\//.test(v)) fail(r, `external resource ${v}`);
  for (const [tag] of html.matchAll(/<link\b[^>]*>/g)) {
    const href = (tag.match(/href="([^"]+)"/) || [])[1] || '';
    if (/^(https?:)?\/\//.test(href)) fail(r, `external <link> ${href}`);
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
  const foot = (html.match(/<footer[\s\S]*?<\/footer>/) || [''])[0];
  if (!foot) fail(r, 'no <footer>');
  else { const t = text(foot); for (const s of LEGAL) if (!t.includes(s)) fail(r, `footer legal text missing: "${s.slice(0, 50)}…"`); }

  // Trust: every page links to the methodology.
  if (r !== '/methodology/' && !/href="\/methodology\/(#[^"]*)?"/.test(html)) fail(r, 'no link to /methodology/');
}

// Market panels and the CSS-only switches (one rule per radio, one panel per market, figures per threshold):
// on home and on every product page that shows figures (a quarantined product has no switches and no panels).
// The products index has the market switch only, with figures per market.
const checkSwitches = (r, { panels = true, bulk = true } = {}) => {
  const h = pages.get(r).html;
  const css = [...h.matchAll(/<style\b[^>]*>([\s\S]*?)<\/style>/g)].map((m) => m[1]).join('\n');
  const radios = (name) => [...h.matchAll(new RegExp(`<input[^>]*name="${name}"[^>]*>`, 'g'))].map((m) => (m[0].match(/id="([^"]+)"/) || [])[1]);
  const mk = radios('market');
  if (mk.length < 2) fail(r, `market switch: ${mk.length} radio(s), expected ≥ 2`);
  for (const id of mk) {
    const k = id.replace(/^mk-/, '');
    if (panels && !new RegExp(`class="panel mk mk-${k}\\b`).test(h)) fail(r, `missing market panel for "${k}"`);
    if (!panels && !new RegExp(`class="mk mk-${k}\\b`).test(h)) fail(r, `no figures for market "${k}"`);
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
if (!pages.has('/')) fail('/', 'home page missing');
else checkSwitches('/');
const productPages = [...pages.keys()].filter((r) => /^\/p\/[^/]+\/$/.test(r));
if (productPages.length === 0) fail('/p/', 'no product pages');
for (const r of productPages) {
  const h = pages.get(r).html;
  if (/name="market"/.test(h)) checkSwitches(r);
  else if (!/Not available yet/.test(h)) fail(r, 'no market switch and no "Not available yet" reason');
  if (!pages.get('/products/')?.html.includes(`href="${r}"`)) fail(r, 'not linked from /products/');
}
if (!pages.has('/products/')) fail('/products/', 'products index missing');
else {
  checkSwitches('/products/', { panels: false, bulk: false });
  if (!/<header[\s\S]*?href="\/products\/"[\s\S]*?<\/header>/.test(pages.get('/').html)) fail('/', 'header nav has no link to /products/');
}

// Assets: no raster images except a favicon, at most one woff2 font within budget.
const raster = files.filter((f) => /\.(png|jpe?g|gif|webp|avif|bmp|ico)$/i.test(f) && !/favicon/i.test(rel(f)));
for (const f of raster) fail(rel(f), 'raster image (only the favicon may be raster)');
const fonts = files.filter((f) => /\.(woff2?|ttf|otf|eot)$/i.test(f));
if (fonts.length > 1) fail('fonts', `${fonts.length} font files (max 1 woff2)`);
for (const f of fonts) {
  if (!f.endsWith('.woff2')) fail(rel(f), 'font must be woff2');
  if (statSync(f).size > FONT_BUDGET) fail(rel(f), `font ${statSync(f).size} B > ${FONT_BUDGET} B`);
}
for (const f of files.filter((f) => /\.js$/.test(f))) fail(rel(f), 'external JS file in dist');

const sizes = [...pages].map(([r, p]) => `${r} ${(Buffer.byteLength(p.raw) / KB).toFixed(1)} KB`).join(' · ');
if (errors.length) {
  console.error(`check: ${errors.length} problem(s)\n  ` + errors.join('\n  '));
  process.exit(1);
}
console.log(`check: OK (${pages.size} pages: ${sizes})`);
