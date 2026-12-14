"""DECISIONS 117: a sealed price that is not used is also published in the index row, with the return it would give;
`pack_price`, `return` and `share_worth_more` stay null, and a used (warning-only) price adds nothing."""

from __future__ import annotations

from build_output import index_row
from products import product as P


def doc(market: dict) -> dict:
    return {"id": "x", "name": "X", "set": {"code": "T"}, "category": "booster_pack", "kind": "pack", "status": "ok",
            "markets": {"cardmarket": {"shown": True, "value": 12.0, "sellable_by": {}, **market}}}


def test_not_used_price_is_published_with_its_return():
    m = index_row(P.Result("x", doc({"pack_price": None, "pack_price_not_used": {"value": 8.0, "code": "illiquid2"}})))
    r = m["markets"]["cardmarket"]
    assert r["price_not_used"] == "illiquid2" and r["unused_price"] == 8.0 and r["unused_return"] == 0.5
    assert r["pack_price"] is None and r["return"] is None and r["share_worth_more"] is None


def test_used_price_has_no_unused_fields():
    pp = {"value": 6.0, "return": 1.0, "warning": {"code": "illiquid", "message": "m"}}
    r = index_row(P.Result("x", doc({"pack_price": pp})))["markets"]["cardmarket"]
    assert r["return"] == 1.0 and r["price_warning"] == "illiquid"
    assert "unused_price" not in r and "unused_return" not in r
