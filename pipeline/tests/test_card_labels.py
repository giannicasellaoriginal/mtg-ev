"""DECISIONS 118: finish label (special foils, foil/etched only) and one frame label per card."""

from __future__ import annotations

from build_output import SetTables
from products import card_labels as L
from products import world as Wd


def test_foil_label_from_promo_types():
    assert L.foil_label({"promoTypes": ["boosterfun", "surgefoil"]}) == "Surge foil"
    assert L.foil_label({"promoTypes": ["boosterfun", "prerelease"]}) is None and L.foil_label({}) is None


def test_frame_priority_borderless_showcase_extended_full():
    assert L.frame_label({"borderColor": "borderless", "frameEffects": ["showcase"]}) == "Borderless"
    assert L.frame_label({"borderColor": "black", "frameEffects": ["extendedart", "showcase"]}) == "Showcase"
    assert L.frame_label({"frameEffects": ["fullart", "extendedart"]}) == "Extended art"
    assert L.frame_label({"frameEffects": ["fullart"]}) == "Full art" and L.frame_label({"borderColor": "black"}) is None


def test_world_keeps_labels_and_rows_apply_foil_label_to_foil_only():
    card = {"name": "C", "uuid": "u", "promoTypes": ["galaxyfoil"], "borderColor": "borderless"}
    W = {"cards": {"u": Wd._card(card)}}
    assert W["cards"]["u"]["foilLabel"] == "Galaxy foil" and W["cards"]["u"]["frame"] == "Borderless"
    t = SetTables(W)
    import numpy as np
    part = {"sheets": {}, "decks": {}, "keys": [("u", "normal"), ("u", "foil")],
            "prices": {"cardmarket": np.array([1.0, 2.0])}, "sources": {"cardmarket": ["own", "own"]}}
    t.add("T", part)
    assert "finish_label" not in t.cards["u:normal"] and t.cards["u:foil"]["finish_label"] == "Galaxy foil"
    assert t.cards["u:normal"]["frame"] == "Borderless"
