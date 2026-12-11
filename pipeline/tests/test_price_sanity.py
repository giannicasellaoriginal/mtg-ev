"""Sealed-price sanity gate (DECISIONS 87, 97): the rules, their use in the engine, and the invariant that no published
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


# --- DECISIONS 97: no offers, price below its parts -----------------------------------------------------------------
def test_no_offers():
    # DDT Goblins Deck, 2026-12-11: trend 3.01, no low, no avg (cards worth 27.89) -> +827% before the rule
    f = {CM: {"low": None, "avg": None}}
    got = S.check({CM: 3.01, TC: None}, {CM: 27.89}, 1.0855, f)
    assert got[CM]["code"] == "no_offers" and "€3.01" in got[CM]["message"]
    assert got[CM]["message"].startswith("not used: ")
    assert codes({CM: 3.01, TC: None}, {CM: 27.89}) == {}                             # facts unknown: no verdict
    assert S.check({CM: 3.01}, {CM: 27.89}, 1.1, {CM: {"low": None}}) == {}          # avg unknown: no verdict
    assert S.check({CM: 2.9}, {CM: 21.24}, 1.1, {CM: {"low": 4.95, "avg": 5}}) == {}   # offers exist (Salvat)
    assert S.check({CM: 79.95}, {CM: 326.7}, 1.1, {CM: {"low": 289.9, "avg": None}}) == {}  # an offer: not this rule
    assert S.check({CM: 24.54}, {CM: 86.88}, 1.1, {CM: {"low": None, "avg": 30.0}}) == {}   # an average: not this rule
    assert S.check({TC: 3.0}, {TC: 11.5}, 1.1, {TC: {"low": None, "avg": None}}) == {}       # Cardmarket only
    # an earlier rule wins; a price failing no_offers is not cross-checked with the other market
    assert S.check({CM: 0.02}, {CM: 5.0}, 1.1, {CM: {"low": None, "avg": None}})[CM]["code"] == "price_under_1"
    got = S.check({CM: 3.0, TC: 300.0}, {CM: 5.0, TC: 5.0}, 1.0, {CM: {"low": None, "avg": None}})
    assert {m: x["code"] for m, x in got.items()} == {CM: "no_offers"}


def parts_items(box, pair, box_value, n=6):
    return {"ddj-display": {"parts": [(n, "ddj-pair")], "prices": {CM: box}, "values": {CM: box_value}},
            "ddj-pair": {"parts": [], "prices": {CM: pair}, "values": {CM: 54.0}}}


def test_price_below_parts():
    # DDJ Display, 2026-12-11: 79.95 for 6 Izzet vs. Golgari at 34.15 (204.90), cards worth 326.70 -> +309% before
    got = S.check_parts(parts_items(79.95, 34.15, 326.7))
    assert list(got) == ["ddj-display"] and got["ddj-display"][CM]["code"] == "price_below_parts"
    msg = got["ddj-display"][CM]["message"]
    assert msg.startswith("not used: ") and "€79.95" in msg and "€204.90" in msg and "€326.70" in msg and "6 sealed" in msg
    assert S.check_parts(parts_items(102.45, 34.15, 326.7)) == {}            # exactly half: allowed
    assert S.check_parts(parts_items(102.44, 34.15, 326.7)) != {}
    assert S.check_parts(parts_items(79.95, 34.15, 79.95)) == {}              # not under its cards' value: allowed
    assert S.check_parts(parts_items(79.95, None, 326.7)) == {}              # a part without a usable price: no check
    items = parts_items(79.95, 34.15, 326.7)
    items["ddj-display"]["parts"].append((1, None))                            # a part that is not evaluated
    assert S.check_parts(items) == {}
    one = S.check_parts(parts_items(10.0, 34.15, 50.0, n=1))["ddj-display"][CM]["message"]
    assert "the 1 sealed product inside sells for" in one


def test_parts_rule_in_written_docs(tmp_path):
    """build_products.apply_parts_rule: the container's file, index row, history line and not-used list change."""
    import history
    pp = {"value": 79.95, "measure": "Price Trend", "low": 289.9, "avg": None, "date": "2026-12-11",
          "source": "Cardmarket price guide", "source_url": "u", "return": 3.09, "share_worth_more": 1.0,
          "share_worth_more_by": {"0": 1.0}}
    mk = {"shown": True, "value": 326.7, "sellable_by": {"2": 300.0}, "pack_price": pp}
    doc = {"id": "ddj-display", "name": "Duel Decks: Izzet vs. Golgari Display", "set": {"code": "DDJ"},
           "category": "deck_box", "kind": "fixed", "status": "ok", "markets": {CM: mk},
           "parts": [{"count": 6, "id": "ddj-pair"}]}
    (tmp_path / "products").mkdir()
    B.dump(tmp_path / "products" / "ddj-display.json", doc)
    line = {"date": "2026-12-11", "source": "daily", "markets": {CM: {"value": 326.7, "pack_price": 79.95}}}
    history.upsert(tmp_path / "history" / "ddj-display.jsonl", line)
    rows = [{"id": "ddj-display", "prices_not_used": [], "history_line": line, "index_row": None,
             "parts_check": {"parts": [(6, "ddj-pair")], "prices": {CM: 79.95}, "values": {CM: 326.7}}},
            {"id": "ddj-pair", "prices_not_used": [], "history_line": None, "index_row": None,
             "parts_check": {"parts": [], "prices": {CM: 34.15}, "values": {CM: 54.0}}}]
    assert B.apply_parts_rule(rows, tmp_path) == 1
    d = json.loads((tmp_path / "products" / "ddj-display.json").read_text(encoding="utf-8"))
    nu = d["markets"][CM]["pack_price_not_used"]
    assert d["markets"][CM]["pack_price"] is None and nu["code"] == "price_below_parts" and nu["value"] == 79.95
    assert not {"return", "share_worth_more", "share_worth_more_by"} & set(nu)
    assert rows[0]["prices_not_used"] == [{"market": CM, "code": "price_below_parts", "value": 79.95}]
    r = rows[0]["index_row"]["markets"][CM]
    assert r["price_not_used"] == "price_below_parts" and r["pack_price"] is None and r["return"] is None
    assert history.read(tmp_path / "history" / "ddj-display.jsonl")[-1]["markets"][CM]["pack_price"] is None
    assert rows[1]["index_row"] is None                                        # the part is untouched
    assert S.check_docs([d, {"id": "ddj-pair", "markets": {CM: {"value": 54.0, "pack_price": {"value": 34.15}}}}]) \
        == {"ddj-display": {CM: S.check_parts(parts_items(79.95, 34.15, 326.7))["ddj-display"][CM]}}


def test_sealed_parts_from_mtgjson_contents():
    W = {"sealed": {"box": {"contents": {"sealed": [{"uuid": "a", "count": 6}, {"uuid": "zz"}], "pack": [{}]}},
                    "a": {"contents": {"deck": [{}]}}}}
    assert B.sealed_parts(W, "box", {"box": "x-box", "a": "x-a"}) == [{"count": 6, "id": "x-a"},
                                                                     {"count": 1, "id": None}]
    assert B.sealed_parts(W, "a", {}) == []


# --- invariant on the written output --------------------------------------------------------------------------------
def output_docs():
    for f in sorted(glob.glob(str(OUT / "products" / "*.json"))):
        yield json.loads(Path(f).read_text(encoding="utf-8"))


def test_no_published_return_from_a_failing_price():
    docs = list(output_docs())
    assert docs
    rows = {r["id"]: r for r in json.loads((OUT / "index.json").read_text(encoding="utf-8"))["products"]}
    every = S.check_docs(docs)
    for d in docs:
        failing = every.get(d["id"], {})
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
