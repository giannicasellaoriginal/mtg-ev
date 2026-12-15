// Fixture test, two cases in one build. DECISIONS 120: TCGplayer's price file states no date, so the market is hidden
// everywhere with that reason and no date is made up for it. DECISIONS 90, 117: a sealed price that was not used (DECISIONS 87) is shown with its reason, struck
// through with the return it would give, and ranked by that return in the /products/ list but not in the home tiles.
// Copies the pilot data to a temp dir, marks one pilot product's Cardmarket price as not used (the fields the data
// branch carries from its next daily run on), builds the site from it into a temp dir and checks the pages.
// Run by `npm run check` after check.mjs. The real data and dist/ are untouched.
import { cpSync, mkdtempSync, readFileSync, readdirSync, writeFileSync, rmSync, existsSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { spawnSync } from 'node:child_process';

const SITE = resolve(import.meta.dirname, '..');
const tmp = mkdtempSync(join(tmpdir(), 'mtgev-nu-'));
const data = join(tmp, 'out'), dist = join(tmp, 'dist');
cpSync(resolve(SITE, '../data/out'), data, { recursive: true });

const ID = '2x2-collector-booster-pack';
const pf = join(data, 'products', `${ID}.json`);
const p = JSON.parse(readFileSync(pf, 'utf-8'));
const pk = p.markets.cardmarket.pack_price;
const MSG = 'not used: the cards inside are worth 10 times the price or more';
p.markets.cardmarket.pack_price_not_used = { value: 5, measure: pk.measure, low: null, date: pk.date, source: pk.source, source_url: pk.source_url, code: 'price_far_below_value', message: MSG };
p.markets.cardmarket.pack_price = null;
writeFileSync(pf, JSON.stringify(p));
const ixf = join(data, 'index.json');
const ix = JSON.parse(readFileSync(ixf, 'utf-8'));
const UR = (ix.products.find((r) => r.id === ID).markets.cardmarket.value - 5) / 5;
const row = ix.products.find((r) => r.id === ID).markets.cardmarket;
Object.assign(row, { pack_price: null, return: null, share_worth_more: null, price_not_used: 'price_far_below_value', unused_price: 5, unused_return: UR });
// TCGplayer undated, as the pipeline writes it: null date, every product hidden there with no figure.
const UND = 'price_date_unknown', undate = (f, change) => { const d = JSON.parse(readFileSync(f, 'utf-8')); change(d); writeFileSync(f, JSON.stringify(d)); };
for (const r of ix.products) if (r.markets?.tcgplayer) r.markets.tcgplayer = { ...Object.fromEntries(Object.keys(r.markets.tcgplayer).map((x) => [x, null])), shown: false };
ix.prices_dates.tcgplayer = null;
for (const f of readdirSync(join(data, 'products'))) undate(join(data, 'products', f), (d) => {
  d.sources.prices_dates = { ...d.sources.prices_dates, tcgplayer: null };
  const m = d.markets?.tcgplayer;
  if (m) Object.assign(m, { shown: false, reasons: [{ code: UND, message: 'not available: its price file states no date' }], pack_price: null });
});
undate(join(data, 'status.json'), (d) => { d.prices_dates.tcgplayer = null; });
undate(join(data, 'rules.json'), (d) => { d.codes.hidden_market[UND] = { label: 'this market states no date' }; });
writeFileSync(ixf, JSON.stringify(ix));
const sf = join(data, 'status_all.json');
const st = JSON.parse(readFileSync(sf, 'utf-8'));
st.prices_dates.tcgplayer = null;
st.prices_not_used = [{ id: ID, market: 'cardmarket', code: 'price_far_below_value', value: 5 }];
writeFileSync(sf, JSON.stringify(st));

const r = spawnSync(process.execPath, [resolve(SITE, 'node_modules/astro/bin/astro.mjs'), 'build', '--outDir', dist], {
  cwd: SITE, env: { ...process.env, MTGEV_DATA: 'out', MTGEV_OUT: data }, encoding: 'utf-8',
});
const RET = `+${Math.round(UR * 100)}%`;
const errs = [];
const need = (cond, msg) => { if (!cond) errs.push(msg); };
if (r.status !== 0) errs.push('fixture build failed: ' + (r.stderr || r.stdout).slice(-600));
else {
  const read = (f) => (existsSync(join(dist, f)) ? readFileSync(join(dist, f), 'utf-8') : '');
  const prod = read(`p/${ID}/index.html`);
  const SR = '<span class=sr> (not used)</span>';
  need(prod.includes(`<s>€5.00${SR}</s>`) && prod.includes('but the cards inside are worth 10 times the price or more'), 'product page: struck price and reason missing');
  need(prod.includes(`return <s>${RET}${SR}</s>`), 'product page: struck return missing');
  need(prod.includes('/methodology/#price-sanity'), 'product page: link to #price-sanity missing');
  need(!prod.includes('No sealed price on Cardmarket'), 'product page still says "No sealed price"');
  need(read('methodology/index.html').includes('id="price-sanity"'), 'methodology: #price-sanity missing');
  const stat = read('status/index.html');
  need(stat.includes('Sealed prices not used (1)') && stat.includes('Not a real price'), 'status: not-used list missing');
  need(/<div class="nubox mk mk-cardmarket"[^>]*>\s*<p><strong>⚠ Not a real price on Cardmarket: sealed price not used\.<\/strong>/.test(prod), 'product page: amber warning box missing');
  need(prod.indexOf('class="nubox') < prod.indexOf('class="panel mk'), 'product page: warning box not above the figures');
  const set = read('s/2x2/index.html');
  need(set.includes('<details class="nub e" name=info><summary>⚠ Price not used: Not a real price'), 'set page: ⚠ badge missing');
  need(set.includes(`<s class=e>€5.00${SR}</s>`) && set.includes(`<s>${RET}${SR}</s>`), 'set page: struck price or return missing');
  const L = JSON.parse(read('data/list.json') || '{"rows":[]}');
  const cell = L.rows.find((x) => x[0] === ID)?.[4];
  need(cell?.[1] === 'price_far_below_value' && cell[6] === 5 && cell[7] === Math.round(UR * 1e4) / 1e4, 'list.json: code, unused price and return missing');
  // Ranked by the struck return among the packs (first in the static list: +1,000% and more), not in the home tiles.
  const list = read('products/index.html');
  need(list.indexOf(`/p/${ID}/`) > 0 && list.indexOf(`/p/${ID}/`) < list.indexOf('/p/jmp-booster-pack/') && list.includes(`<td><span style=--v:2.00><s>${RET}`), '/products/: struck return not ranked first');
  need(!(read('index.html').match(/<div class="e\d?">\s*<ol class="best">[\s\S]*?<\/ol>/g) ?? []).some((o) => o.includes(`/p/${ID}/`)), 'home tiles (Cardmarket) list the product whose price is not used');
  // Undated TCGplayer: its reason instead of a date, "Not shown" and no dollar figure in its rows.
  const WHY = 'this market states no date', plain = (f) => read(f).replace(/<(script|style)\b[\s\S]*?<\/\1>/g, '');
  for (const f of ['index.html', 's/2x2/index.html', `p/${ID}/index.html`, 'products/index.html', 'status/index.html', 'methodology/index.html']) {
    need(plain(f).includes(WHY), `${f}: the reason of the undated market is missing`);
    need(!/Invalid Date|undefined|NaN|\bnull\b/.test(plain(f)), `${f}: a made-up or broken date`);
  }
  need(!/TCGplayer \d{1,2} \w{3} 20/.test(plain('index.html') + prod), 'a date shown for the undated market');
  need(/<section class="panel mk mk-tcgplayer"[\s\S]*?Not available on TCGplayer: this market states no date/.test(prod), 'product page: the undated market does not say why');
  need(L.rows.every((x) => !Array.isArray(x[5])), 'list.json: figures for the undated market');
  if (errs.length) console.error((prod.match(/<div class="nubox[\s\S]*?<\/div>/) || ['(no box)'])[0]);
}
rmSync(tmp, { recursive: true, force: true });
if (errs.length) { console.error('test-price-not-used FAIL:\n- ' + errs.join('\n- ')); process.exit(1); }
console.log('test-price-not-used OK (fixture: not-used price: warning box on product page, ⚠ badge in set row, list.json code, status, methodology; undated market hidden with its reason)');
