"""DECISIONS 112: a market is hidden when over HIDE_SHARE of the expected cards have no price in either market, or
when its value is 0 (cards with no price anywhere count 0, so they never raise the unpriced share of the value)."""

from __future__ import annotations

import numpy as np
import pytest

from products import product as P


def deck_world(n_unpriced: int, n_priced: int = 10) -> dict:
    """A deck of `n_priced` copies of a card worth 2 and `n_unpriced` copies of a card with no price anywhere."""
    board = [{"uuid": "p", "count": n_priced}] + ([{"uuid": "u", "count": n_unpriced}] if n_unpriced else [])
    return {"cards": {"p": {"name": "Priced"}, "u": {"name": "Unpriced"}},
            "prices": {"p": {"cardmarket": {"normal": 2.0}, "tcgplayer": {"normal": 2.0}}} if n_priced else {},
            "boosters": {}, "decks": {"TOY/D": {"mainBoard": board}}, "deck_dupes": set(), "sets": {"TOY": {}},
            "sealed": {"S": {"uuid": "S", "name": "Toy Deck", "setCode": "TOY", "contents": {"deck": [
                {"set": "toy", "name": "D"}]}}},
            "snapshot": {"ecb_usd_per_eur": 1.0855, "prices_today_date": "2026-12-01"}}


def doc(n_unpriced: int, n_priced: int = 10) -> dict:
    return P.evaluate(deck_world(n_unpriced, n_priced), "S", None, simulate=False).doc


def test_share_of_cards_with_no_price_at_the_limit_is_shown():
    d = doc(1, 9)                                     # 1 of 10 cards: exactly HIDE_SHARE
    mk = d["markets"]["cardmarket"]
    assert mk["coverage"]["missing_card_share"] == pytest.approx(P.HIDE_SHARE)
    assert mk["coverage"]["value_share_unpriced"] == 0.0 and mk["shown"] and d["status"] == "ok"


def test_too_many_cards_with_no_price_hide_both_markets():
    d = doc(2, 9)                                     # 2 of 11 cards (18%) have no price anywhere; value 18 stays
    for m in ("cardmarket", "tcgplayer"):
        mk = d["markets"][m]
        assert mk["value"] == 18.0 and not mk["shown"]
        assert mk["reasons"][0]["code"] == "too_many_unpriced"
        assert "18.2% of the expected cards have no price in either market" in mk["reasons"][0]["message"]
    assert d["status"] == "quarantined" and d["reasons"][0]["code"] == "too_many_unpriced"


def test_a_market_worth_0_is_never_shown():
    d = doc(5, 0)
    assert all(not mk["shown"] and mk["value"] == 0.0 for mk in d["markets"].values())
    assert d["status"] == "quarantined"


def test_value_zero_alone_hides(monkeypatch):
    monkeypatch.setattr(P, "HIDE_SHARE", 1.0)        # only the value-0 guard is left
    assert P.visibility(["missing"], np.array([1.0]), np.array([0.0]), 0.0)["shown"] is False
