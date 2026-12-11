#!/usr/bin/env node
// Fetch the full pipeline output (the orphan `data` branch, DECISIONS 78/79) into ../data/full/ (gitignored):
//   git fetch --depth=1 origin data  +  git archive FETCH_HEAD | tar -x
// Safe to run anywhere: when the branch can't be fetched (no `origin`, offline, no git or tar, Cloudflare's build
// env without the branch) it says so, leaves any earlier ../data/full/ untouched and exits 0, so the build falls back
// to the pilot data in ../data/out/. Pass --require to exit 1 instead (CI that must have the full data).
// Runs before every `npm run build` (npm prebuild; Cloudflare's build command is `npm run build`). It also falls back
// when the branch is in an older layout (no cards/, before DECISIONS 79), and it never touches a data/full/ that it
// did not write (no .fetched.json: a hand-made copy or junction for local tests). MTGEV_DATA=out skips it entirely.
// Usage: node scripts/fetch-data.mjs [--require] [--remote <name|url>] [--branch <name>] [--dest <dir>]
import { execSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const arg = (name, dflt) => { const i = process.argv.indexOf(name); return i > 0 ? process.argv[i + 1] : dflt; };
const REQUIRE = process.argv.includes('--require');
const REMOTE = arg('--remote', 'origin');
const BRANCH = arg('--branch', 'data');
const REPO = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');
const DEST = resolve(arg('--dest', resolve(REPO, 'data', 'full')));
const TMP = DEST + '.tmp';
const run = (cmd, cwd = REPO) => execSync(cmd, { cwd, stdio: ['ignore', 'pipe', 'pipe'], shell: true, maxBuffer: 1 << 26 }).toString().trim();

function fallback(why) {
  rmSync(TMP, { recursive: true, force: true });
  const have = existsSync(resolve(DEST, '.fetched.json'));
  console.log(`fetch-data: ${why}. ${have ? 'Keeping the earlier data/full/.' : 'Using data/out/ (pilot products only).'}`);
  process.exit(REQUIRE ? 1 : 0);
}

// Sample mode (DECISIONS 96): branch previews and agents' test builds use ~220 products (the sets below, every
// held-back product, every product with a sealed price not used) so a build takes seconds, not minutes. On by default
// on Cloudflare preview builds (CF_PAGES_BRANCH set and not main); MTGEV_SAMPLE=1 forces it, MTGEV_SAMPLE=0 turns it off.
// The full index stays beside it as index.full.json. main always builds with every product.
const SAMPLE_SETS = new Set(['CHK', 'MKM', 'MKC', 'BLB', 'BLC', 'DDT', 'DD1', 'EVG', 'MH2', '2X2', 'KLD', 'M10', 'JMP', 'ONS', 'FDN', 'DSK', 'FRA', 'LEA']);
const SAMPLE = process.env.MTGEV_SAMPLE ? process.env.MTGEV_SAMPLE === '1'
  : !!process.env.CF_PAGES_BRANCH && process.env.CF_PAGES_BRANCH !== 'main';
function sample(dir) {
  const file = resolve(dir, 'index.json');
  const idx = JSON.parse(readFileSync(file, 'utf-8'));
  if (!Array.isArray(idx.products)) { console.log('fetch-data: sample mode, index has no product list; keeping it whole'); return; }
  writeFileSync(resolve(dir, 'index.full.json'), JSON.stringify(idx));
  const notUsed = (p) => Object.values(p.markets || {}).some((m) => m && (m.price_not_used || m.pack_price_not_used));
  const n = idx.products.length;
  idx.products = idx.products.filter((p) => SAMPLE_SETS.has(p.set) || p.status !== 'ok' || notUsed(p));
  writeFileSync(file, JSON.stringify(idx));
  console.log(`fetch-data: sample mode, ${idx.products.length} of ${n} products (MTGEV_SAMPLE=0 for all)`);
}

if (process.env.MTGEV_DATA === 'out') { console.log('fetch-data: MTGEV_DATA=out, using data/out/ (pilot products only).'); process.exit(0); }
if (existsSync(resolve(DEST, 'index.json')) && !existsSync(resolve(DEST, '.fetched.json'))) {
  console.log('fetch-data: data/full/ was not written by fetch-data (no .fetched.json); leaving it as it is.');
  process.exit(0);
}
try {
  run('git --version');
} catch { fallback('git not available'); }
try {
  run(`git fetch --quiet --depth=1 "${REMOTE}" ${BRANCH}`);
} catch (e) { fallback(`cannot fetch ${REMOTE}/${BRANCH} (${String(e.stderr || e.message).split('\n')[0].slice(0, 120)})`); }

try {
  const sha = run('git rev-parse FETCH_HEAD');
  if (existsSync(resolve(DEST, '.fetched.json'))) {
    const had = JSON.parse(readFileSync(resolve(DEST, '.fetched.json'), 'utf-8'));
    if (had.sha === sha && !!had.sample === SAMPLE) {
      console.log(`fetch-data: data/full/ already at ${sha.slice(0, 7)}${SAMPLE ? ' (sample)' : ''}`);
      process.exit(0);
    }
  }
  const top = run('git ls-tree --name-only FETCH_HEAD').split('\n');
  if (!top.includes('cards') || !top.includes('index.json')) fallback(`${REMOTE}/${BRANCH} ${sha.slice(0, 7)} is in an older layout (no cards/ or index.json)`);
  rmSync(TMP, { recursive: true, force: true });
  mkdirSync(TMP, { recursive: true });
  run(`git -C "${REPO}" archive --format=tar FETCH_HEAD | tar -x`, TMP);   // tar reads "C:" as a host: run it in the folder
  if (!existsSync(resolve(TMP, 'index.json'))) throw new Error('index.json missing in the archive');
  const date = run('git log -1 --format=%cI FETCH_HEAD');
  if (SAMPLE) sample(TMP);
  writeFileSync(resolve(TMP, '.fetched.json'), JSON.stringify({ sha, committed: date, remote: REMOTE, branch: BRANCH, sample: SAMPLE }) + '\n');
  rmSync(DEST, { recursive: true, force: true });
  renameSync(TMP, DEST);
  console.log(`fetch-data: ${REMOTE}/${BRANCH} ${sha.slice(0, 7)} (${date}) -> data/full/`);
} catch (e) { fallback(`could not unpack ${REMOTE}/${BRANCH} (${String(e.stderr || e.message).split('\n')[0].slice(0, 120)})`); }
