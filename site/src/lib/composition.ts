// v0.7 R3b (DECISIONS 88): the product's `composition` field (DECISIONS 85, docs/product-schema.md) as one compact
// HTML string. Every word comes from the field; this file only adds odds in plain words and the list layout.
// Packs: slots, with their alternative mixes and rarity odds, then P(at least one foil) and notes.
// Composite products: one line per part; a part that is a pack opens (<details>) onto that pack's slots.

const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

/** 15 -> '15', 14.0000001 -> '14', 2.5 -> '2.5' (as the pipeline's num()). */
export const num = (x: number) => String(Math.round(x * 100) / 100);

/** 0.125 -> '1 in 8', 0.8 -> '80%', 0.157 -> '1 in 6.4' (as the pipeline's odds_phrase()). */
export const oddsPhrase = (p: number): string => {
  if (p > 0 && p <= 0.5) {
    const n = 1 / p;
    return Math.abs(n - Math.round(n)) < 0.05 || n >= 10 ? `1 in ${Math.round(n)}` : `1 in ${n.toFixed(1)}`;
  }
  const pct = p * 100;
  return pct >= 10 ? `${pct.toFixed(0)}%` : `${pct.toFixed(1)}%`;
};
/** Odds of a pack event in plain words: '1 in 8 packs', '88% of packs'. */
export const inPacks = (p: number) => { const o = oddsPhrase(p); return o.startsWith('1 in') ? `${o} packs` : `${o} of packs`; };

const cardsWord = (n: number) => (Math.round(n * 1e6) === 1e6 ? 'card' : 'cards');
const whole = (n: number) => Math.abs(n - Math.round(n)) < 1e-6;

// Rarity mix of one slot: a one-card slot gives the chance of each rarity, as a percentage from 10% up so the list
// reads evenly ("common 17%, uncommon 51%, rare 30%, mythic 1 in 46 packs"); a larger slot the expected cards of
// each rarity per pack ("on average 0.98 common, 1.02 uncommon").
const rarity = (it: any): string => {
  const r = (Object.entries(it.rarity ?? {}) as [string, number][]).filter(([, v]) => v > 0);
  if (r.length < 2) return '';
  const one = it.cards === 1;
  const s = r.map(([k, v]) => (one ? `${k} ${v >= 0.1 ? `${Math.round(v * 100)}%` : `${oddsPhrase(v)} packs`}` : `${num(v)} ${k}`)).join(', ');
  return ` <span class="muted">(${one ? '' : 'on average '}${s})</span>`;
};

const oddsList = (odds: any[] | undefined) =>
  odds?.length ? `<ul>${odds.map((o) => `<li>${esc(o.text)} <span class="muted">(${inPacks(o.p)})</span>`).join('')}</ul>` : '';

const items = (its: any[]) => its.map((it) => `<li>${esc(it.text)}${rarity(it)}${oddsList(it.odds)}`).join('');

const packTail = (pk: any) => {
  const out: string[] = [];
  if (pk.foil != null) out.push(`At least one foil card in ${inPacks(pk.foil)}.`);
  for (const n of pk.notes ?? []) out.push(esc(n));
  return out.length ? `<p class="note pc-n">${out.join(' ')}</p>` : '';
};

const count = (c: any) => (whole(c.cards) ? `${num(c.cards)} ${cardsWord(c.cards)}` : `About ${num(c.cards)} cards on average`);

const parts = (ps: any[], packs: Record<string, any>): string => ps.map((p) => {
  const text = esc(p.text.replace(/^(\d+) x /, '$1 × ')) + (p.cards === 0 && !p.odds && !p.parts ? ' (not a card, valued at 0)' : '');
  const pk = p.pack && packs[p.pack];
  if (pk) return `<li><details class="pc-d"><summary>${text}</summary><ul>${items(pk.items)}</ul>${packTail(pk)}</details>`;
  return `<li>${text}${oddsList(p.odds)}${p.parts ? `<ul>${parts(p.parts, packs)}</ul>` : ''}`;
}).join('');

/** The block's body (heading and ⓘ are in the page), or '' when the product has no usable composition. */
export const compositionHtml = (c: any): string => {
  if (!c || typeof c !== 'object') return '';
  if (Array.isArray(c.items) && c.items.length) {
    return `<p class="pc-l"><strong>${count(c)}</strong>${whole(c.cards) ? ' per pack' : ''}:</p><ul class="inside pc">${items(c.items)}</ul>${packTail(c)}`;
  }
  if (Array.isArray(c.parts) && c.parts.length) {
    return `<p class="pc-l"><strong>${count(c)}</strong>${whole(c.cards) ? ' in total' : ''}:</p><ul class="inside pc">${parts(c.parts, c.packs ?? {})}</ul>`;
  }
  return '';
};
