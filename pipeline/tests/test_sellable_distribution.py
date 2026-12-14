"""DECISIONS 119: the Monte Carlo gives the sellable value's distribution at every bulk threshold, from the same draws
as the full value; threshold 0 stays the full value's figures."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from products import montecarlo as mc
from products import product as P
from products import world as Wd
from products.sealed_prices import FixtureSealedPrices

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = json.loads((ROOT / "pipeline" / "verify" / "golden.json").read_text(encoding="utf-8"))
ABOVE = [f"{t:g}" for t in P.THRESHOLDS if t > 0]


@pytest.fixture(scope="module", params=["CHK-draft-pack", "MKM-play-box", "MKC-deep-clue-sea"])
def run(request):
    """(doc, draws): draws = the simulated rows (2 x STRIDE, n) the document was summarized from."""
    W = Wd.load_fixture(ROOT / "pipeline" / "verify" / "fixtures" / "inputs.json")
    seen = {}
    real = mc.simulate

    def spy(*a, **k):
        seen["sim"] = real(*a, **k)
        return seen["sim"]
    mc.simulate = spy
    try:
        doc = P.evaluate(W, GOLDEN["products"][request.param]["sealed_uuid"], FixtureSealedPrices(W), n=20_000).doc
    finally:
        mc.simulate = real
    assert doc["status"] == "ok", doc["reasons"]
    return doc, seen["sim"][0]


def test_sellable_draws_are_below_the_full_value_and_monotone(run):
    _, sim = run
    for i in range(len(sim) // P.STRIDE):
        full, sell = sim[P.STRIDE * i], sim[P.STRIDE * i + 1: P.STRIDE * (i + 1)]
        assert np.array_equal(sell[0], full)                       # threshold 0: nothing is bulk
        assert np.all(sell[1:] <= sell[:-1] + 1e-9) and np.all(sell >= 0)


def test_threshold_0_is_the_full_value_as_before(run):
    """The top-level figures are those of the full value's draws, computed as before DECISIONS 119."""
    doc, sim = run
    for i, (m, x) in enumerate(doc["markets"].items()):
        st, full = x["mc"], sim[P.STRIDE * i]
        lo, hi = max(float(full.min()), 1e-2), max(float(full.max()), 2e-2)
        edges = np.geomspace(lo, max(hi, lo * 1.01), 51)
        counts, _ = np.histogram(np.clip(full, lo, max(hi, lo * 1.01)), bins=edges)
        assert st["hist"]["edges"] == [round(float(e), 4) for e in edges]
        assert st["hist"]["shares"] == [round(float(c) / len(full), 6) for c in counts]
        assert st["tails"] == {k: float((full > float(k)).mean()) for k in st["tails"]}
        assert (st["median"], st["p10"], st["p90"]) == (float(np.median(full)), float(np.percentile(full, 10)),
                                                         float(np.percentile(full, 90)))
        assert set(st["sellable_by"]["0"]) == {"mean", "stderr", "z", "median", "p10", "p90"}


def test_every_threshold_has_its_distribution(run):
    doc, sim = run
    for i, (m, x) in enumerate(doc["markets"].items()):
        st = x["mc"]
        lo, hi = st["sellable_hist_range"]
        assert 0.01 <= lo < hi
        edges = lo * (hi / lo) ** (np.arange(mc.HIST_BINS + 1) / mc.HIST_BINS)        # as schema: edge k
        for j, t in enumerate(P.THRESHOLDS):
            if t > 0:
                d = sim[P.STRIDE * i + 1 + j]
                counts, _ = np.histogram(np.clip(d[d > 0], lo, hi), bins=edges)
                assert st["sellable_by"][f"{t:g}"]["hist_shares"] == [round(float(c) / len(d), 4) for c in counts]
        prev = {"tails": st["tails"], "median": st["median"], "p10": st["p10"], "p90": st["p90"]}
        for t in ABOVE:
            s = st["sellable_by"][t]
            assert len(s["hist_shares"]) == mc.HIST_BINS
            assert sum(s["hist_shares"]) + st["zero_share_by"][t] == pytest.approx(1.0, abs=mc.HIST_BINS * 0.5e-4)
            assert all(s["tails"][r] <= prev["tails"][r] + 1e-4 for r in s["tails"])   # 4 decimals
            assert all(s[k] <= prev[k] + 1e-9 for k in ("median", "p10", "p90"))
            prev = s
