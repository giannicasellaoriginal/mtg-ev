"""DECISIONS 120: a price is used only when its source states its date. An undated market is not shown
(`price_date_unknown`), contributes no converted price to the other market, and writes no history entry; with no
dated market the load fails."""

from __future__ import annotations

import pytest

import history
import inputs
from build_output import history_line
from products import product as P
from products import rules
from products.sealed_prices import SealedPrices

CM, TCG = "cardmarket", "tcgplayer"
CARD = {"finishes": ["nonfoil"], "identifiers": {"mcmId": "10", "tcgplayerProductId": "20"}}
GUIDE = {10: {"trend": 2.0, "low": 1.0, "avg30": 3.0}}
TCG_ROWS = {(20, "Normal"): {"marketPrice": 5.0, "lowPrice": 1.0}}


def world(cm_date, tcg_date):
    W = {"cards": {"u": CARD}, "prices": {}, "sets": {}, "snapshot": {"ecb_usd_per_eur": 1.0, "prices_dates": {
        CM: cm_date, TCG: tcg_date}}, "boosters": {}, "decks": {"T/D": {"mainBoard": [{"uuid": "u", "count": 10}]}},
        "deck_dupes": set(), "sealed": {"S": {"uuid": "S", "name": "Toy Deck", "setCode": "T", "contents": {
            "deck": [{"set": "t", "name": "D"}]}}}}
    W["sets"]["T"] = {}
    return W


def priced(monkeypatch, W, guide_date, updated):
    """What inputs._markets does with a guide and a last-updated of the given dates (tcgcsv rows from TCG_ROWS)."""
    monkeypatch.setattr(SealedPrices, "card_rows", lambda self: TCG_ROWS)
    sp, rows = inputs._markets(W, ({"date": guide_date}, GUIDE), updated, True)
    return sp, rows


def test_undated_cardmarket_is_not_used_nor_converted(monkeypatch):
    W = world(None, "2026-12-14")
    priced(monkeypatch, W, None, "2026-12-14T20:00:00+0000")
    assert W["prices"] == {"u": {TCG: {"normal": 5.0}}} and W["price_floor"] == {"u": {TCG: {"normal": 1.0}}}
    d = P.evaluate(W, "S", None, simulate=False).doc
    assert not d["markets"][CM]["shown"] and d["markets"][CM]["reasons"][0]["code"] == "price_date_unknown"
    assert d["markets"][TCG]["shown"] and d["markets"][TCG]["value"] == 50.0 and d["status"] == "ok"


def test_undated_tcgplayer_is_not_used_nor_converted(monkeypatch):
    W = world("2026-12-14", None)
    sp, rows = priced(monkeypatch, W, "2026-12-14", "")
    assert rows == {} and W["prices"] == {"u": {CM: {"normal": 2.0}}} and sp.prefetch([]) == 0
    d = P.evaluate(W, "S", None, simulate=False).doc
    assert not d["markets"][TCG]["shown"] and d["markets"][TCG]["reasons"][0]["code"] == "price_date_unknown"
    assert d["markets"][CM]["shown"] and d["markets"][CM]["value"] == 20.0
    assert "price_date_unknown" in rules.codes()["hidden_market"]


def test_no_dated_market_fails_the_load(monkeypatch):
    with pytest.raises(RuntimeError, match="nothing to publish"):
        priced(monkeypatch, world(None, None), None, None)


def test_sealed_price_of_an_undated_market_is_not_used(monkeypatch):
    W = world(None, "2026-12-14")
    sp, _ = priced(monkeypatch, W, None, "2026-12-14")
    p = {"identifiers": {"mcmId": "10", "tcgplayerProductId": "20"}, "setCode": "T"}
    assert sp.get(p, CM) is None
    W = world("2026-12-14", None)
    sp, _ = priced(monkeypatch, W, "2026-12-14", None)
    assert sp.get(p, TCG) is None and sp.get(p, CM)["date"] == "2026-12-14"


def test_history_never_takes_the_run_date(monkeypatch):
    W = world(None, "2026-12-14")
    priced(monkeypatch, W, None, "2026-12-14")
    line = history_line(type("R", (), {"doc": P.evaluate(W, "S", None, simulate=False).doc})(), W)
    assert line["dates"] == {CM: None, TCG: "2026-12-14"} and sorted(line["markets"]) == [TCG]
    rows = history.merge([], {**line, "dates": line["dates"], "markets": line["markets"]})
    assert [(r["date"], sorted(r["markets"])) for r in rows] == [("2026-12-14", [TCG])]
