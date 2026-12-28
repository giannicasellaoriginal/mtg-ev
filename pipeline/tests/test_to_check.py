"""DECISIONS 114: more "to check" codes (no price changes): price_far_above_value, markets_apart."""

from __future__ import annotations

import json

import build_output as O
import build_rules as R
from products import price_sanity as S

CM, TC, FX = "cardmarket", "tcgplayer", 1.0855


def item(cm=None, tc=None, v_cm=10.0, v_tc=10.0):
    return {"x": {"name": "X", "parts": [], "prices": {CM: cm, TC: tc}, "values": {CM: v_cm, TC: v_tc}, "fx": FX}}


def codes(got):
    return [(t["code"], t["market"]) for t in got.get("x", [])]


def test_price_far_above_value():
    assert S.check_price_flags(item(cm=100.0)) == {}                                   # exactly 10x: no
    t, = S.check_price_flags(item(cm=100.01))["x"]
    assert (t["code"], t["market"], t["price"], t["value"], t["ratio"]) == ("price_far_above_value", CM, 100.01, 10.0, 10.0)
    assert t["message"].startswith("The sealed price €100.01 is 10× what its cards are worth (€10.00).")
    assert S.check_price_flags(item(cm=100.0, v_cm=0.0)) == {}                         # no card value: no verdict


def test_markets_apart_between_3_and_10():
    assert S.check_price_flags(item(cm=10.0, tc=10.0 * FX * 3, v_tc=20.0)) == {}       # exactly 3x: no
    t, = S.check_price_flags(item(cm=10.0, tc=10.0 * FX * 3.5, v_tc=20.0))["x"]
    assert t["code"] == "markets_apart" and t["market"] is None and t["ratio"] == 3.5
    assert "Cardmarket's €10.00 ($10.85 at the day's ECB rate) and TCGplayer's $37.99 differ 3.5-fold" in t["message"]
    assert codes(S.check_price_flags(item(cm=35.0, tc=10.0))) == [("markets_apart", None)]   # either way round
    assert S.check_price_flags(item(cm=10.0)) == {} and S.check_price_flags({"x": {**item(10.0, 99.0, v_tc=99.0)["x"], "fx": None}}) == {}


def test_above_10x_apart_is_markets_disagree_so_never_reaches_the_flag():
    verdict = S.check({CM: 10.0, TC: 10.0 * FX * 11}, {CM: 5.0, TC: 5.0}, FX)
    assert {x["code"] for x in verdict.values()} == {"markets_disagree"}              # neither price is used


def test_price_flags_in_rule_order():
    got = S.price_flags(item(cm=101.0, tc=20.0))
    assert codes(got) == [("price_far_above_value", CM), ("markets_apart", None)]


def test_apply_to_check_writes_the_price_flags(tmp_path):
    (tmp_path / "products").mkdir()
    d = {"id": "x", "name": "X", "set": {"code": "X"}, "category": "box", "kind": "fixed", "status": "ok",
         "markets": {CM: {"shown": True, "value": 1.0, "sellable_by": {}, "pack_price": {"value": 50.0}}}}
    O.dump(tmp_path / "products" / "x.json", d)
    rows = [{"id": "x", "to_check": [], "index_row": None,
             "parts_check": {"name": "X", "parts": [], "prices": {CM: 50.0}, "values": {CM: 1.0}, "fx": FX}}]
    assert R.apply_to_check(rows, tmp_path) == 1
    out = json.loads((tmp_path / "products" / "x.json").read_text(encoding="utf-8"))
    assert [t["code"] for t in out["to_check"]] == ["price_far_above_value"]
    assert rows[0]["to_check"] == rows[0]["index_row"]["to_check"] == ["price_far_above_value"]
    assert S.to_check_docs([out]) == {"x": out["to_check"]}
