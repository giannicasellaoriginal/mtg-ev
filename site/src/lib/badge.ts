// The badge for "no number" (DECISIONS 117) with its words from rules.json; its markup and other words: lib/listrow.ts.
// The browser's list (scripts/list.ts) gets the same CODES from the page (data-codes).
import { badgeHtml, type Codes } from './listrow';
import { codeOf, groupCodes } from './rules';
export { NOT_SHOWN, estPill, estimate, stageTag, struck } from './listrow';

export const nuOf = (code: string) => codeOf(code, 'not_used');
export const CODES: Codes = { nu: groupCodes('not_used'), hid: groupCodes('hidden_market'), held: groupCodes('quarantine') };
// kind: none | nu | hid | held; `cls`: the market class (e / u) in two-market rows.
export const badge = (kind: string, code = '', cls = '') => badgeHtml(CODES, kind, code, cls);
