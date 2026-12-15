"""DECISIONS 113: a TCGplayer card price far from its own signals is replaced (Cardmarket has the roof instead, 127);
signals, verdicts, replacements, the Pricer, the card table and the product note."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

import build_output as O
from products import model
from products import product as P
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


def sig(tcg=None):
    return tcg or {}


def test_verdict_boundaries():
    assert SP.verdict(9.5, 0.02, 1.76) == "above"
    assert SP.verdict(6.0, 2.0, 1.0) is None and SP.verdict(6.01, 2.0, 1.0) == "above"     # exactly 3x low: no
    assert SP.verdict(4.0, 1.0, 2.0) is None and SP.verdict(4.01, 1.0, 2.0) == "above"     # exactly 2x ref: no
    assert SP.verdict(9.5, 0.02, 9.0) is None                                              # above low only: no
    assert SP.verdict(0.02, 799, 749.99) is None                     # below: none since the floor (125)
    assert SP.verdict(9.5, None, 1.76) is None and SP.verdict(9.5, 0, 1.76) is None and SP.verdict(None, 1, 1) is None


def test_signals_come_from_the_price_row():
    """DECISIONS 120: the price is its market's own row, so every priced card has its signals; etched reads the etched
    product's Foil row."""
    W = world(tcg={"normal": 0.23, "foil": 0.5, "etched": 0.9})
    W["cards"][GUEST]["identifiers"]["tcgplayerEtchedProductId"] = "250001"
    rows = {(250000, "Normal"): {"marketPrice": 0.23, "lowPrice": 0.1, "midPrice": 0.3},
            (250000, "Foil"): {"marketPrice": 0.5, "lowPrice": 0.2, "midPrice": 0.4},
            (250001, "Foil"): {"marketPrice": 0.9, "lowPrice": 0.7, "midPrice": 1.0}}
    assert SP.signals(W, rows) == {(GUEST, "normal"): (0.23, 0.1, 0.3), (GUEST, "foil"): (0.5, 0.2, 0.4),
                                   (GUEST, "etched"): (0.9, 0.7, 1.0)}


def test_a_gap_under_a_quarter_is_ignored():
    W = world(cm={"foil": 1.0}, tcg={"normal": 0.34})                        # -> its low 0.1: 0.24, ignored
    assert SP.apply(W, sig({(GUEST, "normal"): (0.34, 0.1, 0.1)}))["tcgplayer"] == {}
    W = world(cm={"foil": 1.0}, tcg={"normal": 0.35})                        # -> 0.1: 0.25, replaced
    assert SP.apply(W, sig({(GUEST, "normal"): (0.35, 0.1, 0.1)}))["tcgplayer"][f"{GUEST}:normal"]["price"] == 0.1


def test_spike_uses_cardmarket_converted():
    W = world(cm={"normal": 40.0}, tcg={"normal": 119.99})
    s = SP.apply(W, sig({(GUEST, "normal"): (119.99, 39.99, 40.1)}))["tcgplayer"][f"{GUEST}:normal"]
    assert s == {"was": 119.99, "low": 39.99, "ref": 40.1, "dir": "above", "used": "cardmarket", "price": 43.42}
    assert "normal" not in W["prices"][GUEST]["tcgplayer"]
    assert model.Pricer(W, "tcgplayer").lookup((GUEST, "normal")) == (43.42, "converted")     # the missing-price rule


def test_spike_without_cardmarket_falls_to_the_cheapest_listing():
    W = world(cm={"foil": 1.0}, tcg={"normal": 119.99})
    s = SP.apply(W, sig({(GUEST, "normal"): (119.99, 39.99, 40.1)}))["tcgplayer"][f"{GUEST}:normal"]
    assert s["used"] == "low" and s["price"] == 39.99
    assert model.Pricer(W, "tcgplayer").lookup((GUEST, "normal")) == (39.99, "own")


def test_replacement_never_below_the_cheapest_listing():
    """DECISIONS 125: Cardmarket's price converted under the cheapest listing gives way to that listing."""
    W = world(cm={"normal": 10.0}, tcg={"normal": 119.99})                  # 10 EUR = 10.86 USD, under 39.99
    s = SP.apply(W, sig({(GUEST, "normal"): (119.99, 39.99, 40.1)}))["tcgplayer"][f"{GUEST}:normal"]
    assert s["used"] == "low" and s["price"] == 39.99


def test_cardmarket_is_never_replaced():
    W = world(cm={"normal": 9.5}, tcg={"normal": 0.23})
    SP.apply(W, sig())
    assert W["spikes"] == {"tcgplayer": {}} and W["prices"][GUEST]["cardmarket"]["normal"] == 9.5


def test_no_face_fallback_for_a_replaced_price():
    W = world(faces=["back"], cm={"normal": 40.0}, tcg={"normal": 119.99})
    W["cards"]["back"] = {"name": "Back"}
    W["prices"]["back"] = {"tcgplayer": {"normal": 119.99}}
    SP.apply(W, sig({(GUEST, "normal"): (119.99, 39.99, 40.1)}))
    assert model.Pricer(W, "tcgplayer").lookup((GUEST, "normal")) == (43.42, "converted")


def test_card_table_row_marks_the_replacement():
    W = world(cm={"normal": 40.0}, tcg={"normal": 119.99})
    SP.apply(W, sig({(GUEST, "normal"): (119.99, 39.99, 40.1)}))
    t = O.SetTables(W)
    t.add("VOW", {"sheets": {}, "decks": {}, "keys": [(GUEST, "normal")],
                  "prices": {"cardmarket": np.array([40.0]), "tcgplayer": np.array([43.42])},
                  "sources": {"cardmarket": ["own"], "tcgplayer": ["converted"]}})
    row = t.cards[f"{GUEST}:normal"]
    assert row["converted"] == ["tcgplayer"] and row["price"]["tcgplayer"] == 43.42
    assert row["spike"] == {"tcgplayer": W["spikes"]["tcgplayer"][f"{GUEST}:normal"]}


def test_engine_value_and_product_note():
    """A spike on the top TCGplayer card of a real (fixture) product: lower value, `converted`, a product note."""
    W = Wd.load_fixture(ROOT / "pipeline" / "verify" / "fixtures" / "inputs.json")
    uuid = json.loads((ROOT / "pipeline" / "verify" / "golden.json").read_text(encoding="utf-8"))["products"][
        "MKM-play-pack"]["sealed_uuid"]
    before = P.evaluate(W, uuid, FixtureSealedPrices(W), simulate=False).doc["markets"]["tcgplayer"]
    key = before["top"][0]["key"]
    cu, fin = key.rsplit(":", 1)
    p = W["prices"][cu]["tcgplayer"][fin]
    W["prices"][cu].setdefault("cardmarket", {})[fin] = round(p / RATE / 10, 2)     # Cardmarket: a tenth of it
    W["snapshot"]["ecb_usd_per_eur"] = RATE
    SP.apply(W, sig({(cu, fin): (p, p / 20, p / 20)}))
    d = P.evaluate(W, uuid, FixtureSealedPrices(W), simulate=False).doc
    after = d["markets"]["tcgplayer"]
    new = W["spikes"]["tcgplayer"][key]["price"]
    assert after["value"] < before["value"]
    assert abs((before["value"] - after["value"]) - before["top"][0]["expected_copies"] * (p - new)) < 1e-4
    note = [n for n in d["notes"] if n["code"] == "card_price_replaced"]
    assert len(note) == 1 and note[0]["card"] == key
    assert "TCGplayer's market price" in note[0]["message"] and "far above its own cheapest listing" in note[0]["message"]
    assert "so we use Cardmarket's price, converted" in note[0]["message"]
