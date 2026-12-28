// Client-side custom purchase-price & selling-fee calculator (components/PriceCalc.astro).
// Pure local math against the product's published sellable_by values; syncs with the header bulk radio.
const fmtMoney = (v: number, sym: string) =>
  `${sym}${Math.abs(v).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

const fmtPct = (r: number) => {
  const n = Math.round(r * 1000) / 10;
  return `${n < 0 ? '−' : '+'}${Math.abs(n).toFixed(1)}%`;
};

const bulkNow = () => (document.querySelector<HTMLInputElement>('[name=bulk]:checked')?.value ?? '0');

function update(box: HTMLDetailsElement) {
  const sym = box.dataset.sym ?? '';
  const vals: Record<string, number> = JSON.parse(box.dataset.vals ?? '{}');
  const pEl = box.querySelector<HTMLInputElement>('.c-price');
  const fEl = box.querySelector<HTMLInputElement>('.c-fee');
  const out = box.querySelector<HTMLElement>('.c-out');
  if (!pEl || !fEl || !out) return;
  const price = parseFloat(pEl.value);
  const fee = Math.min(99, Math.max(0, parseFloat(fEl.value) || 0));
  const bk = bulkNow();
  const val = vals[bk] ?? vals['0'] ?? 0;
  if (!(price > 0)) {
    out.textContent = 'Enter your purchase price to see your net return (follows the bulk threshold picked at the top).';
    return;
  }
  const net = val * (1 - fee / 100);
  const diff = net - price;
  const ret = diff / price;
  const sign = diff < 0 ? '−' : '+';
  const bkNote = bk === '0' ? 'every card' : `cards ≥ ${sym}${bk}`;
  out.innerHTML =
    `Net card value${fee > 0 ? ` after ${fee}% fees` : ''} (${bkNote}): <strong>${fmtMoney(net, sym)}</strong> · ` +
    `Your return: <strong>${fmtPct(ret)}</strong> (${sign}${fmtMoney(diff, sym)}).`;
}

const boxes = [...document.querySelectorAll<HTMLDetailsElement>('details.calc')];
for (const box of boxes) {
  box.addEventListener('input', () => update(box));
  box.addEventListener('toggle', () => { if (box.open) update(box); });
  box.addEventListener('click', (e) => {
    const btn = (e.target as HTMLElement).closest<HTMLButtonElement>('button[data-fee]');
    if (!btn) return;
    const fEl = box.querySelector<HTMLInputElement>('.c-fee');
    if (fEl) { fEl.value = btn.dataset.fee ?? '0'; update(box); }
  });
}
document.addEventListener('change', (e) => {
  if ((e.target as HTMLInputElement)?.name === 'bulk') {
    for (const box of boxes) if (box.open) update(box);
  }
});
