// /sitemap.xml (F9, DECISIONS 83): the default page of each type only (home, lists, set pages incl. Secret Lair's
// pages, product pages, rankings, methodology, status). Sort and market variants (/sets/<sort>-<mkt>/, /s/<set>/<sort>/) are
// left out: they carry rel=canonical to their default (DECISIONS 84).
import { index } from '../lib/products';
import { SLD, SLD_PAGE, setHref, sets, sldHref } from '../lib/sets';
import { GROUPS, MARKETS, allHref, pagesOf, rankHref, ranking } from '../lib/rank';

const SITE = 'https://mtg-ev.pages.dev';

export function GET() {
  const paths = ['/', '/sets/', '/rank/', '/methodology/', '/status/'];
  // Rankings (DECISIONS 86): each group page per market and its full list by return (the value and price orders are
  // variants with rel=canonical to /all/).
  for (const G of GROUPS) for (const k of MARKETS) {
    paths.push(rankHref(G.key, k));
    for (let n = 1; n <= pagesOf(ranking(G.key, k).orders.return.length); n++) paths.push(allHref(G.key, k, 'return', n));
  }
  for (const s of sets().values()) {
    paths.push(setHref(s.code));
    if (s.code === SLD) for (let n = 2; n <= Math.ceil(s.rows.length / SLD_PAGE); n++) paths.push(sldHref(n));
  }
  for (const r of index.products) paths.push(`/p/${r.id}/`);
  const body = `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n`
    + paths.map((p) => `<url><loc>${SITE}${encodeURI(p)}</loc><lastmod>${index.built}</lastmod></url>`).join('\n')
    + '\n</urlset>\n';
  return new Response(body, { headers: { 'Content-Type': 'application/xml; charset=utf-8' } });
}
