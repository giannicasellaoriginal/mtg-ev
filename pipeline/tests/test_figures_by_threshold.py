"""DECISIONS 128: every value figure follows the bulk threshold: per market `foil_by` (foil and etched value) and
`cards_by` (expected cards priced at least t), and per slot `cards_by`, keyed like `sellable_by`; 0 is today's figure."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import build_output as O

from products import product as P
from products import world as Wd
from products.sealed_prices import FixtureSealedPrices

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = json.loads((ROOT / "pipeline" / "verify" / "golden.json").read_text(encoding="utf-8"))
KEYS = [f"{t:g}" for t in P.THRESHOLDS]


def toy_doc():
    """A deck: 2 copies of a 0.99 card, 3 of a 1.0 card, 4 of a foil at 2.0, 5 of a foil at 5.0, 1 with no price."""
    cards = {k: {"name": k, "finishes": ["foil" if k[0] == "f" else "nonfoil"]} for k in ("a", "b", "f2", "f5", "n")}
    prices = {"a": {"normal": 0.99}, "b": {"normal": 1.0}, "f2": {"foil": 2.0}, "f5": {"foil": 5.0}}
    board = [{"uuid": "a", "count": 2}, {"uuid": "b", "count": 3}, {"uuid": "f2", "count": 4, "isFoil": True},
             {"uuid": "f5", "count": 5, "isFoil": True}, {"uuid": "n", "count": 1}]
    W = {"cards": cards, "prices": {u: {"cardmarket": p, "tcgplayer": p} for u, p in prices.items()},
         "boosters": {}, "decks": {"T/D": {"mainBoard": board}}, "deck_dupes": set(), "sets": {"T": {}},
         "sealed": {"S": {"uuid": "S", "name": "Toy Deck", "setCode": "T", "contents": {"deck": [
             {"set": "t", "name": "D"}]}}}, "snapshot": {"ecb_usd_per_eur": 1.0, "prices_today_date": "2026-12-01"}}
    return P.evaluate(W, "S", None, simulate=False).doc["markets"]["cardmarket"]


def test_boundary_a_price_equal_to_the_threshold_counts():
    mk = toy_doc()
    assert mk["cards_by"] == {"0": 15.0, "1": 12.0, "2": 9.0, "5": 5.0}      # 0.99 drops at 1; 2.0 counts at 2
    assert mk["foil_by"] == {"0": 33.0, "1": 33.0, "2": 33.0, "5": 25.0}
    assert mk["sellable_by"]["1"] == 3.0 + 8.0 + 25.0                        # same rule as sellable_by
    assert sum(s["cards_by"]["2"] for s in mk["slots"]) == 9.0


@pytest.fixture(scope="module", params=["CHK-draft-pack", "MKM-play-box", "MKC-deep-clue-sea"])
def doc(request):
    W = Wd.load_fixture(ROOT / "pipeline" / "verify" / "fixtures" / "inputs.json")
    d = P.evaluate(W, GOLDEN["products"][request.param]["sealed_uuid"], FixtureSealedPrices(W), simulate=False).doc
    assert d["status"] == "ok"
    return d


def test_threshold_0_is_todays_figure_and_the_rest_never_grow(doc):
    for mk in doc["markets"].values():
        assert list(mk["foil_by"]) == KEYS and list(mk["cards_by"]) == KEYS
        assert mk["foil_by"]["0"] == pytest.approx(mk["foil_value"], abs=1e-5)
        assert mk["cards_by"]["0"] == pytest.approx(doc["expected_cards"], abs=1e-5)
        for a, b in zip(KEYS, KEYS[1:]):
            assert mk["foil_by"][b] <= mk["foil_by"][a] + 1e-9 and mk["cards_by"][b] <= mk["cards_by"][a] + 1e-9
        for t in KEYS:
            assert sum(s["cards_by"][t] for s in mk["slots"]) == pytest.approx(mk["cards_by"][t], abs=1e-4)
            assert mk["foil_by"][t] <= mk["sellable_by"][t] + 1e-5
        assert all(s["cards_by"]["0"] == pytest.approx(s["expected_cards"], abs=1e-5) for s in mk["slots"])


def test_top10_share_and_index_median_follow_the_threshold(doc):
    for mk in doc["markets"].values():
        assert list(mk["top10_share_by"]) == KEYS and mk["top10_share_by"]["0"] == pytest.approx(mk["top10_share"], abs=1e-5)
        assert all(0 <= x <= 1 + 1e-9 for x in mk["top10_share_by"].values())
    row = O.index_row(type("R", (), {"doc": doc})())["markets"]
    for m, mk in row.items():
        assert mk["shown"] is doc["markets"][m]["shown"]
        if mk["shown"]:
            assert all(f"median_{t}" in mk for t in ("1", "2", "5"))
