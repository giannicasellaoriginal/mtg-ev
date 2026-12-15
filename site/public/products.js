// /products/ and /upcoming/ (v0.8, DECISIONS 95, 100, 101, 121; the table's data-src and data-base tell which): tabs, sort, order and filter (the header search box) over /data/list.json, 100 rows at a
// time, at the market and bulk threshold of the site-wide setting (header radios; components/Settings.astro has
// already applied the stored setting, or the URL's ?mkt=, before this runs). The data loads on the first change, or at
// once when the URL or the setting asks for another view than the static one (all products by return, threshold 0),
// so a reader who only reads the first view loads nothing. The rules are those of src/lib/plist.ts, which renders the
// first view without JS. The URL (?type=&sort=&rev=&mkt=&q=&usable=) holds the view; the threshold lives in the setting.
// usable=1|0 (DECISIONS 106): hide products without a usable sealed price on the chosen market (none, or not used);
// the checkbox as rendered is the default: ticked on /products/, not on /upcoming/.
(() => {
  const $ = (id) => document.getElementById(id);
  const body = $('pb'), say = $('say'), more = $('more'), sq = $('sq'), us = $('usable');
  if (!body) return;
  // Type tabs (src/lib/plist.ts TYPES): key -> its title in the summary line.
  const TITLE = Object.fromEntries([...document.querySelectorAll('#tabs a[data-t]')].map((a) => [a.dataset.t, a.dataset.title]));
  const MKT = { eur: ['Cardmarket', 'EUR'], usd: ['TCGplayer', 'USD'] };
  // Bulk thresholds, the badge words (templates and rules.json labels, lib/badge.ts) and the sentence's words (lib/plist.ts
  // SAY) come as data-bk / data-badge / data-say.
  const TB = body.closest('table').dataset;
  const STEP = 100, BK = JSON.parse(TB.bk), B = JSON.parse(TB.badge), SAY = JSON.parse(TB.say);
  const fill = (tpl, v) => tpl.replace(/\{(\w+)\}/g, (_, k) => v[k] ?? '');
  // The one badge for "no number": kind none | nu | hid | held (same as badge() and struck() of lib/badge.ts).
  const badge = (kind, code = '') => {
    const k = B.kinds[kind], c = B.codes[kind]?.[code] || { label: code.replace(/_/g, ' '), why: '' }, l = esc(c.label || k.dflt || '');
    return fill(B.tpl, { g: k.g, c: '', s: k.s ?? k.pre + l.replace(/\s*\(.*$/, ''), t: fill(k.t, { why: esc(c.why || c.label || k.dflt || '') }) });
  };
  const struck = (x) => fill(B.struck, { x, c: '' });
  const est = (x) => fill(B.est, { x, w: B.estWord });
  const shortDate = (d) => new Date(`${d}T00:00:00Z`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });
  const P = new URLSearchParams(location.search);
  const mktNow = () => ($('mk-tcgplayer')?.checked ? 'usd' : 'eur');
  const bkNow = () => +(document.querySelector('[name=bulk]:checked')?.value || 0);
  // Old links: ?group=main (first of a list) and ?tocheck=1 open the matching tab.
  const type = P.get('type') || P.get('group')?.split(',')[0] || (P.get('tocheck') === '1' ? 'to_check' : '');
  const st = {
    type: TITLE[type] ? type : 'all', sort: SAY.sort[P.get('sort')] ? P.get('sort') : 'return',
    rev: P.get('rev') === '1', mkt: mktNow(), t: bkNow(), q: (P.get('q') || '').trim().slice(0, 80), u: P.has('usable') ? P.get('usable') === '1' : us.defaultChecked,
  };
  let D = null, loading = null, n = STEP, live = false;
  const C = new Intl.Collator('en'), nf = {};
  const money = (v, cur) => {
    const d = v >= 100 ? 0 : 2;
    return (nf[cur + d] ||= new Intl.NumberFormat('en-US', { style: 'currency', currency: cur, minimumFractionDigits: d, maximumFractionDigits: d })).format(v);
  };
  const money0 = (v, cur) => (cur === 'EUR' ? '€' : '$') + v;
  const num = (v) => v.toLocaleString('en-US');
  const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  const ret = (v) => `${v < 0 ? '−' : '+'}${Math.abs(Math.round(v * 100))}%`;
  const ratio = (v) => Math.max(0, Math.min(2, 1 + v)).toFixed(2).replace(/^0\./, '.');
  const byName = (a, b) => C.compare(a[1], b[1]) || a[0].localeCompare(b[0]);

  const urlFor = (s) => {
    const u = new URLSearchParams();
    if (s.type !== 'all') u.set('type', s.type);
    if (s.sort !== 'return') u.set('sort', s.sort);
    if (s.rev) u.set('rev', '1');
    if (s.mkt !== 'eur') u.set('mkt', s.mkt);
    if (s.q) u.set('q', s.q);
    if (s.u !== us.defaultChecked) u.set('usable', +s.u);
    const q = u.toString();
    return TB.base + (q ? '?' + q : '');
  };

  // A market cell at the current threshold: [value, sealed price, return, value at 0, price not used, its return]
  // (value null: no figure at that threshold). Market cell in list.json: [value, price, return, value at 1, at 2, at 5,
  // (price not used, its return)]; return at t = (value at t − price) ÷ price. The price is a reason code when not used.
  const at = (m) => {
    if (!Array.isArray(m)) return m;
    const v = st.t ? m[2 + BK.indexOf(st.t)] : m[0], up = m[6], r = (p, r0) => (!st.t ? r0 : v == null || r0 == null ? null : (v - p) / p);
    return [v, m[1], r(m[1], m[2]), m[0], up, r(up, m[7])];
  };
  // Sort key of a row in the current order, or null when the row has no such figure (listed after, A-Z). The return
  // order ranks under the ranking rule: price and value (counting every card, m[3] of the cell) at least 1; a price
  // not used ranks by the return it would give (m[5], DECISIONS 117), its price held to the same minimum.
  const keyOf = (r, mi) => {
    const m = at(r[4 + mi]);
    if (st.sort === 'return') { const v = m?.[2] ?? m?.[5]; return v != null && (typeof m[1] === 'number' ? m[1] : m[4]) >= 1 && m[3] >= 1 ? -Math.round(v * 1000) : null; }
    if (st.sort === 'value') return Array.isArray(m) && m[0] != null ? -Math.round(m[0] * 100) : null;
    if (st.sort === 'price') return Array.isArray(m) && m[1] > 0 ? Math.round(m[1] * 100) : null;
    if (st.sort === 'newest') return r[8] || D.sets[r[2]]?.[1] || null;
    return 0;
  };
  const words = () => st.q.toLowerCase().split(/\s+/).filter(Boolean);
  const hay = (r) => (r.h ||= `${r[1]} ${D.sets[r[2]]?.[0] ?? ''} ${r[2]}`.toLowerCase());

  const row = (r, mi, cur) => {
    const m = at(r[4 + mi]);
    const up = r[8]; // upcoming (DECISIONS 121): stage tag and release date by the name; value and return are floors
    let h = `<tr><td><a href="/p/${esc(r[0])}/">${esc(r[1])}</a>${up ? ` ${fill(B.tag, { s: B.stages[r[9]] ?? r[9] })} <span class=muted>${shortDate(up)}</span>` : ''}<td><abbr title="${esc(D.sets[r[2]]?.[0] ?? r[2])}">${esc(r[2])}</abbr>`;
    if (up && !m) return h + '<td>–<td>–<td>–</tr>'; // contents not published
    if (r[6]) return h + `<td colspan=3 class=na>${badge('held', typeof r[6] === 'string' ? r[6] : '')}</tr>`;
    if (!Array.isArray(m) || m[0] == null) return h + `<td colspan=3 class=na>${badge('hid', typeof m === 'string' ? m : '')}</tr>`;
    h += m[1] > 0 ? `<td>${money(m[1], cur)}` : typeof m[1] === 'string' ? `<td>${badge('nu', m[1])}${m[4] > 0 ? ' ' + struck(money(m[4], cur)) : ''}` : `<td>${badge('none')}`;
    h += `<td>${up ? est(money(m[0], cur)) : money(m[0], cur)}`;
    const v = m[2] ?? m[5];
    return h + (v == null ? '<td></tr>' : up ? `<td>${est(ret(v))}</tr>` : `<td><span style=--v:${ratio(v)}>${m[2] != null ? ret(v) : struck(ret(v))}</span></tr>`);
  };

  const left = (x) => { more.hidden = x <= 0; if (x > 0) more.textContent = `Show ${Math.min(STEP, x)} more`; };
  const left0 = () => left(JSON.parse(more.dataset.left)[st.mkt === 'eur' ? 0 : 1]); // the static first view
  const render = () => {
    const [label, cur] = MKT[st.mkt], bulk = fill(SAY.bulk[+!!st.t], { m: money0(st.t, cur) }), [by, ...dirs] = SAY.sort[st.sort], dirNow = dirs[+st.rev], mi = st.mkt === 'eur' ? 0 : 1, w = words();
    const found = w.length ? D.rows.filter((r) => w.every((x) => hay(r).includes(x))) : D.rows;
    // Usable sealed price on the chosen market: a number (not a reason code, not null; held back and n/a cells are 0).
    const hit = st.u ? found.filter((r) => r[4 + mi][1] > 0) : found;
    // A tab's rows: a rules.json group or "to check" (bit i of r[7] = D.quick[i]), a product type (r[3]), or all.
    const has = (r, t) => t === 'all' || (D.quick.includes(t) ? r[7] & (1 << D.quick.indexOf(t)) : r[3] === D.groups.indexOf(t));
    const ofType = hit.filter((r) => has(r, st.type));
    for (const a of document.querySelectorAll('#tabs a[data-t]')) {
      const t = a.dataset.t;
      a.lastElementChild.textContent = num(hit.filter((r) => has(r, t)).length);
      a.href = urlFor({ ...st, type: t });
      if (t === st.type) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
    }
    for (const a of document.querySelectorAll('#sorts a[data-s]')) {
      const on = a.dataset.s === st.sort;
      a.href = urlFor({ ...st, sort: a.dataset.s, rev: on && !st.rev }); // the sort in force flips its direction
      a.lastElementChild.innerHTML = on ? fill(SAY.on, { d: dirNow }) : '';
      if (on) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
    }
    // Phone: each row of controls scrolls sideways; bring the chosen one into view.
    for (const a of document.querySelectorAll(':is(#tabs,#sorts) [aria-current=page]')) {
      const s = a.closest('.srow'), x = a.getBoundingClientRect(), y = s.getBoundingClientRect();
      if (x.left < y.left || x.right > y.right) s.scrollLeft += x.left - y.left - 16;
    }
    const list = ofType;
    const dir = st.rev ? -1 : 1, ranked = [], rest = [];
    for (const r of list) { const k = keyOf(r, mi); (k == null ? rest : ranked).push([k, r]); }
    ranked.sort((a, b) => (typeof a[0] === 'string' ? C.compare(b[0], a[0]) : a[0] - b[0]) * dir || byName(a[1], b[1]) * (st.sort === 'name' ? dir : 1));
    rest.sort((a, b) => byName(a[1], b[1]));
    const all = ranked.concat(rest), shown = Math.min(n, all.length);
    const off = st.u ? found.filter((r) => has(r, st.type)).length - list.length : 0;
    body.innerHTML = all.slice(0, shown).map((x) => row(x[1], mi, cur)).join('');
    const T = TITLE[st.type], a = ranked.length, b = rest.length;
    const sk = st.sort === 'return' ? ranked.filter((x) => typeof at(x[1][4 + mi])?.[1] === 'string').length : 0;
    const what = SAY.what[st.sort];
    const hid = off ? fill(SAY.hid, { n: num(off), m: label }) : '', q = esc(st.q);
    say.innerHTML = !all.length ? (st.q ? `Nothing ${off ? 'shown ' : ''}in ${T.toLowerCase()} matches “${q}”.` + (off ? '' : ` Try ${st.type === 'all' ? '' : 'All, or '}fewer words.`) : 'No products shown.') + hid
      : `${T} on ${label}${st.q ? ` matching “${q}”` : ''}, by ${by.toLowerCase()}, ${dirNow}, ${bulk}` + (what ? `: ${num(a)} ${what}` + (sk ? ` (${num(sk)} ${SAY.struck})` : '') + (b ? `, then ${num(b)} ${SAY.rest[st.sort]}, A–Z` : '') : '')
        + `. Showing ${num(shown)} of ${num(all.length)}.` + hid;
    left(all.length - shown);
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

  document.addEventListener('change', (e) => {
    if (e.target.name !== 'market' && e.target.name !== 'bulk') return;
    st.mkt = mktNow(); st.t = bkNow();
    if (live || st.t) go(); else { left0(); history.replaceState(null, '', urlFor(st)); }
  });
  // `.tip a` is the link of an ⓘ tip among the tabs: a normal link.
  const click = (sel, f) => document.querySelector(sel).addEventListener('click', (e) => {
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
  say.addEventListener('click', (e) => { if (e.target.closest('a')) { e.preventDefault(); us.checked = false; hide(); } }); // "Show them"
  // The header search box filters this list (lib/pagejs.ts shows it); Enter applies it at once, without a page load.
  // Text typed before this file had loaded (slow phone) counts; it is not wiped.
  if (sq.value.trim()) st.q = sq.value.trim().slice(0, 80); else sq.value = st.q;
  let t;
  const filter = () => { clearTimeout(t); st.q = sq.value.trim().slice(0, 80); n = STEP; go(); };
  sq.addEventListener('input', () => { clearTimeout(t); t = setTimeout(filter, 150); });
  sq.form.addEventListener('submit', (e) => { e.preventDefault(); filter(); });
  left0();
  // Settings.astro hides the static first view (html.vp) while the URL's view is applied.
  const shown = () => document.documentElement.classList.remove('vp');
  if (st.type !== 'all' || st.sort !== 'return' || st.rev || st.q || st.t || st.u !== us.defaultChecked) go().finally(shown); else shown();
})();
