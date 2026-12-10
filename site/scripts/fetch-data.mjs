#!/usr/bin/env node
// Fetch the full pipeline output (the orphan `data` branch, DECISIONS 78/79) into ../data/full/ (gitignored):
//   git fetch --depth=1 origin data  +  git archive FETCH_HEAD | tar -x
// Safe to run anywhere: when the branch can't be fetched (no `origin`, offline, no git or tar, Cloudflare's build
// env without the branch) it says so, leaves any earlier ../data/full/ untouched and exits 0, so the build falls back
// to the pilot data in ../data/out/. Pass --require to exit 1 instead (CI that must have the full data).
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

try {
  run('git --version');
} catch { fallback('git not available'); }
try {
  run(`git fetch --quiet --depth=1 "${REMOTE}" ${BRANCH}`);
} catch (e) { fallback(`cannot fetch ${REMOTE}/${BRANCH} (${String(e.stderr || e.message).split('\n')[0].slice(0, 120)})`); }

try {
  const sha = run('git rev-parse FETCH_HEAD');
  if (existsSync(resolve(DEST, '.fetched.json')) && JSON.parse(readFileSync(resolve(DEST, '.fetched.json'), 'utf-8')).sha === sha) {
    console.log(`fetch-data: data/full/ already at ${sha.slice(0, 7)}`);
    process.exit(0);
  }
  rmSync(TMP, { recursive: true, force: true });
  mkdirSync(TMP, { recursive: true });
  run(`git -C "${REPO}" archive --format=tar FETCH_HEAD | tar -x`, TMP);   // tar reads "C:" as a host: run it in the folder
  if (!existsSync(resolve(TMP, 'index.json'))) throw new Error('index.json missing in the archive');
  const date = run('git log -1 --format=%cI FETCH_HEAD');
  writeFileSync(resolve(TMP, '.fetched.json'), JSON.stringify({ sha, committed: date, remote: REMOTE, branch: BRANCH }) + '\n');
  rmSync(DEST, { recursive: true, force: true });
  renameSync(TMP, DEST);
  console.log(`fetch-data: ${REMOTE}/${BRANCH} ${sha.slice(0, 7)} (${date}) -> data/full/`);
} catch (e) { fallback(`could not unpack ${REMOTE}/${BRANCH} (${String(e.stderr || e.message).split('\n')[0].slice(0, 120)})`); }
