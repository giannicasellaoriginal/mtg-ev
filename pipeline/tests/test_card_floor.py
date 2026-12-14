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
    """No trend / market price, only a listing: unpriced as before (the floor lifts a price, never makes one)."""
    guide = {10: {"trend": None, "low": 2.5}}
    tcg = {(20, "Normal"): {"marketPrice": 1.1, "lowPrice": 0.9}}
    W = {"cards": {U: CARD}, "prices": CP.build({U: CARD}, guide, tcg), "snapshot": {"ecb_usd_per_eur": 1.1}}
    assert Pricer(W, "cardmarket").lookup((U, "normal")) == (1.0, "converted")


def test_no_listing_leaves_the_price():
    guide = {10: {"trend": 1.5, "low": None}}
    tcg = {(20, "Normal"): {"marketPrice": 1.7, "lowPrice": 0}}
    assert CP.build({U: CARD}, guide, tcg) == {U: {"cardmarket": {"normal": 1.5}, "tcgplayer": {"normal": 1.7}}}
