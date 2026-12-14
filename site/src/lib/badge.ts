// The one badge for "no number" (DECISIONS 117): no sealed price (grey), a sealed price not used (amber, with the price
// and its return struck through), a market not shown or a product held back (grey). Words from rules.json (lib/rules.ts)
// and the few UI words below; public/products.js gets BADGE as data-badge and fills the same templates.
import { codeOf, groupCodes } from './rules';
const M = '/methodology/#';
export const NU_HREF = M + 'price-sanity';
export const nuOf = (code: string) => codeOf(code, 'not_used', 'warning');
const more = (id: string, text: string) => `<a class=more href="${M}${id}">${text} →</a>`;
// kind: s = fixed summary, or pre + the code's label (without its parenthesis); t = tip ({why} = the code's why, else label).
export const BADGE = {
  tpl: '<details class="nub{g}{c}" name=info><summary>{s}<span aria-hidden=true> ⓘ</span></summary><div class=tip role=note>{t}</div></details>',
  struck: '<s{c}>{x}<span class=sr> (not used)</span></s>',
  estWord: 'Estimate',
  tag: '<span class="tag g">{s}</span>',
  stages: { upcoming: 'Upcoming', just_released: 'Just released' } as Record<string, string>,
  est: '<span class=sr>at least </span><span aria-hidden=true>≥ </span>{x}<span class=est>{w}</span>',
  kinds: {
    none: { s: 'No price', g: ' g', t: `No sealed price on this market today, so no return is shown. ${more('pack-price', 'How sealed prices work')}` },
    nu: { pre: '⚠ Price not used: ', g: '', dflt: 'not a real price', t: `Sealed price not used. {why} ${more('price-sanity', 'Which prices are not used')}` },
    hid: { pre: 'Not shown: ', g: ' g', dflt: 'not enough reliable prices', t: `Not shown on this market: {why}. ${more('hidden-markets', "When a market isn't shown")}` },
    held: { pre: 'Not shown: ', g: ' g', dflt: 'failed an automatic check', t: `Held back by an automatic check: {why}. ${more('quarantine', 'Products held back')}` },
  } as Record<string, { s?: string; pre?: string; g: string; dflt?: string; t: string }>,
  codes: { nu: groupCodes('not_used', 'warning'), hid: groupCodes('hidden_market'), held: groupCodes('quarantine') } as Record<string, Record<string, { label: string; why: string }>>,
};
const fill = (tpl: string, v: Record<string, string>) => tpl.replace(/\{(\w+)\}/g, (_, k) => v[k] ?? '');
const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
// kind: none | nu | hid | held; `cls`: the market class (e / u) in two-market rows.
export function badge(kind: string, code = '', cls = '') {
  const k = BADGE.kinds[kind], c = BADGE.codes[kind]?.[code] ?? { label: code.replace(/_/g, ' '), why: '' };
  const label = esc(c.label || k.dflt || '');
  return fill(BADGE.tpl, { g: k.g, c: cls ? ' ' + cls : '', s: k.s ?? k.pre + label.replace(/\s*\(.*$/, ''), t: fill(k.t, { why: esc(c.why || c.label || k.dflt || '') }) });
}
// A price or return not used, struck through with an accessible "not used"; `cls`: the market class of a two-market row.
export const struck = (x: string, cls = '') => fill(BADGE.struck, { x, c: cls ? ` class=${cls}` : '' });
// An upcoming product's value: "at least" in words (screen readers), "≥" and the Estimate pill (never a plain number).
export const estimate = (x: string) => fill(BADGE.est, { x, w: BADGE.estWord });
// The grey tag by the name of an upcoming product: its stage in words (DECISIONS 121).
export const stageTag = (stage: string) => fill(BADGE.tag, { s: BADGE.stages[stage] ?? stage });
