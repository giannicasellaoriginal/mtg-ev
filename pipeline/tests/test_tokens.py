"""DECISIONS 115: tokens are cards like any other. A deck's `tokens` board is counted; a token is valued at its price
(own, else the other market's converted); a token with no price anywhere counts 0 but is not unpriced (source
"token": it raises neither the unpriced share of the value nor the share of cards with no price, 70 / 112)."""

from __future__ import annotations

from products import model
from products import product as P


def world(token_prices: dict | None = None, n_tokens: int = 28, card: bool = True) -> dict:
    board = {"tokens": [{"uuid": "t", "count": n_tokens}]}
    if card:
        board["mainBoard"] = [{"uuid": "c", "count": 1}]
    prices = {"c": {"cardmarket": {"normal": 2.0}, "tcgplayer": {"normal": 2.0}}}
    if token_prices:
        prices["t"] = token_prices
    return {"cards": {"t": {"name": "Turtle Token", "token": True}, "c": {"name": "Card"}}, "prices": prices,
            "boosters": {}, "decks": {"TOY/D": board}, "deck_dupes": set(), "sets": {"TOY": {}},
            "sealed": {"S": {"uuid": "S", "name": "Toy", "setCode": "TOY",
                             "contents": {"deck": [{"set": "toy", "name": "D"}]}}},
            "snapshot": {"ecb_usd_per_eur": 1.0855, "prices_today_date": "2026-12-01"}}


def doc(W: dict) -> dict:
    return P.evaluate(W, "S", None, simulate=False).doc


def test_priced_tokens_are_valued():
    d = doc(world({"cardmarket": {"normal": 0.5}}))
    cm, tc = d["markets"]["cardmarket"], d["markets"]["tcgplayer"]
    assert cm["value"] == 2.0 + 28 * 0.5 and cm["coverage"]["priced"] == 2
    assert tc["value"] == 2.0 + 28 * 0.54 and tc["coverage"]["converted"] == 1      # 0.5 x 1.0855, to the cent
    assert "tokens" not in {n["code"] for n in d["notes"]}


def test_unpriced_tokens_count_0_and_are_not_unpriced():
    d = doc(world())
    for mk in d["markets"].values():
        assert mk["value"] == 2.0 and mk["shown"]
        assert mk["coverage"]["unpriced_tokens"] == 1 and mk["coverage"]["missing"] == 0
        assert mk["coverage"]["missing_card_share"] == 0.0 and mk["coverage"]["value_share_unpriced"] == 0.0
    assert model.Pricer(world(), "cardmarket").lookup(("t", "normal")) == (None, "token")


def test_only_unpriced_tokens_fall_under_the_general_rules():
    d = doc(world(card=False))
    assert d["status"] == "quarantined" and d["reasons"][0]["code"] == "too_many_unpriced"     # value 0 (112)
    assert all(not mk["shown"] and mk["value"] == 0.0 for mk in d["markets"].values())
