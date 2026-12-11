"""Sealed-price sanity gate (DECISIONS 87): the rules, their use in the engine, and the invariant that no published
return comes from a price that fails them."""

from __future__ import annotations

import glob
import json
from pathlib import Path

import pytest

import build_products as B
from products import price_sanity as S
from products import product as P
from products import world as Wd
from products.sealed_prices import FixtureSealedPrices

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "pipeline" / "verify" / "fixtures" / "inputs.json"
GOLDEN = json.loads((ROOT / "pipeline" / "verify" / "golden.json").read_text(encoding="utf-8"))
OUT = ROOT / "data" / "out"
CM, TC = "cardmarket", "tcgplayer"


def codes(prices, values, fx=1.1):
    return {m: x["code"] for m, x in S.check(prices, values, fx).items()}


# --- the rules ------------------------------------------------------------------------------------------------------
def test_floor():
    assert codes({CM: 0.02, TC: None}, {CM: 9976.24}) == {CM: "price_under_1"}      # LEA Alpha Starter Deck
    assert codes({CM: 0.99, TC: None}, {CM: 0.5}) == {CM: "price_under_1"}
    assert codes({CM: 1.0, TC: None}, {CM: 0.5}) == {}
    assert codes({CM: None, TC: 0.5}, {TC: 0.1}) == {TC: "price_under_1"}


def test_far_below_value():
    assert codes({CM: 1000.0, TC: None}, {CM: 135425.6}) == {CM: "price_far_below_value"}   # LEA booster box
    assert codes({CM: 10.0, TC: None}, {CM: 100.0}) == {CM: "price_far_below_value"}      # exactly 10x
    assert codes({CM: 10.0, TC: None}, {CM: 99.99}) == {}
    assert codes({CM: 10.0, TC: None}, {CM: 0.01}) == {}       # price far above value: collector premium, allowed


def test_markets_disagree():
    # KTK Intro Packs (Set of 5): EUR 9.99 vs USD 299.99 at 1.0855 -> 27.7x apart: neither is used
    got = S.check({CM: 9.99, TC: 299.99}, {CM: 70.96, TC: 93.27}, 1.0855)
    assert {m: x["code"] for m, x in got.items()} == {CM: "markets_disagree", TC: "markets_disagree"}
    assert "28-fold" in got[CM]["message"] and got[CM]["message"] == got[TC]["message"]
    assert codes({CM: 10.0, TC: 100.0}, {CM: 5, TC: 5}, 1.0) == {}           # exactly 10x apart: allowed
    assert codes({CM: 10.0, TC: 100.01}, {CM: 5, TC: 5}, 1.0) == {CM: "markets_disagree", TC: "markets_disagree"}
    assert codes({CM: 100.01, TC: 10.0}, {CM: 5, TC: 5}, 1.0) == {CM: "markets_disagree", TC: "markets_disagree"}
    assert codes({CM: 10.0, TC: 100.01}, {CM: 5, TC: 5}, None) == {}         # no FX: no cross-check


def test_cross_check_only_between_prices_that_pass():
    # M14 Booster Battle Pack: CM 0.02 fails the floor; TCG 19.99 is not compared with it and stays
    assert codes({CM: 0.02, TC: 19.99}, {CM: 7.96, TC: 11.21}, 1.0855) == {CM: "price_under_1"}


def test_messages_are_plain_and_name_the_numbers():
    m = S.check({CM: 0.02, TC: None}, {CM: 9976.24}, 1.1)[CM]["message"]
    assert m.startswith("not used: ") and "€0.02" in m
    m = S.check({CM: 10.0, TC: None}, {CM: 126.19}, 1.1)[CM]["message"]
    assert "€10.00" in m and "€126.19" in m


# --- in the engine --------------------------------------------------------------------------------------------------
class FakePrices(FixtureSealedPrices):
    def __init__(self, W, override):
        super().__init__(W)
        self.override = override

    def get(self, product, market):
        pp = super().get(product, market)
        if pp and market in self.override:
            pp = {**pp, "value": self.override[market]}
        return pp


@pytest.fixture(scope="module")
def W():
    return Wd.load_fixture(FIXTURE)


def test_engine_drops_return_keeps_value(W):
    uuid = GOLDEN["products"]["MKM-play-pack"]["sealed_uuid"]
    ok = P.evaluate(W, uuid, FixtureSealedPrices(W), n=2000).doc
    bad = P.evaluate(W, uuid, FakePrices(W, {CM: 0.02}), n=2000).doc
    assert ok["status"] == bad["status"] == "ok"
    cm, cm0 = bad["markets"][CM], ok["markets"][CM]
    assert cm["pack_price"] is None
    assert cm["pack_price_not_used"]["code"] == "price_under_1" and cm["pack_price_not_used"]["value"] == 0.02
    assert "return" not in cm["pack_price_not_used"] and "share_worth_more" not in cm["pack_price_not_used"]
    assert cm["value"] == cm0["value"] and cm["sellable_by"] == cm0["sellable_by"]       # card value untouched
    assert bad["markets"][TC]["pack_price"] == ok["markets"][TC]["pack_price"]           # other market untouched
    row = B.index_row(P.Result(bad["id"], bad))
    assert row["markets"][CM]["price_not_used"] == "price_under_1"
    assert row["markets"][CM]["pack_price"] is None and row["markets"][CM]["return"] is None
    assert "price_not_used" not in row["markets"][TC]


def test_engine_markets_disagree(W):
    uuid = GOLDEN["products"]["MKM-play-pack"]["sealed_uuid"]
    d = P.evaluate(W, uuid, FakePrices(W, {CM: 4.0, TC: 500.0}), simulate=False).doc
    assert d["markets"][CM]["pack_price"] is None and d["markets"][TC]["pack_price"] is None
    assert {d["markets"][m]["pack_price_not_used"]["code"] for m in (CM, TC)} == {"markets_disagree"}


# --- invariant on the written output --------------------------------------------------------------------------------
def output_docs():
    for f in sorted(glob.glob(str(OUT / "products" / "*.json"))):
        yield json.loads(Path(f).read_text(encoding="utf-8"))


def test_no_published_return_from_a_failing_price():
    docs = list(output_docs())
    assert docs
    rows = {r["id"]: r for r in json.loads((OUT / "index.json").read_text(encoding="utf-8"))["products"]}
    for d in docs:
        failing = S.check_doc(d)
        for m, x in d["markets"].items():
            assert (m in failing) == bool(x.get("pack_price_not_used")), (d["id"], m)
            if m in failing:
                assert x.get("pack_price") is None, (d["id"], m)
                assert x["pack_price_not_used"]["code"] == failing[m]["code"], (d["id"], m)
                r = rows[d["id"]]["markets"][m]
                assert r["pack_price"] is None and r["return"] is None and r["share_worth_more"] is None
            pp = x.get("pack_price")
            if pp:
                assert pp["value"] >= S.MIN_PRICE and m not in failing, (d["id"], m)
