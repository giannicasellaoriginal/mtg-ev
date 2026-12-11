// /products/ (v0.8, DECISIONS 95, 100, 101): type tabs, sort, order and filter over /data/list.json, 100 rows at a
// time, at the market and bulk threshold of the site-wide setting (header radios; components/Settings.astro has
// already applied the stored setting, or the URL's ?mkt=, before this runs). The data loads on the first change, or at
// once when the URL or the setting asks for another view than the static one (booster packs by return, threshold 0),
// so a reader who only reads the first view loads nothing. The rules are those of src/lib/plist.ts, which renders the
// first view without JS. The URL (?type=&sort=&rev=&mkt=&q=&usable=) holds the view; the threshold lives in the setting.
// usable=1 (DECISIONS 106): hide products without a usable sealed price on the chosen market (none, or not used).
(() => {
  const $ = (id) => document.getElementById(id);
  const body = $('pb'), say = $('say'), more = $('more'), pq = $('pq');
  if (!body) return;
  const TITLE = { packs: 'Booster packs', boxes: 'Boxes and cases', bundles: 'Bundles', decks: 'Decks', collections: 'Collections', all: 'All products' };
  const SORT = {
    return: ['best return first', 'worst return first'], value: ['highest value first', 'lowest value first'],
    price: ['cheapest first', 'most expensive first'], name: ['A–Z', 'Z–A'], newest: ['newest first', 'oldest first'],
  };
  const MKT = { eur: ['Cardmarket', 'EUR', '€1', 'cardmarket'], usd: ['TCGplayer', 'USD', '$1', 'tcgplayer'] };
  const STEP = 100, BK = [0, 1, 2, 5];
  // Sealed prices not used (DECISIONS 105): the labels and lines of src/lib/nu.ts (keep in step).
  const L = 'No liquid market', R = 'Not a real price';
  const NU = {
    illiquid: [L, 'Nobody offers it near this price today (no offer at all, or the cheapest is over 3× the price), so it is not a price you can buy at.'],
    price_below_parts: ['Priced below its contents', 'The price is under half of what the sealed products inside cost, so it is most likely the price of one part, or stale.'],
    price_under_1: [R, 'The price is under 1, below any real price for a sealed product (most likely a placeholder listing).'],
    price_far_below_value: [R, 'The cards inside are worth 10 times the price or more: a product that cheap would be bought and opened, so the price is stale or mislisted.'],
    markets_disagree: ['Markets disagree', "Cardmarket's and TCGplayer's prices are more than 10 times apart; we can't tell which is right, so neither is used."],
  };
  NU.no_offers = NU.illiquid;
  const badge = (c) => {
    const [l, w] = NU[c] || ['Price not used', 'The sealed price is clearly not a real price.'];
    return `<details class=nub name=info><summary>⚠ ${l}<span aria-hidden=true> ⓘ</span></summary><div class=tip role=note>Sealed price not used. ${w} <a class=more href="/methodology/#price-sanity">Which prices are not used →</a></div></details>`;
  };
  const P = new URLSearchParams(location.search);
  const mktNow = () => ($('mk-tcgplayer')?.checked ? 'usd' : 'eur');
  const bkNow = () => +(document.querySelector('[name=bulk]:checked')?.value || 0);
  const st = {
    type: TITLE[P.get('type')] ? P.get('type') : 'packs', sort: SORT[P.get('sort')] ? P.get('sort') : 'return',
    rev: P.get('rev') === '1', mkt: mktNow(), t: bkNow(), q: (P.get('q') || '').trim().slice(0, 80), u: P.get('usable') === '1',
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
    if (s.type !== 'packs') u.set('type', s.type);
    if (s.sort !== 'return') u.set('sort', s.sort);
    if (s.rev) u.set('rev', '1');
    if (s.mkt !== 'eur') u.set('mkt', s.mkt);
    if (s.q) u.set('q', s.q);
    if (s.u) u.set('usable', '1');
    const q = u.toString();
    return '/products/' + (q ? '?' + q : '');
  };

  // A market cell at the current threshold: [value, sealed price, return] (value null: no figure at that threshold).
  // Market cell in list.json: [value, price, return, value at 1, at 2, at 5]; return at t = (value at t − price) ÷ price.
  const at = (m) => {
    if (!m || !st.t) return m;
    const v = m[2 + BK.indexOf(st.t)];
    return [v, m[1], v == null || m[2] == null ? null : (v - m[1]) / m[1], m[0]];
  };
  // Sort key of a row in the current order, or null when the row has no such figure (listed after, A-Z). The return
  // order ranks under the ranking rule: price and value counting every card (m[0] of the cell) at least 1.
  const keyOf = (r, mi) => {
    const m0 = r[4 + mi], m = at(m0);
    if (st.sort === 'return') return m && m[2] != null && m[1] >= 1 && m0[0] >= 1 ? -Math.round(m[2] * 1000) : null;
    if (st.sort === 'value') return m && m[0] != null ? -Math.round(m[0] * 100) : null;
    if (st.sort === 'price') return m && m[1] > 0 ? Math.round(m[1] * 100) : null;
    if (st.sort === 'newest') return D.sets[r[2]]?.[1] || null;
    return 0;
  };
  const words = () => st.q.toLowerCase().split(/\s+/).filter(Boolean);
  const hay = (r) => (r.h ||= `${r[1]} ${D.sets[r[2]]?.[0] ?? ''} ${r[2]}`.toLowerCase());

  const row = (r, mi, cur) => {
    const m = at(r[4 + mi]);
    let h = `<tr><td><a href="/p/${esc(r[0])}/">${esc(r[1])}</a><td><abbr title="${esc(D.sets[r[2]]?.[0] ?? r[2])}">${esc(r[2])}</abbr>`;
    if (r[6]) return h + '<td colspan=3 class=na>held back</tr>';
    if (!m || m[0] == null) return h + '<td colspan=3 class=na title="not shown on this market">n/a</tr>';
    h += m[1] > 0 ? `<td>${money(m[1], cur)}` : typeof m[1] === 'string' ? `<td>${badge(m[1])}` : '<td class=na>–';
    h += `<td>${money(m[0], cur)}`;
    return h + (m[2] != null ? `<td><span style=--v:${ratio(m[2])}>${ret(m[2])}</span></tr>` : '<td class=na>–</tr>');
  };

  const render = () => {
    const [label, cur, one] = MKT[st.mkt], bulk = st.t ? `cards under ${money0(st.t, cur)} count as 0 (bulk threshold ${money0(st.t, cur)})` : 'every card counts (bulk threshold 0)', mi = st.mkt === 'eur' ? 0 : 1, w = words();
    const found = w.length ? D.rows.filter((r) => w.every((x) => hay(r).includes(x))) : D.rows;
    // Usable sealed price on the chosen market: a number (not a reason code, not null; held back and n/a cells are 0).
    const hit = st.u ? found.filter((r) => r[4 + mi] && r[4 + mi][1] > 0) : found;
    const counts = D.groups.map(() => 0);
    for (const r of hit) counts[r[3]]++;
    for (const a of document.querySelectorAll('#tabs a')) {
      const t = a.dataset.t;
      a.lastElementChild.textContent = num(t === 'all' ? hit.length : counts[D.groups.indexOf(t)]);
      a.href = urlFor({ ...st, type: t });
      if (t === st.type) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
    }
    for (const a of document.querySelectorAll('#sorts a[data-s]')) {
      a.href = urlFor({ ...st, sort: a.dataset.s, rev: false });
      if (a.dataset.s === st.sort) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
    }
    $('rev').href = urlFor({ ...st, rev: !st.rev });
    const gi = D.groups.indexOf(st.type);
    const list = gi < 0 ? hit : hit.filter((r) => r[3] === gi);
    const dir = st.rev ? -1 : 1, ranked = [], rest = [];
    for (const r of list) { const k = keyOf(r, mi); (k == null ? rest : ranked).push([k, r]); }
    ranked.sort((a, b) => (typeof a[0] === 'string' ? C.compare(b[0], a[0]) : a[0] - b[0]) * dir || byName(a[1], b[1]) * (st.sort === 'name' ? dir : 1));
    rest.sort((a, b) => byName(a[1], b[1]));
    const all = ranked.concat(rest), shown = Math.min(n, all.length);
    const off = st.u ? (gi < 0 ? found.length : found.filter((r) => r[3] === gi).length) - list.length : 0;
    body.innerHTML = all.slice(0, shown).map((x) => row(x[1], mi, cur)).join('');
    const T = TITLE[st.type], a = ranked.length, b = rest.length;
    const what = { return: 'ranked by return', value: 'with a value there', price: 'with a sealed price there', newest: 'with a release date' }[st.sort];
    const why = { return: st.u ? `not ranked (price or value under ${one})` : `not ranked (no sealed price there, or price or value under ${one})`, value: 'without one (not shown there, or held back)', price: 'without one', newest: 'without one' }[st.sort];
    const hid = off ? ` Hidden: ${num(off)} without a usable sealed price on ${label}.` : '';
    say.textContent = !all.length ? (st.q ? `No ${T.toLowerCase()} match “${st.q}”. Try All, or fewer words.` : `No ${T.toLowerCase()} shown.`) + hid
      : `${T} on ${label}${st.q ? ` matching “${st.q}”` : ''}, ${SORT[st.sort][+st.rev]}, ${bulk}` + (what ? `: ${num(a)} ${what}` + (b ? `, then ${num(b)} ${why}, A–Z` : '') : '')
        + `. Showing ${num(shown)} of ${num(all.length)}.` + hid;
    more.hidden = shown >= all.length;
    if (!more.hidden) more.textContent = `Show ${Math.min(STEP, all.length - shown)} more`;
    history.replaceState(null, '', urlFor(st));
  };

  // First change: load the rows, drop the second market's static rows (the CSS switch no longer applies).
  const go = async () => {
    if (!D) {
      body.setAttribute('aria-busy', 'true');
      try { D = await (loading ||= fetch('/data/list.json').then((r) => r.json())); } catch { say.textContent = 'The list could not be loaded; reload the page to try again.'; return; }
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
    if (live || st.t) go(); else history.replaceState(null, '', urlFor(st));
  });
  const click = (sel, f) => document.querySelector(sel).addEventListener('click', (e) => {
    const a = e.target.closest('a');
    if (!a || e.ctrlKey || e.metaKey || e.shiftKey) return;
    e.preventDefault(); f(a); n = STEP; go();
  });
  click('#tabs', (a) => { st.type = a.dataset.t; });
  click('#sorts', (a) => { if (a.id === 'rev') st.rev = !st.rev; else { st.sort = a.dataset.s; st.rev = false; } });
  more.addEventListener('click', () => { n += STEP; go(); });
  const us = $('usable');
  us.checked = st.u;
  us.parentNode.hidden = false;
  us.addEventListener('change', () => { st.u = us.checked; n = STEP; go(); });
  pq.hidden = false;
  pq.value = st.q;
  let t;
  pq.addEventListener('input', () => { clearTimeout(t); t = setTimeout(() => { st.q = pq.value.trim().slice(0, 80); n = STEP; go(); }, 150); });
  more.hidden = !(+more.dataset.left > 0);
  if (st.type !== 'packs' || st.sort !== 'return' || st.rev || st.q || st.t || st.u) go();
})();
