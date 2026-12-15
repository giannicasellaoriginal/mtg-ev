"""DECISIONS 120: card prices come from each market's own file (Cardmarket guide, tcgcsv), never from MTGJSON; a card
missing from its market's file is unpriced (the converted-price rule then applies as before)."""

from __future__ import annotations

from products import card_prices as CP
from products.pricer import Pricer

U = "u1"


def card(finishes, **ids):
    return {"finishes": finishes, "identifiers": {"mcmId": "10", "tcgplayerProductId": "20", **ids}}


GUIDE = {10: {"trend": 1.5, "trend-foil": 4.0, "low": 0.1, "avg30": 2.0}}   # avg30 above the trends: no roof here (127)
TCG = {(20, "Normal"): {"marketPrice": 1.7}, (20, "Foil"): {"marketPrice": 4.4},
       (21, "Foil"): {"marketPrice": 9.9}, (22, "Foil"): {"marketPrice": 6.6}}


def test_each_finish_reads_its_own_field():
    got = CP.build({U: card(["nonfoil", "foil"])}, GUIDE, TCG)
    assert got == {U: {"cardmarket": {"normal": 1.5, "foil": 4.0}, "tcgplayer": {"normal": 1.7, "foil": 4.4}}}


def test_a_finish_the_card_lacks_is_not_priced():
    assert CP.build({U: card(["foil"])}, GUIDE, TCG) == {U: {"cardmarket": {"foil": 4.0}, "tcgplayer": {"foil": 4.4}}}


def test_etched():
    """Cardmarket: the `-foil` fields of an etched-only printing; next to a foil finish the row cannot tell them apart.
    TCGplayer: the etched product's Foil row, never the main product's."""
    only = card(["etched"], tcgplayerEtchedProductId="22")
    assert CP.build({U: only}, GUIDE, TCG) == {U: {"cardmarket": {"etched": 4.0}, "tcgplayer": {"etched": 6.6}}}
    both = card(["nonfoil", "foil", "etched"], tcgplayerEtchedProductId="22")
    assert "etched" not in CP.build({U: both}, GUIDE, TCG)[U]["cardmarket"]
    assert "etched" not in CP.build({U: card(["etched"])}, GUIDE, TCG).get(U, {}).get("tcgplayer", {})


def test_alternative_foil_product():
    """A card whose foil is a separate TCGplayer product (MTGJSON tcgplayerAlternativeFoilProductId) reads that one."""
    c = card(["nonfoil", "foil"], tcgplayerAlternativeFoilProductId="21")
    assert CP.build({U: c}, GUIDE, TCG)[U]["tcgplayer"] == {"normal": 1.7, "foil": 9.9}
    assert CP.tcg_id(c, "foil") == "21" and CP.tcg_id(c, "normal") == "20"


def test_missing_rows_and_empty_prices_leave_the_card_unpriced():
    assert CP.build({U: card(["nonfoil"], mcmId="11", tcgplayerProductId="99")}, GUIDE, TCG) == {}
    assert CP.build({U: {"finishes": ["nonfoil"], "identifiers": {}}}, GUIDE, TCG) == {}
    nulls = {10: {"trend": None, "trend-foil": 0}}, {(20, "Normal"): {"marketPrice": None}}
    assert CP.build({U: card(["nonfoil", "foil"])}, *nulls) == {}


def test_unpriced_in_one_market_is_converted_from_the_other():
    """The converted-price rule (DECISIONS 52) is unchanged: it now reads the other market's own file's price."""
    c = card(["nonfoil"], tcgplayerProductId="99")
    W = {"cards": {U: c}, "prices": CP.build({U: c}, GUIDE, TCG), "snapshot": {"ecb_usd_per_eur": 1.1}}
    assert Pricer(W, "tcgplayer").lookup((U, "normal")) == (1.65, "converted")
    assert Pricer(W, "cardmarket").lookup((U, "normal")) == (1.5, "own")
