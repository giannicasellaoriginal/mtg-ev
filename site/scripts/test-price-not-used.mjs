// Fixture test for DECISIONS 90: a sealed price that was not used (DECISIONS 87) is shown with its reason.
// Copies the pilot data to a temp dir, marks one pilot product's Cardmarket price as not used (the fields the data
// branch carries from its next daily run on), builds the site from it into a temp dir and checks the pages.
// Run by `npm run check` after check.mjs. The real data and dist/ are untouched.
import { cpSync, mkdtempSync, readFileSync, writeFileSync, rmSync, existsSync } from 'node:fs';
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
const MSG = 'not used: the sealed price €0.02 is under €1, below any real price for a sealed product (most likely a placeholder listing)';
p.markets.cardmarket.pack_price_not_used = { value: 0.02, measure: pk.measure, low: null, date: pk.date, source: pk.source, source_url: pk.source_url, code: 'price_under_1', message: MSG };
p.markets.cardmarket.pack_price = null;
writeFileSync(pf, JSON.stringify(p));
const ixf = join(data, 'index.json');
const ix = JSON.parse(readFileSync(ixf, 'utf-8'));
const row = ix.products.find((r) => r.id === ID).markets.cardmarket;
Object.assign(row, { pack_price: null, return: null, share_worth_more: null, price_not_used: 'price_under_1' });
writeFileSync(ixf, JSON.stringify(ix));
const sf = join(data, 'status_all.json');
const st = JSON.parse(readFileSync(sf, 'utf-8'));
st.prices_not_used = [{ id: ID, market: 'cardmarket', code: 'price_under_1', value: 0.02 }];
writeFileSync(sf, JSON.stringify(st));

const r = spawnSync(process.execPath, [resolve(SITE, 'node_modules/astro/bin/astro.mjs'), 'build', '--outDir', dist], {
  cwd: SITE, env: { ...process.env, MTGEV_DATA: 'out', MTGEV_OUT: data }, encoding: 'utf-8',
});
const errs = [];
const need = (cond, msg) => { if (!cond) errs.push(msg); };
if (r.status !== 0) errs.push('fixture build failed: ' + (r.stderr || r.stdout).slice(-600));
else {
  const read = (f) => (existsSync(join(dist, f)) ? readFileSync(join(dist, f), 'utf-8') : '');
  const prod = read(`p/${ID}/index.html`);
  need(prod.includes('<s>€0.02</s>') && prod.includes('but the sealed price €0.02 is under €1'), 'product page: struck price and reason missing');
  need(prod.includes('/methodology/#price-sanity'), 'product page: link to #price-sanity missing');
  need(!prod.includes('No sealed price on Cardmarket'), 'product page still says "No sealed price"');
  need(read('methodology/index.html').includes('id="price-sanity"'), 'methodology: #price-sanity missing');
  const stat = read('status/index.html');
  need(stat.includes('Sealed prices not used (1)') && stat.includes('the price is under 1'), 'status: not-used list missing');
  need(/<div class="nubox mk mk-cardmarket"[^>]*>\s*<p><strong>⚠ Not a real price on Cardmarket: sealed price not used\.<\/strong>/.test(prod), 'product page: amber warning box missing');
  need(prod.indexOf('class="nubox') < prod.indexOf('class="panel mk'), 'product page: warning box not above the figures');
  need(read('s/2x2/index.html').includes('<details class="nub e" name=info><summary>⚠ Not a real price'), 'set page: ⚠ badge missing');
  const L = JSON.parse(read('data/list.json') || '{"rows":[]}');
  need(L.rows.find((x) => x[0] === ID)?.[4]?.[1] === 'price_under_1', 'list.json: code of the price not used missing');
  if (errs.length) console.error((prod.match(/<div class="nubox[\s\S]*?<\/div>/) || ['(no box)'])[0]);
}
rmSync(tmp, { recursive: true, force: true });
if (errs.length) { console.error('test-price-not-used FAIL:\n- ' + errs.join('\n- ')); process.exit(1); }
console.log('test-price-not-used OK (fixture: not-used price: warning box on product page, ⚠ badge in set row, list.json code, status, methodology)');
