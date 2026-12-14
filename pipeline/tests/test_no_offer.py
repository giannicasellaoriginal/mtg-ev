"""DECISIONS 123: a sealed price with no cheapest current offer on its market (`low` null) is not used (`no_offer`):
struck through, no return or rank there, and not a usable price for the just-released move rule (121)."""

from __future__ import annotations

import json
from pathlib import Path

from build_output import index_row
from products import price_sanity as S
from products import product as P
from products import upcoming
from products import world as Wd
from products.sealed_prices import FixtureSealedPrices

CM, TC = "cardmarket", "tcgplayer"
ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "pipeline" / "verify" / "fixtures" / "inputs.json"
GOLDEN = json.loads((ROOT / "pipeline" / "verify" / "golden.json").read_text(encoding="utf-8"))


def test_no_offer_is_not_used():
    # DDT Goblins Deck, 2026-12-11: trend 3.01, no low, no avg (cards worth 27.89) -> +827% before the rule
    got = S.check({CM: 3.01, TC: None}, {CM: 27.89}, 1.0855, {CM: {"low": None, "avg": None}})
    assert got[CM]["code"] == "no_offer" and "€3.01" in got[CM]["message"]
    assert got[CM]["message"].startswith("not used: no one is selling it on Cardmarket right now")
    assert S.split(got) == (got, {})
    assert S.check({CM: 3.01}, {CM: 27.89}, 1.1, {CM: {"avg": None}}) == {}          # low unknown: no verdict
    # NCC Maestros Massacre (minimal packaging): no offer today, an average of 37.81 -> not used all the same
    assert S.check({CM: 37.81}, {CM: 79.8}, 1.1, {CM: {"low": None, "avg": 37.81}})[CM]["code"] == "no_offer"
    assert S.check({CM: 2.9}, {CM: 21.24}, 1.1, {CM: {"low": 4.95, "avg": 5}}) == {}   # offers exist (Salvat)
    got = S.check({TC: 3.0}, {TC: 11.5}, 1.1, {TC: {"low": None}})                    # both markets
    assert got[TC]["code"] == "no_offer" and "TCGplayer" in got[TC]["message"] and "market price" in got[TC]["message"]
    # an earlier rule wins
    assert S.check({CM: 0.02}, {CM: 5.0}, 1.1, {CM: {"low": None, "avg": None}})[CM]["code"] == "price_under_1"
    # still cross-checked (conservative): KTK Intro Packs Set of 5, Cardmarket 9.99 with no offer vs TCGplayer 299.99
    got = S.check({CM: 9.99, TC: 299.99}, {CM: 5.0, TC: 5.0}, 1.0, {CM: {"low": None, "avg": None}})
    assert {m: x["code"] for m, x in got.items()} == {CM: "markets_disagree", TC: "markets_disagree"}
    got = S.check({CM: 3.0, TC: 4.0}, {CM: 5.0, TC: 5.0}, 1.0, {CM: {"low": None, "avg": None}})
    assert {m: x["code"] for m, x in got.items()} == {CM: "no_offer"}


def test_engine_no_offer_is_not_used_and_not_usable():
    W = Wd.load_fixture(FIXTURE)
    uuid = GOLDEN["products"]["MKM-play-pack"]["sealed_uuid"]

    class NoOffer(FixtureSealedPrices):
        def get(self, product, market):
            pp = super().get(product, market)
            return {**pp, "low": None} if pp and market == CM else None

    d = P.evaluate(W, uuid, NoOffer(W), simulate=False).doc
    mk = d["markets"][CM]
    assert mk["pack_price"] is None and mk["pack_price_not_used"]["code"] == "no_offer"
    assert index_row(P.Result("x", d))["markets"][CM]["price_not_used"] == "no_offer"
    assert not upcoming.has_usable_price(d)          # DECISIONS 121: a just released product would stay on the page
