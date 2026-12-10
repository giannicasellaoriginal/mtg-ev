"""Pure expected-value and Monte Carlo maths. No I/O here, so it is easy to test.

Model
-----
A booster is a weighted list of pack *configurations* (e.g. "11 common, 3 uncommon,
1 rare" with weight 272757). Each configuration says how many cards to draw from
each *sheet*. A sheet is a weighted list of cards (all weights 1 for CHK).

Analytic EV:
    EV = sum_c P(config c) * sum_s count_{c,s} * E[value of one card from sheet s]
       = sum_s E[count_s] * (sum_k p_{s,k} * value_k)
which is the "sum over slots of the weighted average card price".
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class Sheet:
    name: str
    foil: bool
    cards: dict[str, int]  # card id -> weight


@dataclass(frozen=True)
class PackConfig:
    weight: int
    contents: dict[str, int]  # sheet name -> number of cards drawn


@dataclass(frozen=True)
class Booster:
    configs: list[PackConfig]
    sheets: dict[str, Sheet]

    def config_probs(self) -> np.ndarray:
        w = np.array([c.weight for c in self.configs], dtype=float)
        return w / w.sum()


@dataclass
class SheetValues:
    """Per-card values for one sheet in one market, with the missing-price rule applied."""

    ids: list[str]
    probs: np.ndarray  # p_{s,k}, sums to 1
    values: np.ndarray  # value used in EV (missing -> MISSING_PRICE_VALUE)
    missing: list[str] = field(default_factory=list)

    def mean(self) -> float:
        return float(self.probs @ self.values)


# Missing-price rule: a card/finish with no price in the market counts as worth this much.
MISSING_PRICE_VALUE = 0.0


def apply_missing_rule(price: float | None) -> tuple[float, bool]:
    """Return (value, was_missing). None, NaN and non-positive prices are 'missing'."""
    if price is None or not np.isfinite(price) or price <= 0:
        return MISSING_PRICE_VALUE, True
    return float(price), False


def exclude_bulk(sv: SheetValues, bulk_threshold: float) -> SheetValues:
    """Same sheet with every card priced strictly below bulk_threshold counted as 0.

    Used for "EV excluding bulk": cheap cards that are hard to sell one at a time are
    ignored. A card priced exactly at the threshold keeps its price. Missing prices are
    already 0, so they stay 0.
    """
    values = np.where(sv.values < bulk_threshold, 0.0, sv.values)
    return SheetValues(ids=sv.ids, probs=sv.probs, values=values, missing=sv.missing)


def sheet_values(sheet: Sheet, price_of) -> SheetValues:
    """price_of(card_id, foil) -> float | None."""
    ids = list(sheet.cards)
    w = np.array([sheet.cards[i] for i in ids], dtype=float)
    vals, missing = [], []
    for cid in ids:
        v, miss = apply_missing_rule(price_of(cid, sheet.foil))
        vals.append(v)
        if miss:
            missing.append(cid)
    return SheetValues(ids=ids, probs=w / w.sum(), values=np.array(vals), missing=missing)


def expected_sheet_counts(booster: Booster) -> dict[str, float]:
    """E[number of cards drawn from each sheet per pack]."""
    p = booster.config_probs()
    out: dict[str, float] = {s: 0.0 for s in booster.sheets}
    for pc, cfg in zip(p, booster.configs):
        for s, n in cfg.contents.items():
            out[s] += pc * n
    return out


def pack_ev(booster: Booster, values: dict[str, SheetValues]) -> float:
    counts = expected_sheet_counts(booster)
    return float(sum(counts[s] * values[s].mean() for s in counts if counts[s] > 0))


def card_contributions(booster: Booster, values: dict[str, SheetValues]) -> list[dict]:
    """Per (sheet, card) expected copies per pack and EV contribution. Sums to pack_ev."""
    counts = expected_sheet_counts(booster)
    rows = []
    for s, sv in values.items():
        if counts.get(s, 0) <= 0:
            continue
        for cid, p, v in zip(sv.ids, sv.probs, sv.values):
            exp_copies = counts[s] * p
            rows.append(
                {
                    "sheet": s,
                    "id": cid,
                    "foil": booster.sheets[s].foil,
                    "value": float(v),
                    "expected_copies": float(exp_copies),
                    "contribution": float(exp_copies * v),
                }
            )
    return rows


def simulate(
    booster: Booster,
    value_tables: list[dict[str, SheetValues]],
    n_packs: int,
    seed: int,
    chunk: int = 20_000,
) -> list[np.ndarray]:
    """Open n_packs packs and return pack totals, one array per value table.

    All value tables are evaluated on the SAME simulated packs (e.g. full and
    bulk-excluded values), so results are directly comparable.

    Within a pack, cards from the same sheet are drawn WITHOUT replacement using
    Efraimidis-Spirakis keys (u ** (1/w), take the k largest). For equal weights (true for
    every CHK sheet) this is exact uniform sampling without replacement, and each card's
    marginal inclusion probability equals k * p_k, so the simulated mean matches pack_ev.
    """
    rng = np.random.default_rng(seed)
    cfg_idx = rng.choice(len(booster.configs), size=n_packs, p=booster.config_probs())
    totals = [np.zeros(n_packs) for _ in value_tables]
    sheet_ids = {s: list(sh.cards) for s, sh in booster.sheets.items()}
    sheet_w = {s: np.array([sh.cards[i] for i in sheet_ids[s]], float) for s, sh in booster.sheets.items()}
    # Value arrays aligned to sheet card order.
    aligned = []
    for vt in value_tables:
        d = {}
        for s in booster.sheets:
            sv = vt[s]
            pos = {cid: i for i, cid in enumerate(sv.ids)}
            d[s] = sv.values[[pos[c] for c in sheet_ids[s]]]
        aligned.append(d)

    for ci, cfg in enumerate(booster.configs):
        packs = np.flatnonzero(cfg_idx == ci)
        for start in range(0, len(packs), chunk):
            rows = packs[start : start + chunk]
            for s, k in cfg.contents.items():
                if k <= 0:
                    continue
                w = sheet_w[s]
                if k > len(w):
                    raise ValueError(f"sheet {s} has {len(w)} cards, cannot draw {k} without replacement")
                keys = rng.random((len(rows), len(w))) ** (1.0 / w)
                picks = np.argpartition(-keys, k - 1, axis=1)[:, :k]
                for t, d in zip(totals, aligned):
                    t[rows] += d[s][picks].sum(axis=1)
    return totals


def summarize(sim: np.ndarray, thresholds: list[float], bins: int = 50) -> dict:
    """Mean, median, P10/P90, P(value = 0), P(value > t), and a log-spaced histogram."""
    lo = max(float(sim.min()), 1e-3)
    hi = float(sim.max())
    edges = np.geomspace(lo, hi, bins + 1)
    counts, _ = np.histogram(np.clip(sim, lo, hi), bins=edges)
    n = len(sim)
    return {
        "n": n,
        "mean": float(sim.mean()),
        "std": float(sim.std(ddof=1)),
        "stderr": float(sim.std(ddof=1) / np.sqrt(n)),
        "median": float(np.median(sim)),
        "p10": float(np.percentile(sim, 10)),
        "p90": float(np.percentile(sim, 90)),
        "prob_zero": float((sim == 0).mean()),
        "prob_exceed": {f"{t:g}": float((sim > t).mean()) for t in thresholds},
        "histogram": {"scale": "log", "edges": edges.tolist(), "counts": counts.tolist()},
    }
