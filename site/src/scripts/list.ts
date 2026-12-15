// /products/ and /upcoming/ (DECISIONS 95, 100, 101, 121; the table's data-src and data-base tell which): tabs, sort, order
// and filter (the header search box) over /data/list.json, STEP rows at a time, at the market and bulk threshold of the
// site-wide setting (header radios; components/Settings.astro has already applied the stored setting, or the URL's
// ?mkt=, before this runs). The data loads on the first change, or at once when the URL or the setting asks for another
// view than the static one (all products by return, threshold 0), so a reader of the first view loads nothing.
// Rules, rows and words: lib/listrow.ts, shared with the build. The URL (?type=&sort=&rev=&mkt=&q=&usable=) holds the view;
// the threshold lives in the setting. usable=1|0 (DECISIONS 106): hide products without a usable sealed price on the
// chosen market (none, or not used); the checkbox as rendered is the default: ticked on /products/, not on /upcoming/.
import { SORTS, STEP, figOf, rowHtml, sayList, sortKey, sortOn } from '../lib/listrow';

const $ = (id: string) => document.getElementById(id) as any;
const all = (sel: string) => document.querySelectorAll<HTMLAnchorElement>(sel);
const body = $('pb'), say = $('say'), more = $('more'), sq = $('sq'), us = $('usable');
const TB = body.closest('table').dataset;
// From the data: thresholds, the badges' code words, and per market of the URL (eur, usd) its name and currency.
const BK = JSON.parse(TB.bk), CODES = JSON.parse(TB.codes), MKT = JSON.parse(TB.mkt), MKS = Object.keys(MKT);
// Type tabs (lib/plist.ts TYPES): key -> its title in the summary line.
const TITLE = Object.fromEntries([...all('#tabs a[data-t]')].map((a) => [a.dataset.t, a.dataset.title]));
const P = new URLSearchParams(location.search);
const mktNow = () => ($('mk-tcgplayer')?.checked ? 'usd' : 'eur');
const bkNow = () => +(document.querySelector<HTMLInputElement>('[name=bulk]:checked')?.value || 0);
const cut = (s: string) => s.trim().slice(0, 80);
// Old links: ?group=main (first of a list) and ?tocheck=1 open the matching tab.
const type = P.get('type') || P.get('group')?.split(',')[0] || (P.get('tocheck') === '1' ? 'to_check' : '');
const st = {
  type: TITLE[type] ? type : 'all', sort: SORTS[P.get('sort')!] ? P.get('sort')! : 'return', rev: P.get('rev') === '1',
  mkt: mktNow(), t: bkNow(), q: cut(P.get('q') || ''), u: P.has('usable') ? P.get('usable') === '1' : us.defaultChecked,
};
let D: any = null, loading: Promise<any> | null = null, n = STEP, live = false;
const C = new Intl.Collator('en');
const num = (v: number) => v.toLocaleString('en-US');
const byName = (a: any, b: any) => C.compare(a[1], b[1]) || a[0].localeCompare(b[0]);

const urlFor = (s: typeof st) => {
  const u = new URLSearchParams();
  if (s.type !== 'all') u.set('type', s.type);
  if (s.sort !== 'return') u.set('sort', s.sort);
  if (s.rev) u.set('rev', '1');
  if (s.mkt !== 'eur') u.set('mkt', s.mkt);
  if (s.q) u.set('q', s.q);
  if (s.u !== us.defaultChecked) u.set('usable', String(+s.u));
  const q = u.toString();
  return TB.base + (q ? '?' + q : '');
};
const setName = (r: any) => D.sets[r[2]]?.[0];
const hay = (r: any) => (r.h ||= `${r[1]} ${setName(r) ?? ''} ${r[2]}`.toLowerCase());
const code = (x: any) => (typeof x === 'string' ? x : '');
// A tab's rows: a rules.json group or "to check" (bit i of r[7] = D.quick[i]), a product type (r[3]), or all.
const has = (r: any, t: string) => t === 'all' || (D.quick.includes(t) ? r[7] & (1 << D.quick.indexOf(t)) : r[3] === D.groups.indexOf(t));
const current = (a: HTMLElement, on: boolean) => { if (on) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); };
const left = (x: number) => { more.hidden = x <= 0; if (x > 0) more.textContent = `Show ${Math.min(STEP, x)} more`; };
const left0 = () => left(JSON.parse(more.dataset.left)[MKS.indexOf(st.mkt)]); // the static first view

// Tabs (with their counts among `hit`) and sorts, as links to their view; on a phone the chosen ones scroll into view.
const controls = (hit: any[]) => {
  for (const a of all('#tabs a[data-t]')) {
    const t = a.dataset.t!;
    a.lastElementChild!.textContent = num(hit.filter((r) => has(r, t)).length);
    a.href = urlFor({ ...st, type: t });
    current(a, t === st.type);
  }
  for (const a of all('#sorts a[data-s]')) {
    const s = a.dataset.s!, on = s === st.sort;
    a.href = urlFor({ ...st, sort: s, rev: on && !st.rev }); // the sort in force flips its direction
    a.lastElementChild!.innerHTML = on ? sortOn(s, st.rev) : '';
    current(a, on);
  }
  for (const a of all(':is(#tabs,#sorts) [aria-current=page]')) {
    const s = a.closest('.srow')!, x = a.getBoundingClientRect(), y = s.getBoundingClientRect();
    if (x.left < y.left || x.right > y.right) s.scrollLeft += x.left - y.left - 16;
  }
};

const render = () => {
  const [label, cur] = MKT[st.mkt], mi = 4 + MKS.indexOf(st.mkt), words = st.q.toLowerCase().split(/\s+/).filter(Boolean);
  const found = D.rows.filter((r: any) => words.every((x) => hay(r).includes(x)));
  // Usable sealed price on the chosen market: a number (not a reason code, not null; held back and n/a cells are 0).
  const hit = st.u ? found.filter((r: any) => r[mi][1] > 0) : found;
  controls(hit);
  const dir = st.rev ? -1 : 1, ranked: any[] = [], rest: any[] = [];
  for (const r of hit) {
    if (!has(r, st.type)) continue;
    const f = figOf(r[mi], st.t, BK), k = sortKey(st.sort, f, r[8] || D.sets[r[2]]?.[1]);
    (k == null ? rest : ranked).push({ k, r, f });
  }
  ranked.sort((a, b) => (typeof a.k === 'string' ? C.compare(b.k, a.k) : a.k - b.k) * dir || byName(a.r, b.r) * (st.sort === 'name' ? dir : 1));
  rest.sort((a, b) => byName(a.r, b.r));
  const list = ranked.concat(rest), shown = Math.min(n, list.length);
  body.innerHTML = list.slice(0, shown).map(({ r, f }) => rowHtml(CODES, {
    id: r[0], name: r[1], set: r[2], setName: setName(r) ?? r[2], up: r[8] ? { release: r[8], stage: r[9] } : null,
    held: r[6] ? code(r[6]) : null, f, hid: code(r[mi]),
  }, cur)).join('');
  say.innerHTML = sayList({
    title: TITLE[st.type]!, label, cur, sort: st.sort, rev: st.rev, t: st.t, q: st.q, n: ranked.length, rest: rest.length, shown,
    struck: st.sort === 'return' ? ranked.filter((x) => x.f.nu).length : 0,
    hidden: st.u ? found.filter((r: any) => has(r, st.type)).length - list.length : 0, all: st.type === 'all',
  });
  left(list.length - shown);
  history.replaceState(null, '', urlFor(st));
};

// First change: load the rows, drop the second market's static rows (the CSS switch no longer applies).
const go = async () => {
  if (!D) {
    body.setAttribute('aria-busy', 'true');
    try { D = await (loading ||= fetch(TB.src).then((r) => r.json())); } catch { say.textContent = 'The list could not be loaded; reload the page to try again.'; return; }
    body.removeAttribute('aria-busy');
  }
  if (!live) {
    live = true;
    for (const x of document.querySelectorAll('#pt tbody:not(#pb)')) x.remove();
    body.className = '';
  }
  render();
};

document.addEventListener('change', (e: any) => {
  if (e.target.name !== 'market' && e.target.name !== 'bulk') return;
  st.mkt = mktNow(); st.t = bkNow();
  if (live || st.t) go(); else { left0(); history.replaceState(null, '', urlFor(st)); }
});
// `.tip a` is the link of an ⓘ tip among the tabs: a normal link.
const click = (sel: string, f: (a: any) => void) => document.querySelector(sel)!.addEventListener('click', (e: any) => {
  const a = e.target.closest('a:not(.tip a)');
  if (!a || e.ctrlKey || e.metaKey || e.shiftKey) return;
  e.preventDefault(); f(a); n = STEP; go();
});
click('#tabs', (a) => { st.type = a.dataset.t; });
click('#sorts', (a) => { st.rev = a.dataset.s === st.sort && !st.rev; st.sort = a.dataset.s; });
more.addEventListener('click', () => { n += STEP; go(); });
us.checked = st.u;
const hide = () => { st.u = us.checked; n = STEP; go(); };
us.addEventListener('change', hide);
say.addEventListener('click', (e: any) => { if (e.target.closest('a')) { e.preventDefault(); us.checked = false; hide(); } }); // "Show them"
// The header search box filters this list (lib/pagejs.ts shows it); Enter applies it at once, without a page load.
// Text typed before this file had loaded (slow phone) counts; it is not wiped.
if (sq.value.trim()) st.q = cut(sq.value); else sq.value = st.q;
let timer: ReturnType<typeof setTimeout>;
const filter = () => { clearTimeout(timer); st.q = cut(sq.value); n = STEP; go(); };
sq.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(filter, 150); });
sq.form.addEventListener('submit', (e: Event) => { e.preventDefault(); filter(); });
left0();
// Settings.astro hides the static first view (html.vp) while the URL's view is applied.
const ready = () => document.documentElement.classList.remove('vp');
if (st.type !== 'all' || st.sort !== 'return' || st.rev || st.q || st.t || st.u !== us.defaultChecked) go().finally(ready); else ready();
