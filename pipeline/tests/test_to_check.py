"""DECISIONS 114: more "to check" codes (no price changes): price_far_above_value, markets_apart, foreign_language."""

from __future__ import annotations

import json

import pytest

import build_products as B
from products import price_sanity as S
from products import product as P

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
    assert S.check_price_flags(item(cm=10.0, tc=10.0 * FX * 3)) == {}                   # exactly 3x: no
    t, = S.check_price_flags(item(cm=10.0, tc=10.0 * FX * 3.5))["x"]
    assert t["code"] == "markets_apart" and t["market"] is None and t["ratio"] == 3.5
    assert "Cardmarket's €10.00 ($10.85 at the day's ECB rate) and TCGplayer's $37.99 differ 3.5-fold" in t["message"]
    assert codes(S.check_price_flags(item(cm=30.0, tc=10.0))) == [("markets_apart", None)]   # either way round
    assert S.check_price_flags(item(cm=10.0)) == {} and S.check_price_flags({"x": {**item(10.0, 99.0)["x"], "fx": None}}) == {}


def test_above_10x_apart_is_markets_disagree_so_never_reaches_the_flag():
    verdict = S.check({CM: 10.0, TC: 10.0 * FX * 11}, {CM: 5.0, TC: 5.0}, FX)
    assert {x["code"] for x in verdict.values()} == {"markets_disagree"}              # neither price is used


def test_price_flags_in_rule_order():
    got = S.price_flags(item(cm=101.0, tc=10.0))
    assert codes(got) == [("price_far_above_value", CM), ("markets_apart", None)]


def test_language_flag():
    assert S.language_flag(None, ["English"], [1.0]) is None
    assert S.language_flag("English", ["English"], [1.0]) is None
    assert S.language_flag("Japanese", ["Japanese", "Japanese"], [1.0, 2.0]) is None   # its own printings' prices
    t = S.language_flag("Japanese", ["English", "Japanese"], [3.0, 1.0])
    assert t["code"] == "foreign_language" and t["language"] == "Japanese" and t["english_share"] == 0.75
    assert t["message"].startswith("MTGJSON gives its language as Japanese, but 75% of its expected cards are English")


def test_engine_writes_foreign_language():
    W = {"cards": {"e": {"name": "E"}, "j": {"name": "J", "language": "Japanese"}},
         "prices": {u: {CM: {"normal": 1.0}, TC: {"normal": 1.0}} for u in "ej"},
         "boosters": {}, "decks": {"TOY/D": {"mainBoard": [{"uuid": "e", "count": 1}, {"uuid": "j", "count": 3}]}},
         "deck_dupes": set(), "sets": {"TOY": {}}, "snapshot": {"ecb_usd_per_eur": FX},
         "sealed": {"S": {"uuid": "S", "name": "Deck", "setCode": "TOY", "language": "Japanese",
                          "contents": {"deck": [{"set": "toy", "name": "D"}]}}}}
    d = P.evaluate(W, "S", None, simulate=False).doc
    assert [(t["code"], t["english_share"]) for t in d["to_check"]] == [("foreign_language", 0.25)]
    assert B.index_row(P.Result("S", d))["to_check"] == ["foreign_language"]
    W["sealed"]["S"]["language"] = "English"
    assert "to_check" not in P.evaluate(W, "S", None, simulate=False).doc


def test_apply_to_check_keeps_the_engines_entries(tmp_path):
    (tmp_path / "products").mkdir()
    lang = S.language_flag("Italian", ["English"], [1.0])
    d = {"id": "x", "name": "X", "set": {"code": "X"}, "category": "box", "kind": "fixed", "status": "ok",
         "to_check": [lang], "markets": {CM: {"shown": True, "value": 1.0, "sellable_by": {}, "pack_price": {"value": 50.0}}}}
    B.dump(tmp_path / "products" / "x.json", d)
    rows = [{"id": "x", "to_check": ["foreign_language"], "index_row": None,
             "parts_check": {"name": "X", "parts": [], "prices": {CM: 50.0}, "values": {CM: 1.0}, "fx": FX}}]
    assert B.apply_to_check(rows, tmp_path) == 1
    out = json.loads((tmp_path / "products" / "x.json").read_text(encoding="utf-8"))
    assert [t["code"] for t in out["to_check"]] == ["foreign_language", "price_far_above_value"]
    assert rows[0]["to_check"] == rows[0]["index_row"]["to_check"] == ["foreign_language", "price_far_above_value"]
    assert S.to_check_docs([out]) == {"x": out["to_check"]}

