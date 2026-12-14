"""DECISIONS 124: a market's sealed price is never lower than that market's cheapest current offer, no exceptions; the
lift comes first and every other rule judges the lifted price. Nothing in the data marks the lift."""

from __future__ import annotations

import json
from pathlib import Path

from build_output import index_row
from products import price_sanity as S
from products import product as P
from products import rules
from products import world as Wd
from products.sealed_prices import FixtureSealedPrices

CM, TC = "cardmarket", "tcgplayer"
ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "pipeline" / "verify" / "fixtures" / "inputs.json"
GOLDEN = json.loads((ROOT / "pipeline" / "verify" / "golden.json").read_text(encoding="utf-8"))


def test_lift_to_the_cheapest_offer():
    # LEA Alpha Booster Pack, Cardmarket 2026-12-11: trend 2,500, cheapest offer 44,000 -> used at 44,000
    assert S.lift({"value": 2500.0, "low": 44000.0, "avg": None}) == {"value": 44000.0, "low": 44000.0, "avg": None}
    assert S.lift({"value": 10.0, "low": 4.0}) == {"value": 10.0, "low": 4.0}   # an offer below: price unchanged
    assert S.lift({"value": 10.0, "low": None}) == {"value": 10.0, "low": None}  # no offer: no_offer judges it
    assert S.lift({"value": 10.0}) == {"value": 10.0} and S.lift(None) is None


def test_other_rules_judge_the_lifted_price():
    # LEA Alpha Starter Deck: a 0.02 placeholder trend, cheapest offer 82,999.95 -> used at the offer, no exception
    p = S.lift({"value": 0.02, "low": 82999.95})["value"]
    assert S.check({CM: p}, {CM: 500.0}, 1.1, {CM: {"low": 82999.95}}) == {}
    assert "illiquid" not in json.dumps(rules.codes()) and "MAX_LOW_PER_PRICE" not in json.dumps(rules.thresholds())


def test_engine_uses_the_lifted_price_and_marks_nothing():
    W = Wd.load_fixture(FIXTURE)
    uuid = GOLDEN["products"]["MKM-play-pack"]["sealed_uuid"]

    class Thin(FixtureSealedPrices):
        def get(self, product, market):
            pp = super().get(product, market)
            return {**pp, "low": pp["value"] * 4} if pp and market == CM else pp

    trend = FixtureSealedPrices(W).get(W["sealed"][uuid], CM)["value"]
    d = P.evaluate(W, uuid, Thin(W), simulate=False).doc
    pp = d["markets"][CM]["pack_price"]
    assert pp["value"] == pp["low"] == trend * 4
    assert pp["return"] == (d["markets"][CM]["value"] - trend * 4) / (trend * 4)
    assert set(pp) == set(FixtureSealedPrices(W).get(W["sealed"][uuid], CM)) | {"return", "share_worth_more",
                                                                                "share_worth_more_by"}
    assert index_row(P.Result("x", d))["markets"][CM]["pack_price"] == trend * 4
