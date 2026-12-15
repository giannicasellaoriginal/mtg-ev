// Per page type checks of check.mjs (home, /products/, product, set pages) and the badge and row checks every page gets.
import { existsSync, readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { DATA_DIR, OUT_DIR } from '../src/lib/datadir.js';
import { DATA_FILES } from '../src/lib/links.js';
import { BULK, DIST, RANK_GROUPS, checkFigures, checkPanelFigures, checkSetOrder, fail, text } from './check-lib.mjs';

// The /products/ tabs: the quick tabs of list.json, the five types, all (DECISIONS 117).
const QUICK_N = (() => { try { return JSON.parse(readFileSync(join(DIST, 'data', 'list.json'), 'utf8')).quick.length; } catch { return 0; } })();
// The last year of the old-pack note on /methodology/ (absent in data older than the rule).
const THROUGH = JSON.parse(readFileSync([DATA_DIR, OUT_DIR].map((d) => resolve(d, 'rules.json')).find(existsSync), 'utf8')).thresholds['pack_eras.MAPPED_THROUGH']?.slice(0, 4);
const N_TABS = QUICK_N + RANK_GROUPS.length + 1;

// `S`: the facts collected over the pass (check.mjs); `canon`: the page's canonical path.
export function checkPage(S, r, html, type, canon) {
  if (r === '/') {
    S.hasHome = true;
    // Home (R2): CSS market switch with figures per market (.e/.u); the headline names booster packs, links to the
    // chart it summarises and explains itself (ⓘ to the methodology).
    checkFigures(r, html);
    if (!/typical booster pack returns/.test(text(html))) fail(r, 'headline does not name "booster pack"');
    for (const c of ['e', 'u']) for (const t of BULK) if (!new RegExp(`<div class="${c}${t}">[^<]*(Today the typical booster pack returns|No \\w+ figures today: )`).test(html)) fail(r, `no typical-booster line for ${c}${t}`);
    // v0.8 sketch (DECISIONS 95): the headline numbers link to the booster-pack list they summarise, per market; one
    // tile per product type links to its list.
    for (const q of ['type=packs"', 'type=packs&amp;mkt=usd"']) if (!html.includes(`href="/products/?${q}`)) fail(r, `headline numbers do not link to the packs list (/products/?${q.replace(/"$/, '')})`);
    for (const g of RANK_GROUPS) if (!html.includes(`href="/products/?type=${g}"`)) fail(r, `no link to the ${g} list`);
    if (!/What is “typical booster pack”/.test(html)) fail(r, 'headline has no ⓘ');
    // Tiles' best 3 per market (checked against list.json below): never a product whose sealed price is not used (105).
    for (const [, c, ol] of html.matchAll(/<div class="([eu])\d?">\s*<ol class="best">([\s\S]*?)<\/ol>/g))
      for (const [, id] of ol.matchAll(/href="\/p\/([^"]+)\/"/g)) S.homeBest.push([c, id]);
    for (const [, g, n] of html.matchAll(/href="\/products\/\?type=(\w+)[^"]*">All ([\d,]+) /g)) S.homeCounts.push([g, Number(n.replace(/,/g, ''))]);
    if (!S.homeBest.length) fail(r, 'no best-3 products in the tiles');
    // Never an unusable price or return on the home page (DECISIONS 117): no struck figure, no badge.
    if (/<s[ >]|class="?nub\b|Price not used|No price\b/.test(html.replace(/<(style|script)\b[\s\S]*?<\/\1>/g, ''))) fail(r, 'a struck-through or unusable price on the home page');
    for (const [, c, body] of html.matchAll(/<div class="([eu])0">([^<]*Today the typical booster pack[\s\S]*?)<\/div>/g)) S.homePacks[c] = Number(text(body).match(/of ([\d,]+) priced packs?/)?.[1].replace(/,/g, ''));
  } else if (type === 'products' || type === 'upcoming') {
    // /products/ and /upcoming/ (DECISIONS 95, 121): market switch; type tabs (N_TABS, counts, one current); sort links (5, one
    // current); the sentence that states type, market and order; static rows that link product pages.
    S.hasProducts = true;
    checkFigures(r, html, { perT: false });
    const tabs = html.match(/<nav id="tabs"[\s\S]*?<\/nav>/)?.[0] ?? '';
    const nt = (tabs.match(/<a [^>]*data-t=/g) || []).length, ct = (tabs.match(/aria-current="page"/g) || []).length;
    if (nt !== N_TABS || ct !== 1 || (tabs.match(/<span><i class="e">[\d,]+<\/i><i class="u">[\d,]+<\/i><\/span>/g) || []).length !== nt) fail(r, `type tabs: ${nt} tabs, ${ct} current (expected ${N_TABS} with counts, 1 current)`);
    const so = html.match(/<div [^>]*id="sorts"[\s\S]*?<\/div>/)?.[0] ?? '';
    if ((so.match(/data-s=/g) || []).length !== 5 || (so.match(/aria-current="page"/g) || []).length !== 1 || !/aria-current="page">Return<span>: best first <span aria-hidden=true>⇅<\/span><span class=sr>, reverse the order</.test(so) || !/\?rev=1"/.test(so)) fail(r, 'sort links: expected 5, one current with its direction, linking to the reverse');
    const say = text(html.match(/<p id="say"[\s\S]*?<\/p>/)?.[0] ?? '');
    for (const m of ['Cardmarket', 'TCGplayer']) if (!new RegExp(`No products shown\\. Hidden: [\\d,]+ without a usable sealed price on ${m}|${type === 'upcoming' ? 'Upcoming products' : 'All products'} on ${m}, by return, best first, every card counts \\(bulk threshold [€$]0\\): [\\d,]+ ranked\\b`).test(say)) fail(r, `sentence does not state type, market (${m}), threshold and order`);
    // /products/ starts with the products without a usable sealed price hidden (DECISIONS 106).
    const rows = (html.match(/<tbody[\s\S]*?<\/tbody>/g) || []).join('');
    if (type === 'products' && (!/<input id="usable"[^>]*\schecked/.test(html) || /class="nub\b|<s[ >]/.test(rows))) fail(r, 'the first view lists a product without a usable sealed price, or the checkbox is not ticked');
    const more = html.match(/<button id="more"[^>]*>([^<]*)</);
    if (!more || !/\shidden/.test(more[0]) || /Show (0|-\d+) more/.test(more[1])) fail(r, '"Show N more" button: must start hidden and never say 0');
    // Upcoming products live on /upcoming/ only: its rows all carry the stage tag, /products/ has none.
    for (const [, id, tag] of html.matchAll(/<td><a href="(\/p\/[^"]+\/)">[^<]*<\/a>( <span class="tag g">)?/g)) {
      S.productsLinked.add(id);
      if (!!tag !== (type === 'upcoming')) fail(r, `${id}: ${tag ? 'an upcoming row on /products/' : 'a released row on /upcoming/'}`);
    }
    if (S.productsLinked.size === 0) fail(r, 'no product rows');
  } else if (type === 'product') {
    S.productRoutes.push(r);
    const figs = /class="panel mk/.test(html);
    // Upcoming (DECISIONS 121): the banner; no rank, chart, chances or shop link; every value "at least" with the pill.
    const upbox = /<div class="upbox"/.test(html), listedPage = upbox && /Contents not published yet/.test(html);
    if (figs) checkFigures(r, html, { panels: true, perT: !upbox });
    else if (!/Not available yet/.test(html) && !listedPage) fail(r, 'no market panels and no "Not available yet" reason');
    if (upbox) {
      if (!/(Not on sale yet: release|Just released \() ?\d+ \w+ \d{4}/.test(html) || !/<span class="tag g">(Upcoming|Just released)<\/span><\/h1>/.test(html)) fail(r, 'upcoming page without its banner and stage tag by the title');
      if (/Value over time|worth more than|See on (Cardmarket|TCGplayer) <span|class="big"|class="note rkl/.test(html)) fail(r, 'upcoming page shows a chart, chance, rank, market shop link or plain return');
      // The store link goes to the panel's own region: EU page for Cardmarket, US page for TCGplayer (DECISIONS 122).
      for (const [, k, href] of html.matchAll(/<a class="btn mk mk-(\w+)" href="([^"]+)"[^>]*>See on Secret Lair store/g)) if (!href.includes(k === 'cardmarket' ? '/eu/' : '/us/')) fail(r, `store link on ${k} is not its region's page: ${href}`);
      const says = (html.match(/: at least <strong>/g) || []).length, pills = (html.match(/: at least <strong>[^<]*<\/strong><span class=est>Estimate<\/span>/g) || []).length;
      if (says !== pills || (figs && !says)) fail(r, `upcoming values: ${says} "at least" figures, ${pills} with the Estimate pill`);
    }
    // Rank line (DECISIONS 86, 101): on a page with figures, one per market (.e/.u) or per market and threshold
    // (.e0 … .u5); one plain line otherwise; each links to its type's list on /products/.
    const rl = [...html.matchAll(/<p class="note rkl( ([eu])(\d?))?">([\s\S]*?)<\/p>/g)];
    if (upbox) { if (rl.length) fail(r, 'upcoming product with a rank line'); }
    else if (figs) {
      for (const c of ['e', 'u']) {
        const mine = rl.filter((x) => x[2] === c);
        if (!(mine.length === 1 && mine[0][3] === '' || mine.length === 4 && BULK.every((t) => mine.some((x) => x[3] === t)))) fail(r, `rank line for "${c}": ${mine.length} found (1 or one per threshold)`);
      }
    } else if (rl.length !== 1) fail(r, `rank line: ${rl.length} found`);
    for (const x of rl) if (!/href="\/products\/\?type=(packs|boxes|bundles|decks|collections)(&amp;mkt=usd)?"/.test(x[4])) fail(r, 'rank line without a link to its type on /products/');
    // Composition (DECISIONS 88): a product whose data file has `composition` renders the block (with its methodology
    // link); a product without it shows no block (the contents list instead), so nothing is ever written by hand.
    const df = html.split(`href="${DATA_FILES}/products/`)[1]?.split('"')[0];
    if (!df && !listedPage) fail(r, 'no link to its product data file');
    let pd = null;
    try { pd = df ? JSON.parse(readFileSync(join(DATA_DIR, 'products', decodeURI(df)), 'utf8')) : null; } catch { fail(r, `product data file ${df} unreadable`); }
    const comp = pd?.composition;
    const hasComp = comp && (comp.items?.length || comp.parts?.length);
    const block = /<section class="comp"/.test(html);
    if (hasComp && !block) fail(r, '`composition` in the data file but no composition block');
    if (!hasComp && block) fail(r, 'composition block without `composition` in the data file');
    if (block) { S.nComp++; if (!/<section class="comp"[^>]*>\s*<h2(?:(?!<\/h2>)[\s\S])*href="\/methodology\/#maths"/.test(html)) fail(r, 'composition block without its methodology link (#maths)'); }
    // Sealed price not used (DECISIONS 105): an amber box per such market at the top, before the market panels.
    if (pd && pd.status === 'ok' && !upbox) checkPanelFigures(r, html, pd.markets ?? {});
    if (!!pd?.pack_era !== /href="\/methodology\/#not-shown">Collector's note/.test(html)) fail(r, "collector's note without `pack_era`, or the other way round");
    if (pd && pd.status === 'ok') for (const [k, m] of Object.entries(pd.markets ?? {})) {
      const want = m && m.shown !== false && !(m.pack_price?.value > 0) && m.pack_price_not_used?.value > 0;
      const at = html.indexOf(`<div class="nubox mk mk-${k}"`);
      if (want && (at < 0 || at > html.indexOf('class="panel mk'))) fail(r, `${k}: sealed price not used but no warning box above the figures`);
      if (!want && at >= 0) fail(r, `${k}: warning box without a price not used`);
    }
  } else if (type === 'set' || type === 'sld') {
    // A set whose figures read the same at every threshold (or are all held back) has no per-threshold classes;
    // at least one set page must have them.
    checkFigures(r, html, { perT: false });
    if (/class="tag g"/.test(html)) fail(r, 'set page with an upcoming row');
    const upn = html.match(/>(\d+) upcoming products? in this set →</);
    if (upn && !/href="\/upcoming\/\?q=[^"]+"/.test(html)) fail(r, 'upcoming line of a set page without its /upcoming/?q= link');
    if (/class="?[eu][0125][\s">]/.test(html)) S.nSetPerT++;
    if (!/Order: /.test(text(html))) fail(r, 'list does not name its order ("Order: …")');
    if (type === 'set') checkSetOrder(r, html);
    if (canon) fail(r, `set page with rel=canonical to ${canon}`);
  }
  // Upcoming rows (DECISIONS 121, 122): value and return are "–" or "≥ …" with the Estimate pill, never a bar or struck figure.
  if (html.includes('class="tag g"'))
    for (const [row] of html.matchAll(/<tr><td>[\s\S]*?<\/tr>/g)) {
      if (!row.includes('class="tag g"') || row.includes('<summary>Not shown')) continue; // a hidden market (120) has no figures
      const cells = row.replace('</tr>', '').split('<td>'), value = cells.at(-2), ret = cells.at(-1);
      const floor = (c) => c.includes('<span class=est>Estimate</span>') && c.includes('aria-hidden=true>≥ ');
      if (!(value === '–' || floor(value)) || !(ret === '' || ret === '–' || floor(ret)) || /<s>|style=--v/.test(row)) { fail(r, `upcoming row without "≥ …" and the Estimate pill on its value and return: ${text(row).trim().slice(0, 80)}`); break; }
    }
  if (r === '/') {
    const soon = html.match(/<section class="soon"[\s\S]*?<\/section>/)?.[0] ?? '';
    if (soon && (!/href="\/upcoming\/"/.test(soon) || (soon.match(/<li>/g) || []).length > 6)) fail(r, '"Coming soon": more than 6 rows or no link to /upcoming/');
    for (const [, id] of soon.matchAll(/href="\/p\/([^"]+)\/"/g)) S.soonIds.push(id);
  }
  const nav = html.match(/<nav>([\s\S]*?)<\/nav>/)?.[1] ?? '';
  if (r === '/methodology/' && THROUGH && !html.includes(`released up to ${THROUGH}`)) fail(r, 'the old-pack note has no year, rules.json has one');
  if ([...nav.matchAll(/href="([^"]+)"/g)].map((m) => m[1]).join(' ') !== '/products/ /upcoming/ /methodology/') fail(r, 'header nav is not Products, Upcoming, Methodology');
  if (!/<footer[\s\S]*href="\/status\/"/.test(html)) fail(r, 'no link to /status/ in the footer');
  if (type === 'home' && !/<header[\s\S]*?<\/header>/.test(html)) fail(r, 'no <header>');
  // Every badge for no number (DECISIONS 105, 117): amber "⚠ Price not used: label" with a link to #not-shown; grey
  // (class g) "No price" or "Not shown: reason"; each with its ⓘ, one tip and a methodology link.
  for (const [b] of html.matchAll(/<details class="[^"]*\bnub\b[\s\S]*?<\/details>/g)) {
    const amber = !/^<details class="[^"]*\bg\b/.test(b);
    if (amber) S.nBadges++;
    const ok = /<span aria-hidden=true> ⓘ<\/span><\/summary><div class=tip role=note>\S[^<]*[\s\S]*href="\/methodology\/#[\w-]+"/.test(b)
      && (amber ? /<summary>⚠ Price not used: [A-Za-z]/.test(b) && b.includes('href="/methodology/#not-shown"') && /role=note>Sealed price not used\. \S/.test(b)
        : /<summary>(No price|Not shown: \S[^<]*)<span/.test(b));
    if (!ok) { fail(r, 'badge without its words, ⓘ, reason or methodology link: ' + b.slice(0, 160)); break; }
  }
}
