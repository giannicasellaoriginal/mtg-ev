"""DECISIONS 127: a Cardmarket card price = max(min(trend, avg30), cheapest listing), per finish (`-foil` fields for
foil and etched); the floor (125) wins over the roof, a placeholder listing (126) does not lift; TCGplayer has none."""

from __future__ import annotations

from products import card_prices as CP

U = "u1"
CARD = {"finishes": ["nonfoil", "foil"], "identifiers": {"mcmId": "10", "tcgplayerProductId": "20"}}


def cm(guide: dict, card: dict = CARD) -> dict:
    return CP.build({U: card}, {10: guide}, {}).get(U, {}).get("cardmarket", {})


def test_trend_above_avg30_is_roofed():
    assert cm({"trend": 4.0, "avg30": 1.5, "low": 0.1}) == {"normal": 1.5}


def test_trend_below_avg30_stands():
    assert cm({"trend": 1.0, "avg30": 1.5, "low": 0.1}) == {"normal": 1.0}


def test_missing_or_zero_avg30_gives_no_roof():
    assert cm({"trend": 4.0, "low": 0.1}) == {"normal": 4.0}
    assert cm({"trend": 4.0, "avg30": 0, "low": 0.1}) == {"normal": 4.0}
    assert cm({"trend": 4.0, "avg30": None}) == {"normal": 4.0}


def test_the_cheapest_listing_wins_over_the_roof():
    assert cm({"trend": 4.0, "avg30": 1.5, "low": 2.0}) == {"normal": 2.0}


def test_a_placeholder_listing_does_not_lift():
    """Listing 100 is >= 10x avg7 and avg30: ignored, so the roofed trend stands (126)."""
    assert cm({"trend": 4.0, "avg30": 1.5, "avg7": 1.2, "low": 100.0}) == {"normal": 1.5}
    assert cm({"trend": 4.0, "avg30": 1.5, "avg7": 20.0, "low": 100.0}) == {"normal": 100.0}   # a recent sale: real


def test_each_finish_uses_its_own_fields():
    got = cm({"trend": 4.0, "avg30": 1.5, "trend-foil": 9.0, "avg30-foil": 7.0, "low-foil": 8.0, "low": 0.1})
    assert got == {"normal": 1.5, "foil": 8.0}
    etched = {"finishes": ["etched"], "identifiers": {"mcmId": "10"}}
    assert cm({"trend-foil": 9.0, "avg30-foil": 3.0}, etched) == {"etched": 3.0}


def test_floors_are_unchanged_by_the_roof():
    assert CP.floors({U: CARD}, {10: {"trend": 4.0, "avg30": 1.5, "low": 0.5}}, {}) == {U: {"cardmarket": {"normal": 0.5}}}


def test_tcgplayer_has_no_roof():
    tcg = {(20, "Normal"): {"marketPrice": 4.0, "lowPrice": 0.1, "midPrice": 1.0}}
    assert CP.build({U: CARD}, {}, tcg)[U]["tcgplayer"] == {"normal": 4.0}
