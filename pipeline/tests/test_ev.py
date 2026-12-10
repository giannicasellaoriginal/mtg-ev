import json
from pathlib import Path

import numpy as np
import pytest

import ev
import sources

CACHE_SET = Path(__file__).resolve().parents[1] / "cache" / "CHK.json"

# Toy pack, verified by hand:
#   sheet C (non-foil): a = 1.00, b = 3.00, equal weights -> mean 2.00
#   sheet R (non-foil): r = 10.00                          -> mean 10.00
#   config 1: 1 C + 1 R, weight 3 (p = 0.75)
#   config 2: 1 C,       weight 1 (p = 0.25)
#   E[#C] = 1, E[#R] = 0.75  ->  EV = 1 * 2 + 0.75 * 10 = 9.50
PRICES = {"a": 1.0, "b": 3.0, "r": 10.0}
TOY = ev.Booster(
    configs=[ev.PackConfig(3, {"C": 1, "R": 1}), ev.PackConfig(1, {"C": 1})],
    sheets={"C": ev.Sheet("C", False, {"a": 1, "b": 1}), "R": ev.Sheet("R", False, {"r": 1})},
)


def toy_values(prices=PRICES):
    return {s: ev.sheet_values(sh, lambda cid, foil: prices.get(cid)) for s, sh in TOY.sheets.items()}


def test_toy_pack_ev_by_hand():
    assert ev.pack_ev(TOY, toy_values()) == pytest.approx(9.5)


def test_toy_contributions_sum_to_ev():
    rows = ev.card_contributions(TOY, toy_values())
    by_id = {r["id"]: r["contribution"] for r in rows}
    assert by_id == pytest.approx({"a": 0.5, "b": 1.5, "r": 7.5})
    assert sum(by_id.values()) == pytest.approx(9.5)


def test_toy_monte_carlo_matches_analytic():
    (sim,) = ev.simulate(TOY, [toy_values()], n_packs=50_000, seed=1)
    s = ev.summarize(sim, [5], bins=10)
    assert abs(s["mean"] - 9.5) < 4 * s["stderr"]
    # Packs are worth 1, 3, 11 or 13; P(> 5) = P(config 1) = 0.75.
    assert set(np.unique(sim)) <= {1.0, 3.0, 11.0, 13.0}
    assert s["prob_exceed"]["5"] == pytest.approx(0.75, abs=0.01)
    assert sum(s["histogram"]["counts"]) == 50_000


def test_draw_without_replacement_within_sheet():
    b = ev.Booster([ev.PackConfig(1, {"C": 2})], {"C": TOY.sheets["C"]})
    (sim,) = ev.simulate(b, [toy_values()], n_packs=1000, seed=2)
    assert np.all(sim == 4.0)  # always a + b, never a + a or b + b


def test_slot_probabilities_sum_to_one_toy():
    assert TOY.config_probs().sum() == pytest.approx(1.0)
    for sv in toy_values().values():
        assert sv.probs.sum() == pytest.approx(1.0)


@pytest.mark.skipif(not CACHE_SET.exists(), reason="run build_data.py once to cache CHK.json")
def test_slot_probabilities_sum_to_one_chk():
    booster, _ = sources.parse_booster(json.loads(CACHE_SET.read_text(encoding="utf-8")))
    assert booster.config_probs().sum() == pytest.approx(1.0)
    for sh in booster.sheets.values():
        sv = ev.sheet_values(sh, lambda cid, foil: 1.0)
        assert sv.probs.sum() == pytest.approx(1.0)
    # Every configuration is a 15-card pack.
    assert all(sum(c.contents.values()) == 15 for c in booster.configs)


def test_missing_price_rule():
    prices = {"a": 1.0, "b": None, "r": 10.0}
    vals = toy_values(prices)
    assert vals["C"].missing == ["b"]
    assert vals["C"].values.tolist() == [1.0, ev.MISSING_PRICE_VALUE]
    # EV = 1 * (1 + 0) / 2 + 0.75 * 10 = 8.0
    assert ev.pack_ev(TOY, vals) == pytest.approx(8.0)
    for bad in (None, float("nan"), 0.0, -1.0):
        assert ev.apply_missing_rule(bad) == (ev.MISSING_PRICE_VALUE, True)


def test_net_value():
    assert ev.net_value(0.49, 0.50, 0.10) == 0.0
    assert ev.net_value(10.0, 0.50, 0.10) == pytest.approx(9.0)


def test_flip_card_faces_not_double_counted():
    cards = {
        "A": {"name": "X // Y", "side": "a", "otherFaceIds": ["B"]},
        "B": {"name": "X // Y", "side": "b", "otherFaceIds": ["A"]},
        "C": {"name": "Z"},
    }
    norm, fixes = sources.normalize_flip_faces({"A": 1, "B": 1, "C": 1}, cards)
    assert norm == {"A": 1, "C": 1} and fixes == 1
    norm, fixes = sources.normalize_flip_faces({"B": 1}, cards)
    assert norm == {"A": 1} and fixes == 1
