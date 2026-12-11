"""DECISIONS 115 (74, 77): a product with nothing that can be valued (only tokens, accessories or other non-cards) is
held back `nothing_to_value`, never published at 0."""

from __future__ import annotations

from products import product as P


def world(contents: dict, decks: dict | None = None) -> dict:
    return {"cards": {"t": {"name": "Turtle Token"}, "c": {"name": "Card"}},
            "prices": {u: {"cardmarket": {"normal": 1.0}, "tcgplayer": {"normal": 1.0}} for u in "tc"},
            "boosters": {}, "decks": decks or {}, "deck_dupes": set(), "sets": {"TOY": {}},
            "sealed": {"S": {"uuid": "S", "name": "Toy", "setCode": "TOY", "contents": contents}},
            "snapshot": {"ecb_usd_per_eur": 1.0855}}


def reasons(W: dict) -> list:
    return [r["code"] for r in P.evaluate(W, "S", None, simulate=False).doc["reasons"]]


def test_token_only_deck_is_held_back():
    deck = {"TOY/D": {"tokens": [{"uuid": "t", "count": 28}]}}
    assert reasons(world({"deck": [{"set": "toy", "name": "D"}]}, deck)) == ["nothing_to_value"]
    deck["TOY/D"]["mainBoard"] = [{"uuid": "c", "count": 1}]           # one real card: valued, tokens count 0
    assert reasons(world({"deck": [{"set": "toy", "name": "D"}]}, deck)) == []


def test_accessories_only_is_held_back():
    assert reasons(world({"other": [{"name": "Spindown"}]})) == ["nothing_to_value"]
