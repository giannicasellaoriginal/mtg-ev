"""DECISIONS 125: a card's price on a market is never below that market's cheapest current listing for that card and
finish, no exceptions (Cardmarket guide `low` / `low-foil`, TCGplayer `lowPrice`, from the price's own row)."""

from __future__ import annotations

from products import card_prices as CP
from products.pricer import Pricer

U = "u1"
CARD = {"finishes": ["nonfoil", "foil"], "identifiers": {"mcmId": "10", "tcgplayerProductId": "20"}}


def test_price_lifted_to_the_cheapest_listing():
    guide = {10: {"trend": 1.5, "low": 4.0, "trend-foil": 3.0, "low-foil": 2.0}}
    tcg = {(20, "Normal"): {"marketPrice": 1.7, "lowPrice": 5.25}, (20, "Foil"): {"marketPrice": 4.4, "lowPrice": 0.5}}
    assert CP.build({U: CARD}, guide, tcg) == {U: {"cardmarket": {"normal": 4.0, "foil": 3.0},
                                                   "tcgplayer": {"normal": 5.25, "foil": 4.4}}}


def test_a_listing_without_a_price_stays_unpriced():
    """No trend / market price, only a listing, and no floor given: the converted price as before."""
    guide = {10: {"trend": None, "low": 2.5}}
    tcg = {(20, "Normal"): {"marketPrice": 1.1, "lowPrice": 0.9}}
    W = {"cards": {U: CARD}, "prices": CP.build({U: CARD}, guide, tcg), "snapshot": {"ecb_usd_per_eur": 1.1}}
    assert Pricer(W, "cardmarket").lookup((U, "normal")) == (1.0, "converted")


def test_no_listing_leaves_the_price():
    guide = {10: {"trend": 1.5, "low": None}}
    tcg = {(20, "Normal"): {"marketPrice": 1.7, "lowPrice": 0}}
    assert CP.build({U: CARD}, guide, tcg) == {U: {"cardmarket": {"normal": 1.5}, "tcgplayer": {"normal": 1.7}}}


def test_a_used_price_of_any_source_is_floored():
    """A converted or other-face price is never below this market's own cheapest listing; it is then this market's own
    price. A listing with no price of any source makes none."""
    tcg = {(20, "Normal"): {"marketPrice": 1.1, "lowPrice": 0.9}}
    guide = {10: {"trend": None, "low": 2.5}}
    W = {"cards": {U: CARD}, "prices": CP.build({U: CARD}, guide, tcg), "snapshot": {"ecb_usd_per_eur": 1.1},
         "price_floor": CP.floors({U: CARD}, guide, tcg)}
    assert Pricer(W, "cardmarket").lookup((U, "normal")) == (2.5, "own")          # converted 1.0 -> listing 2.5
    W["cards"]["back"] = {"otherFaceIds": [U]}
    W["price_floor"]["back"] = {"tcgplayer": {"normal": 3.0}}
    assert Pricer(W, "tcgplayer").lookup(("back", "normal")) == (3.0, "own")      # other face 1.1 -> 3.0
    W = {"cards": {U: CARD}, "prices": {}, "snapshot": {"ecb_usd_per_eur": 1.1},
         "price_floor": CP.floors({U: CARD}, guide, {})}
    assert Pricer(W, "cardmarket").lookup((U, "normal")) == (None, "missing")


def test_a_placeholder_listing_is_ignored():
    """DECISIONS 126: Exocomp (TRC #145), Cardmarket 2026-12-12: trend 0.40, listing 1,000, avg7 = avg30 = 0.40."""
    k = CP.PLACEHOLDER_SALES
    exo = {10: {"trend": 0.4, "low": 1000.0, "avg7": 0.4, "avg30": 0.4}}
    tcg = {(20, "Normal"): {"marketPrice": 1.1, "lowPrice": 0.5}}
    assert CP.build({U: CARD}, exo, tcg)[U]["cardmarket"] == {"normal": 0.4}
    assert "cardmarket" not in CP.floors({U: CARD}, exo, tcg).get(U, {})
    edge = {10: {"trend": 0.4, "low": 0.4 * k, "avg7": 0.4, "avg30": 0.4}}               # exactly 10x: a placeholder
    assert CP.build({U: CARD}, edge, {})[U]["cardmarket"] == {"normal": 0.4}
    sold = {10: {"trend": 0.4, "low": 1000.0, "avg7": 0.4, "avg30": 150.0}}                # one average near it: real
    assert CP.build({U: CARD}, sold, {})[U]["cardmarket"] == {"normal": 1000.0}
    nosales = {10: {"trend": 0.4, "low": 1000.0, "avg7": None, "avg30": 0.4}}             # a missing average: floor
    assert CP.build({U: CARD}, nosales, {})[U]["cardmarket"] == {"normal": 1000.0}
    # TCGplayer has no sale fields: always floored; a price converted from the unfloored trend is floored there only
    assert CP.build({U: CARD}, exo, {(20, "Normal"): {"marketPrice": 1.1, "lowPrice": 900.0}})[U]["tcgplayer"] == \
        {"normal": 900.0}
    W = {"cards": {U: CARD}, "prices": CP.build({U: CARD}, exo, {}), "snapshot": {"ecb_usd_per_eur": 1.1},
         "price_floor": CP.floors({U: CARD}, exo, {})}
    assert Pricer(W, "tcgplayer").lookup((U, "normal")) == (0.44, "converted")
