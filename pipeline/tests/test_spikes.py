"""Cardmarket sale spikes (DECISIONS 109): detection, replacement by TCGplayer (or `low`), the Pricer, card table."""

from __future__ import annotations

import numpy as np

import build_products as B
from products import model
from products import spikes as SP

RATE = 1.0855
GUEST = "ddd19e6f-c7f0-574d-8dfd-fe9a9833f849"   # Belligerent Guest, VOW #144


def guide_row(**kw):
    return {"idProduct": 582227, **kw}


def world(cm=None, tcg=None, mcm=582227, faces=None):
    cm = {"normal": 9.5, "foil": 0.1} if cm is None else cm
    tcg = {"normal": 0.23, "foil": 0.27} if tcg is None else tcg
    prices = {GUEST: {k: v for k, v in (("cardmarket", cm), ("tcgplayer", tcg)) if v}}
    card = {"name": "Belligerent Guest", "number": "144", "setCode": "VOW", "rarity": "common",
            "identifiers": {"mcmId": mcm} if mcm else {}}
    if faces:
        card["otherFaceIds"] = faces
    return {"cards": {GUEST: card}, "prices": prices, "snapshot": {"ecb_usd_per_eur": RATE}}


# Cardmarket price guide row of 2026-12-09
ROW = {582227: guide_row(trend=9.5, low=0.02, avg30=1.76, avg1=80, avg7=7.3, avg=0.04,
                         **{"trend-foil": 0.1, "low-foil": 0.02, "avg30-foil": 0.13})}


def test_verdict_boundaries():
    assert SP.verdict(9.5, 0.02, 1.76, 80, 7.3)
    assert not SP.verdict(9.5, 0.02, 1.76)                # no recent sale above the month: no
    assert not SP.verdict(9.5, 0.02, 1.76, 3.0, 3.5)      # 1- and 7-day averages within 2x avg30: no
    assert SP.verdict(9.5, 0.02, 1.76, None, 3.6)         # the 7-day average alone shows it
    assert not SP.verdict(6.0, 2.0, 1.0, 9, 9)            # exactly 3x low: no
    assert SP.verdict(6.01, 2.0, 1.0, 9, 9)
    assert not SP.verdict(4.0, 1.0, 2.0, 9, 9)            # exactly 2x avg30: no
    assert SP.verdict(4.01, 1.0, 2.0, 9, 9)
    assert not SP.verdict(9.5, 0.02, 9.0, 80, 80)         # far above low only (a junk listing): no
    assert not SP.verdict(9.5, None, 1.76) and not SP.verdict(9.5, 0.02, None) and not SP.verdict(9.5, 0, 1.76)


def test_belligerent_guest_uses_tcgplayer_converted():
    W = world()
    got = SP.apply(W, ROW)
    assert list(got) == [f"{GUEST}:normal"]               # the foil (0.10 vs avg30 0.13) is no spike
    s = got[f"{GUEST}:normal"]
    assert s == {"trend": 9.5, "low": 0.02, "avg30": 1.76, "avg1": 80, "avg7": 7.3, "used": "tcgplayer", "price": 0.21}
    assert "normal" not in W["prices"][GUEST]["cardmarket"] and W["prices"][GUEST]["cardmarket"]["foil"] == 0.1
    p = model.Pricer(W, "cardmarket")
    assert p.lookup((GUEST, "normal")) == (0.21, "converted")       # 0.23 / 1.0855, the missing-price mechanism
    assert p.lookup((GUEST, "foil")) == (0.1, "own")


def test_fallback_to_low_without_tcgplayer():
    W = world(tcg={"foil": 0.27})
    s = SP.apply(W, ROW)[f"{GUEST}:normal"]
    assert s["used"] == "low" and s["price"] == 0.02
    assert model.Pricer(W, "cardmarket").lookup((GUEST, "normal")) == (0.02, "own")


def test_no_change_when_not_applicable():
    assert SP.apply(world(cm={"normal": 9.0}), ROW) == {}                   # MTGJSON price is another guide day
    assert SP.apply(world(mcm=None), ROW) == {}                             # no Cardmarket id
    assert SP.apply(world(cm={"etched": 9.5}), ROW) == {}                   # etched is never judged
    assert SP.apply(world(tcg={"normal": 20.0}), ROW) == {}                 # replacement would raise the price
    W = world()
    SP.apply(W, {})
    assert W["spikes"] == {} and W["prices"][GUEST]["cardmarket"]["normal"] == 9.5


def test_no_face_fallback_for_a_replaced_price():
    W = world(faces=["back"])
    W["cards"]["back"] = {"name": "Back"}
    W["prices"]["back"] = {"cardmarket": {"normal": 9.5}}
    SP.apply(W, ROW)
    assert model.Pricer(W, "cardmarket").lookup((GUEST, "normal")) == (0.21, "converted")


def test_card_table_row_marks_the_spike():
    W = world()
    SP.apply(W, ROW)
    t = B.SetTables(W)
    t.add("VOW", {"sheets": {}, "decks": {}, "keys": [(GUEST, "normal")],
                  "prices": {"cardmarket": np.array([0.21]), "tcgplayer": np.array([0.23])},
                  "sources": {"cardmarket": ["converted"], "tcgplayer": ["own"]}})
    row = t.cards[f"{GUEST}:normal"]
    assert row["converted"] == ["cardmarket"] and row["price"]["cardmarket"] == 0.21
    assert row["spike"] == {"cardmarket": {"trend": 9.5, "low": 0.02, "avg30": 1.76, "avg1": 80, "avg7": 7.3, "used": "tcgplayer", "price": 0.21}}


def test_engine_value_and_product_note():
    """A spike on the top Cardmarket card of a real (fixture) product: lower value, `converted`, a product note."""
    import json
    from pathlib import Path
    from products import product as P
    from products import world as Wd
    from products.sealed_prices import FixtureSealedPrices
    root = Path(__file__).resolve().parents[2]
    W = Wd.load_fixture(root / "pipeline" / "verify" / "fixtures" / "inputs.json")
    uuid = json.loads((root / "pipeline" / "verify" / "golden.json").read_text(encoding="utf-8"))["products"][
        "MKM-play-pack"]["sealed_uuid"]
    before = P.evaluate(W, uuid, FixtureSealedPrices(W), simulate=False).doc["markets"]["cardmarket"]
    key = before["top"][0]["key"]
    cu, fin = key.rsplit(":", 1)
    p = W["prices"][cu]["cardmarket"][fin]
    mcm = int(W["cards"][cu]["identifiers"]["mcmId"])
    sfx = "-foil" if fin == "foil" else ""
    W["prices"][cu].setdefault("tcgplayer", {})[fin] = round(p * RATE / 10, 2)     # TCGplayer: a tenth of it
    W["snapshot"]["ecb_usd_per_eur"] = RATE
    SP.apply(W, {mcm: {f"trend{sfx}": p, f"low{sfx}": p / 10, f"avg30{sfx}": p / 10, f"avg1{sfx}": p}})
    assert key in W["spikes"]
    d = P.evaluate(W, uuid, FixtureSealedPrices(W), simulate=False).doc
    after = d["markets"]["cardmarket"]
    new = W["spikes"][key]["price"]
    assert after["value"] < before["value"]
    assert abs((before["value"] - after["value"]) - before["top"][0]["expected_copies"] * (p - new)) < 1e-4   # expected_copies is rounded to 6 places
    note = [n for n in d["notes"] if n["code"] == "card_price_spike"]
    assert len(note) == 1 and note[0]["card"] == key and "sale spike" in note[0]["message"]
