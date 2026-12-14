"""DECISIONS 113 (generalizing 109): a card price far from its own market's signals is replaced; signals, verdicts,
replacements, the Pricer, the card table and the product note."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

import build_output as O
from products import model
from products import product as P
from products import price_sanity as S
from products import spikes as SP
from products import world as Wd
from products.sealed_prices import FixtureSealedPrices

RATE = 1.0855
GUEST = "ddd19e6f-c7f0-574d-8dfd-fe9a9833f849"   # Belligerent Guest, VOW #144
ROOT = Path(__file__).resolve().parents[2]


def world(cm=None, tcg=None, faces=None):
    cm = {"normal": 9.5, "foil": 0.1} if cm is None else cm
    tcg = {"normal": 0.23, "foil": 0.27} if tcg is None else tcg
    card = {"name": "Belligerent Guest", "identifiers": {"mcmId": 582227, "tcgplayerProductId": "250000"}}
    if faces:
        card["otherFaceIds"] = faces
    return {"cards": {GUEST: card}, "snapshot": {"ecb_usd_per_eur": RATE},
            "prices": {GUEST: {k: v for k, v in (("cardmarket", cm), ("tcgplayer", tcg)) if v}}}


def sig(cm=None, tcg=None):
    return {"cardmarket": cm or {}, "tcgplayer": tcg or {}}


SPIKE = {(GUEST, "normal"): (9.5, 0.02, 1.76)}      # Cardmarket guide of 2026-12-09: trend, low, avg30


def test_verdict_boundaries():
    assert SP.verdict(9.5, 0.02, 1.76) == "above"
    assert SP.verdict(6.0, 2.0, 1.0) is None and SP.verdict(6.01, 2.0, 1.0) == "above"     # exactly 3x low: no
    assert SP.verdict(4.0, 1.0, 2.0) is None and SP.verdict(4.01, 1.0, 2.0) == "above"     # exactly 2x ref: no
    assert SP.verdict(9.5, 0.02, 9.0) is None                                              # above low only: no
    assert SP.verdict(0.02, 799, 749.99) == "below"
    assert SP.verdict(1.0, 3.0, 5.0) is None and SP.verdict(0.99, 3.0, 5.0) == "below"
    assert SP.verdict(1.0, 9.0, 1.9) is None                                               # below low only: no
    assert SP.verdict(9.5, None, 1.76) is None and SP.verdict(9.5, 0, 1.76) is None and SP.verdict(None, 1, 1) is None


def test_signals_come_from_the_price_row():
    """DECISIONS 120: the price is its market's own row, so every priced card has its signals (no same-price match);
    etched reads the `-foil` fields of an etched-only printing and the etched product's Foil row."""
    W = world(cm={"normal": 9.5, "foil": 0.2}, tcg={"normal": 0.23, "foil": 0.5, "etched": 0.9})
    W["cards"][GUEST]["identifiers"]["tcgplayerEtchedProductId"] = "250001"
    g = {582227: {"trend": 9.5, "low": 0.02, "avg30": 1.76, "trend-foil": 0.2, "low-foil": 0.1, "avg30-foil": 0.15}}
    assert SP.cm_signals(W, g) == {(GUEST, "normal"): (9.5, 0.02, 1.76), (GUEST, "foil"): (0.2, 0.1, 0.15)}
    rows = {(250000, "Normal"): {"marketPrice": 0.23, "lowPrice": 0.1, "midPrice": 0.3},
            (250000, "Foil"): {"marketPrice": 0.5, "lowPrice": 0.2, "midPrice": 0.4},
            (250001, "Foil"): {"marketPrice": 0.9, "lowPrice": 0.7, "midPrice": 1.0}}
    assert SP.tcg_signals(W, rows) == {(GUEST, "normal"): (0.23, 0.1, 0.3), (GUEST, "foil"): (0.5, 0.2, 0.4),
                                       (GUEST, "etched"): (0.9, 0.7, 1.0)}
    W = world(cm={"etched": 3.0}, tcg={})
    W["cards"][GUEST]["finishes"] = ["etched"]
    assert SP.cm_signals(W, {582227: {"trend-foil": 3.0, "low-foil": 0.5, "avg30-foil": 1.0}}) == \
        {(GUEST, "etched"): (3.0, 0.5, 1.0)}


def test_recent_sales_back_a_cardmarket_price():
    """avg7 AND avg both within 1.5x of the price: no verdict (trend is the price itself, so it does not count)."""
    W = world(cm={"normal": 1.2})
    row = {"trend": 1.2, "low": 0.3, "avg30": 0.5}
    hit = {(GUEST, "normal"): (1.2, 0.3, 0.5)}
    assert SP.cm_signals(W, {582227: {**row, "avg7": 1.04, "avg": 1.04}}) == {}          # a rise the sales follow
    assert SP.cm_signals(W, {582227: {**row, "avg7": 0.8, "avg": 1.8}}) == {}            # exactly 1.5x: backed
    assert SP.cm_signals(W, {582227: {**row, "avg7": 0.8, "avg": 0.1}}) == hit           # one of the two: a spike
    assert SP.cm_signals(W, {582227: {**row, "avg7": 0.79, "avg": 1.2}}) == hit
    assert SP.cm_signals(W, {582227: {**row, "avg7": 1.2}}) == hit                       # no avg: not backed
    W = world(cm={"normal": 9.5})                     # Belligerent Guest: avg7 7.30 agrees, avg 0.04 does not
    g = {582227: {"trend": 9.5, "low": 0.02, "avg30": 1.76, "avg1": 80, "avg7": 7.3, "avg": 0.04}}
    assert SP.cm_signals(W, g) == {(GUEST, "normal"): (9.5, 0.02, 1.76)}


def test_a_gap_under_a_quarter_is_ignored():
    W = world(cm={"normal": 0.6}, tcg={"foil": 1.0})                                    # -> its low 0.36: 0.24
    assert SP.apply(W, sig(cm={(GUEST, "normal"): (0.6, 0.36, 0.25)}))["cardmarket"] == {}
    W = world(cm={"normal": 0.6}, tcg={"normal": 0.38})                                 # -> 0.35 converted: 0.25
    assert SP.apply(W, sig(cm={(GUEST, "normal"): (0.6, 0.1, 0.25)}))["cardmarket"][f"{GUEST}:normal"]["price"] == 0.35
    W = world(cm={"normal": 0.6}, tcg={"normal": 0.39})                                 # -> 0.36: 0.24, kept
    assert SP.apply(W, sig(cm={(GUEST, "normal"): (0.6, 0.1, 0.25)}))["cardmarket"] == {}
    W = world(cm={"foil": 1.0}, tcg={"normal": 0.5})                                    # TCGplayer: the same 0.25, USD
    assert SP.apply(W, sig(tcg={(GUEST, "normal"): (0.5, 0.16, 0.24)}))["tcgplayer"][f"{GUEST}:normal"]["price"] == 0.16
    W = world(cm={"foil": 1.0}, tcg={"normal": 0.3})
    assert SP.apply(W, sig(tcg={(GUEST, "normal"): (0.3, 0.09, 0.14)}))["tcgplayer"] == {}
    W = world(cm={"normal": 0.05}, tcg={"foil": 1.0})                                           # below: floor 0.29, gap 0.24
    SP.apply(W, sig(cm={(GUEST, "normal"): (0.05, 0.29, 0.3)}))
    assert W["price_low"]["cardmarket"] == {}


def test_spike_uses_the_other_market_converted():
    W = world()
    got = SP.apply(W, sig(cm=SPIKE))
    assert got["cardmarket"] == {f"{GUEST}:normal": {"was": 9.5, "low": 0.02, "ref": 1.76, "dir": "above",
                                                     "used": "tcgplayer", "price": 0.21}} and got["tcgplayer"] == {}
    assert "normal" not in W["prices"][GUEST]["cardmarket"]
    p = model.Pricer(W, "cardmarket")
    assert p.lookup((GUEST, "normal")) == (0.21, "converted")       # 0.23 / 1.0855, the missing-price mechanism
    assert p.lookup((GUEST, "foil")) == (0.1, "own")


def test_spike_without_other_market_falls_to_the_lower_signal():
    W = world(tcg={"foil": 0.27})
    s = SP.apply(W, sig(cm=SPIKE))["cardmarket"][f"{GUEST}:normal"]
    assert s["used"] == "low" and s["price"] == 0.02
    assert model.Pricer(W, "cardmarket").lookup((GUEST, "normal")) == (0.02, "own")


LOW = {(GUEST, "normal"): (0.02, 799.0, 749.99)}   # a collapse: trend, cheapest offer, 30-day average sale


def test_collapse_is_never_raised_and_its_floor_is_the_lowest_other_signal():
    W = world(cm={"normal": 0.02}, tcg={"normal": 750.0})
    assert SP.apply(W, sig(cm=LOW))["cardmarket"] == {} and W["prices"][GUEST]["cardmarket"]["normal"] == 0.02
    assert W["price_low"]["cardmarket"] == {f"{GUEST}:normal": {"price": 0.02, "low": 799.0, "ref": 749.99,
                                                                "other": 690.93, "floor": 690.93}}
    W = world(cm={"normal": 0.02}, tcg={"foil": 1.0})                                      # no TCGplayer price
    SP.apply(W, sig(cm=LOW))
    assert W["price_low"]["cardmarket"][f"{GUEST}:normal"]["floor"] == 749.99
    W = world(cm={"normal": 0.02}, tcg={"normal": 0.01})                                   # TCGplayer sides with it
    SP.apply(W, sig(cm=LOW))
    assert W["price_low"]["cardmarket"] == {}


def test_kept_low_price_note_and_to_check_flag():
    W = world(cm={"normal": 0.02}, tcg={"normal": 750.0})
    SP.apply(W, sig(cm=LOW))
    keys, ec = [(GUEST, "normal")], np.array([1.0])
    notes, flag = SP.notes(W, "cardmarket", keys, ec, 100.0, P.SPIKE_NOTE_SHARE)          # adds 690.91: flagged
    assert [n["code"] for n in notes] == ["card_price_kept_low"] and "we keep it" in notes[0]["message"]
    assert flag == [{"code": "card_price_low", "market": "cardmarket", "value": 100.0, "added": 690.91,
                     "message": flag[0]["message"]}] and "Belligerent Guest" in flag[0]["message"]
    assert "card_price_low" in S.ENGINE_CODES
    notes, flag = SP.notes(W, "cardmarket", keys, ec, 6909.0, P.SPIKE_NOTE_SHARE)          # adds 10.0%: flagged
    assert flag
    notes, flag = SP.notes(W, "cardmarket", keys, ec, 6909.0 * 1.01, P.SPIKE_NOTE_SHARE)   # under 10%: note only
    assert len(notes) == 1 and flag == []
    assert SP.notes(W, "cardmarket", keys, ec, 69093.1, P.SPIKE_NOTE_SHARE) == ([], [])    # floor under 1%: nothing


def test_other_market_siding_with_the_price_keeps_it():
    W = world(tcg={"normal": 20.0})
    assert SP.apply(W, sig(cm=SPIKE))["cardmarket"] == {} and W["prices"][GUEST]["cardmarket"]["normal"] == 9.5
    W = world()
    SP.apply(W, sig())
    assert W["spikes"] == {"cardmarket": {}, "tcgplayer": {}} and W["prices"][GUEST]["cardmarket"]["normal"] == 9.5


def test_tcgplayer_spike_uses_cardmarket_converted_and_both_flagged_use_their_own():
    W = world(cm={"normal": 40.0}, tcg={"normal": 119.99})
    tcg = {(GUEST, "normal"): (119.99, 39.99, 40.1)}
    s = SP.apply(W, sig(tcg=tcg))["tcgplayer"][f"{GUEST}:normal"]
    assert s["used"] == "cardmarket" and s["price"] == 43.42
    assert model.Pricer(W, "tcgplayer").lookup((GUEST, "normal")) == (43.42, "converted")
    W = world(cm={"normal": 40.0}, tcg={"normal": 119.99})
    got = SP.apply(W, sig(cm={(GUEST, "normal"): (40.0, 5.0, 10.0)}, tcg=tcg))
    assert got["cardmarket"][f"{GUEST}:normal"]["price"] == 5.0 and got["tcgplayer"][f"{GUEST}:normal"]["price"] == 39.99


def test_no_face_fallback_for_a_replaced_price():
    W = world(faces=["back"])
    W["cards"]["back"] = {"name": "Back"}
    W["prices"]["back"] = {"cardmarket": {"normal": 9.5}}
    SP.apply(W, sig(cm=SPIKE))
    assert model.Pricer(W, "cardmarket").lookup((GUEST, "normal")) == (0.21, "converted")


def test_card_table_row_marks_the_replacement():
    W = world()
    SP.apply(W, sig(cm=SPIKE))
    t = O.SetTables(W)
    t.add("VOW", {"sheets": {}, "decks": {}, "keys": [(GUEST, "normal")],
                  "prices": {"cardmarket": np.array([0.21]), "tcgplayer": np.array([0.23])},
                  "sources": {"cardmarket": ["converted"], "tcgplayer": ["own"]}})
    row = t.cards[f"{GUEST}:normal"]
    assert row["converted"] == ["cardmarket"] and row["price"]["cardmarket"] == 0.21
    assert row["spike"] == {"cardmarket": W["spikes"]["cardmarket"][f"{GUEST}:normal"]}


def test_engine_value_and_product_note():
    """A spike on the top Cardmarket card of a real (fixture) product: lower value, `converted`, a product note."""
    W = Wd.load_fixture(ROOT / "pipeline" / "verify" / "fixtures" / "inputs.json")
    uuid = json.loads((ROOT / "pipeline" / "verify" / "golden.json").read_text(encoding="utf-8"))["products"][
        "MKM-play-pack"]["sealed_uuid"]
    before = P.evaluate(W, uuid, FixtureSealedPrices(W), simulate=False).doc["markets"]["cardmarket"]
    key = before["top"][0]["key"]
    cu, fin = key.rsplit(":", 1)
    p = W["prices"][cu]["cardmarket"][fin]
    W["prices"][cu].setdefault("tcgplayer", {})[fin] = round(p * RATE / 10, 2)     # TCGplayer: a tenth of it
    W["snapshot"]["ecb_usd_per_eur"] = RATE
    SP.apply(W, sig(cm={(cu, fin): (p, p / 10, p / 10)}))
    d = P.evaluate(W, uuid, FixtureSealedPrices(W), simulate=False).doc
    after = d["markets"]["cardmarket"]
    new = W["spikes"]["cardmarket"][key]["price"]
    assert after["value"] < before["value"]
    assert abs((before["value"] - after["value"]) - before["top"][0]["expected_copies"] * (p - new)) < 1e-4
    note = [n for n in d["notes"] if n["code"] == "card_price_replaced"]
    assert len(note) == 1 and note[0]["card"] == key
    assert "Cardmarket's price trend" in note[0]["message"] and "far above its own cheapest offer" in note[0]["message"]
    assert "so we use TCGplayer's price, converted" in note[0]["message"]
