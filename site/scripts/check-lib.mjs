// Shared by the check scripts: limits, the failure list, and the checks of the site-wide setting and figures.
import { fileURLToPath } from 'node:url';

export const T0 = Date.now();
export const DIST = process.env.MTGEV_DIST ?? fileURLToPath(new URL('../dist/', import.meta.url)); // the fixture test checks its own build
export const KB = 1000;
export const MiB = 1024 * 1024;
// ---- Size guard (DECISIONS 92, 103): no per-type budgets; a page type fails only when its largest page is more than
// twice its baseline below (uncompressed bytes, measured on full data at the v0.8 build, 2026-12-11). Re-measure and
// update a baseline when a page grows on purpose.
export const BASELINE = {
  home: 53 * KB, products: 62 * KB, upcoming: 62 * KB, methodology: 27 * KB, status: 39 * KB, notfound: 16 * KB,
  product: 125 * KB, set: 41 * KB, sld: 144 * KB, other: 16 * KB,
};
// External scripts (DECISIONS 92, 103): any same-origin file, deferred, with an empty body.
export const MAX_EXT_JS = 16 * KB; // per file (sanity: the list's script is ~11 KB)
export const MAX_LIST = 1 * MiB; // /data/list.json
export const FONT_BUDGET = 35 * 1024; // one woff2, bytes
export const MAX_FILES = 18000, WARN_FILES = 16000; // Cloudflare Pages free plan: 20,000
export const MAX_DIST = 650 * 1e6, WARN_DIST = 600 * 1e6;   // own guard; Cloudflare caps files (20,000) and file size, not the total
export const MAX_DATA_FILE = 2 * MiB; // any file under /data/
export const MAX_INDEX = 4 * MiB; // /data/index.json: ≤ 1 KB per product (docs/product-schema.md); 2.05 MiB on 2026-12-11
export const MAX_SEARCH = 400 * KB; // /data/search.txt
// Footer legal text that must survive any redesign (whitespace-insensitive).
export const LEGAL = [
  'No ads, no affiliate links, no sponsorship.',
  'MTGJSON',
  'mtg-ev is unofficial Fan Content permitted under the Fan Content Policy. Not approved/endorsed by Wizards.',
  'Portions of the materials used are property of Wizards of the Coast. ©Wizards of the Coast LLC.',
  'mtg-ev is not affiliated with, sponsored or endorsed by Wizards of the Coast, Cardmarket, TCGplayer or MTGJSON.',
  'Figures are estimates for information only, not financial advice.',
];
export const TIP_NO_LINK_OK = ['data built']; // ⓘ tips allowed without a "How it's calculated" link (by label)

export const typeOf = (r) => {
  if (r === '/') return 'home';
  if (r === '/products/') return 'products';
  if (r === '/upcoming/') return 'upcoming';
  if (r === '/methodology/') return 'methodology';
  if (r === '/status/') return 'status';
  if (r === '/404') return 'notfound';
  if (/^\/p\/[^/]+\/$/.test(r)) return 'product';
  if (r === '/s/sld/' || r.startsWith('/s/sld/')) return 'sld';
  if (r.startsWith('/s/')) return 'set';
  return 'other';
};

const errors = [];
export const R = { nErr: 0, errors: [], warns: [] };
export const fail = (where, msg) => { R.nErr++; if (R.errors.length < 60 && !R.errors.includes(`${where}: ${msg}`)) R.errors.push(`${where}: ${msg}`); };
export const SHORT = { cardmarket: 'e', tcgplayer: 'u' }; // two-market row classes (src/lib/sets.ts)
export const RANK_GROUPS = ['packs', 'boxes', 'bundles', 'decks', 'collections'];
export const text = (h) => h.replace(/<[^>]+>/g, ' ').replace(/&amp;/g, '&').replace(/&#39;|&apos;/g, "'").replace(/\s+/g, ' ');
export const idsOf = (html) => [...html.matchAll(/\sid="([^"]+)"/g)].map((m) => m[1]);

// The site-wide setting (DECISIONS 99, 100): on every page, the header holds the market radios (2) and the bulk
// radios (4), exactly one checked each, the stored-setting script, and the CSS rules that show one market and one
// threshold. Pages with figures carry them per market (panels .mk-<k> or short classes .e/.u) and per threshold
// (.bk-<t> in panels, .e<t>/.u<t> in rows and lines).
export const BULK = ['0', '1', '2', '5'];
export const checkSetting = (r, h) => {
  const head = h.match(/<header[\s\S]*?<\/header>/)?.[0] ?? '';
  const radios = (name) => [...head.matchAll(new RegExp(`<input[^>]*name="${name}"[^>]*>`, 'g'))].map((m) => m[0]);
  const mk = radios('market'), bk = radios('bulk');
  if (mk.map((x) => (x.match(/id="([^"]+)"/) || [])[1]).join() !== 'mk-cardmarket,mk-tcgplayer') fail(r, 'header: market radios are not Cardmarket, TCGplayer');
  if (bk.map((x) => (x.match(/id="([^"]+)"/) || [])[1]).join() !== BULK.map((t) => `bulk-${t}`).join()) fail(r, 'header: bulk radios are not 0, 1, 2, 5');
  if (mk.filter((x) => /\schecked/.test(x)).length !== 1 || bk.filter((x) => /\schecked/.test(x)).length !== 1) fail(r, 'header: expected exactly one checked radio per switch');
  if (!/<input[^>]*id="mk-cardmarket"[^>]*checked/.test(head) || !/<input[^>]*id="bulk-0"[^>]*checked/.test(head)) fail(r, 'header: defaults are not Cardmarket and 0');
  if (!/href="\/methodology\/#maths"/.test(head)) fail(r, 'header: bulk threshold without its ⓘ to #maths');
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
export const checkFigures = (r, h, { panels = false, perT = true } = {}) => {
  for (const k of ['cardmarket', 'tcgplayer']) {
    if (panels && !new RegExp(`class="panel mk mk-${k}\\b`).test(h)) fail(r, `missing market panel for "${k}"`);
    if (!panels && !new RegExp(`class="?(st )?${SHORT[k]}\\d?[\\s">]`).test(h)) fail(r, `no figures for market "${k}" (class "${SHORT[k]}")`);
  }
  if (perT) for (const t of BULK) if (!new RegExp(panels ? `class="[^"]*\\bbk-${t}\\b` : `class="?[eu]${t}[\\s">]`).test(h)) fail(r, `no figures for bulk threshold ${t}`);
};

// A product panel's figures follow the bulk threshold (DECISIONS 128): foil value, the top 10 cards' share and the slots'
// Cards and Avg card, read as the page shows them at each threshold, against the product file.
const atBulk = (h, t) => text(h.replace(/<(span|div) class="bk((?: bk-\d)+)">([\s\S]*?)<\/\1>/g, (_, tag, cls, x) => (cls.split(' ').includes(`bk-${t}`) ? x : ''))).trim();
const usd = (v, cur) => new Intl.NumberFormat('en-US', { style: 'currency', currency: cur }).format(v);
export const checkPanelFigures = (r, h, markets) => {
  for (const [k, m] of Object.entries(markets)) {
    if (!m?.shown) continue;
    const panel = h.slice(h.lastIndexOf(`<section class="panel mk mk-${k}"`)).split('</section>')[0];
    const dd = (label) => panel.slice(panel.indexOf(`<dt>${label}`)).match(/<dd>([\s\S]*?)<\/dd>/)?.[1].replace(/<br>[\s\S]*/, '') ?? '';
    const slots = panel.match(/<table class="slots">[\s\S]*?<tbody>([\s\S]*?)<\/tbody>/)?.[1] ?? '';
    const cols = (t) => [...slots.matchAll(/<tr>([\s\S]*?)<\/tr>/g)].map(([, x]) => [...x.matchAll(/<td[^>]*>([\s\S]*?)<\/td>/g)].slice(1, 3).map((c) => atBulk(c[1], t)).join(' ')).join('|');
    for (const t of BULK) {
      const foil = m.foil_by?.[t] ?? (t === '0' ? m.foil_value : null), value = m.sellable_by[t];
      const top = m.top.filter((x) => x.price >= Number(t) - 1e-9).reduce((a, x) => a + x.contribution, 0);
      if (atBulk(dd('Foil value'), t) !== (foil == null ? '–' : usd(foil, m.currency))) fail(r, `${k}: foil value at bulk ${t} reads "${atBulk(dd('Foil value'), t)}"`);
      if (atBulk(dd('Value in the top 10 cards'), t) !== (value > 0 ? `${((top / value) * 100).toFixed(1)}%` : '–')) fail(r, `${k}: top-10 weight at bulk ${t} reads "${atBulk(dd('Value in the top 10 cards'), t)}"`);
      if (t !== '0' && m.slots.every((s) => s.cards_by) && m.slots.some((s) => Math.abs(s.cards_by[t] - s.cards_by[0]) > 0.1) && cols(t) === cols('0')) fail(r, `${k}: the slots' cards at bulk ${t} are those of 0`);
    }
  }
};
// Set pages: within a type group, priced products first, then a price not used, no price, not shown (DECISIONS 83).
export const checkSetOrder = (r, h) => {
  for (const g of h.split(/<tbody|<tr class="sub"/).slice(1)) {
    const kinds = [...g.matchAll(/<tr><td>[\s\S]*?<\/tr>/g)].map(([x]) => (x.includes('<summary>Not shown') ? 3 : x.includes('⚠ Price not used') ? 1 : x.includes('<summary>No price') ? 2 : 0));
    if (kinds.some((x, i) => i && x < kinds[i - 1])) fail(r, 'products without a number are mixed with priced ones');
  }
};
