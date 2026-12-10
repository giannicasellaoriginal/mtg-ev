"""Cardmarket's public price guide: a second, independent look at each card's Cardmarket price.

Cardmarket publishes one JSON file per game per day (MTG = price_guide_1.json). Per product it gives `trend` (the
Price Trend that MTGJSON also reports, verified 594/594 on 2026-12-10), `avg1` / `avg7` / `avg30` (average sale
price over the last 1 / 7 / 30 days, per Cardmarket's API docs), `avg`, `low`, and the same with a `-foil` suffix.
It has no sale or listing counts.

We use it for a *price agreement* indicator: for each sheet entry, how far apart its four price measures (trend and
the three sale averages) are. A wide spread means the price is noisy, which typically signals a thin market. The
indicator never changes the headline EV. See DECISIONS.md for the threshold and the terms-of-use decision.
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

GUIDE_URL = "https://downloads.s3.cardmarket.com/productCatalog/priceGuide/price_guide_1.json"
MEASURES = ("trend", "avg1", "avg7", "avg30")
SNAPSHOT_FIELDS = ("avg", "low", "trend", "avg1", "avg7", "avg30")
# An entry "disagrees" when (max - min) of its four measures exceeds this share of its trend price.
# 0.50 = the measures differ by more than half the price. Chosen on 2026-12-10 data (median spread was 0.50).
DISAGREE_THRESHOLD = 0.50


def load(path: Path) -> tuple[dict, dict[int, dict]]:
    """-> (meta {version, created_at, date}, rows by idProduct)."""
    d = json.loads(path.read_text(encoding="utf-8"))
    created = d.get("createdAt", "")
    meta = {"version": d.get("version"), "created_at": created, "date": created[:10] or None}
    return meta, {int(r["idProduct"]): r for r in d["priceGuides"]}


def measures(row: dict | None, foil: bool) -> dict[str, float] | None:
    """The four measures for one finish, or None if any is missing/zero (then no verdict is given)."""
    if not row:
        return None
    sfx = "-foil" if foil else ""
    m = {k: row.get(k + sfx) for k in MEASURES}
    if any(not v or v <= 0 for v in m.values()):
        return None
    return {k: float(v) for k, v in m.items()}


def spread(m: dict[str, float]) -> float:
    """(max - min) / trend."""
    vals = list(m.values())
    return (max(vals) - min(vals)) / m["trend"]


def card_entry(row: dict | None, foil: bool, threshold: float = DISAGREE_THRESHOLD) -> dict | None:
    m = measures(row, foil)
    if m is None:
        return None
    s = spread(m)
    return {**{k: round(v, 2) for k, v in m.items()}, "spread": round(s, 4), "disagree": s > threshold}


def summarize(card_rows: list[dict], market_key: str, ev_full: float, threshold: float = DISAGREE_THRESHOLD) -> dict:
    """EV-weighted agreement summary over full_card_list rows that carry a `cm_guide` entry.

    - disagree_share: share of the full EV (at the site's own Cardmarket price) from entries flagged as disagreeing.
    - ev_median_measure: the EV if every entry were valued at the median of its four measures instead of the
      site's price. A sensitivity check, not a replacement EV.
    """
    flagged = [r for r in card_rows if r.get("cm_guide") and r["cm_guide"]["disagree"]]
    judged = [r for r in card_rows if r.get("cm_guide")]
    ev_median = 0.0
    for r in card_rows:
        g = r.get("cm_guide")
        if g:
            ev_median += r["expected_copies"] * statistics.median(g[k] for k in MEASURES)
        else:
            ev_median += r["contributions"][market_key]  # no verdict: keep the site's own value
    flagged_ev = sum(r["contributions"][market_key] for r in flagged)
    return {
        "threshold": threshold,
        "entries_judged": len(judged),
        "entries_total": len(card_rows),
        "entries_disagree": len(flagged),
        "disagree_ev": flagged_ev,
        "disagree_share": flagged_ev / ev_full if ev_full else 0.0,
        "ev_median_measure": ev_median,
    }


def snapshot(meta: dict, rows: dict[int, dict], product_ids: set[int]) -> dict:
    """Compact daily record of the guide for our products only (never the whole file)."""
    fields = [f + sfx for sfx in ("", "-foil") for f in SNAPSHOT_FIELDS]
    return {
        "date": meta["date"],
        "created_at": meta["created_at"],
        "fields": fields,
        "products": {str(p): [rows[p].get(f) for f in fields] for p in sorted(product_ids) if p in rows},
    }
