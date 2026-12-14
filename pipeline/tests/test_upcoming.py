"""DECISIONS 121: an upcoming product (release date after the build date) is valued card by card at the cheapest
released printing of the same card (oracle id) on each market, any set and finish; a card with none counts 0. No
sealed market price, never held back; it becomes a normal product on its release day."""

from __future__ import annotations

from build_output import SetTables, index_row
from products import product as P
from products import upcoming

TODAY = "2026-12-14"
OLD, NEW = "2019-01-01", "2026-12-16"


class Sealed:
    """A sealed-price source that would give a pre-order price: never asked for an upcoming product."""

    def get(self, p, market):
        return {"value": 99.0, "low": 99.0, "avg": 99.0}


def world(new_date: str = NEW) -> dict:
    """Deck D (set NEW, dated `new_date`) holds a reprint "a" (old printings "a1" foil cheaper on Cardmarket, "a2"),
    a new card "n", and a reprint "b" whose only older printing has no price. "a" has a pre-order price itself."""
    o = lambda x: {"identifiers": {"scryfallOracleId": x}}   # noqa: E731
    return {"cards": {"a": {"name": "A", "setCode": "NEW", **o("A")}, "n": {"name": "N", "setCode": "NEW", **o("N")},
                      "b": {"name": "B", "setCode": "NEW", **o("B")},
                      "a1": {"name": "A", "setCode": "OLD", **o("A")}, "a2": {"name": "A", "setCode": "OLD", **o("A")},
                      "b1": {"name": "B", "setCode": "OLD", **o("B")}},
            "prices": {"a": {"tcgplayer": {"normal": 30.0}},
                       "a1": {"cardmarket": {"normal": 5.0, "foil": 2.0}, "tcgplayer": {"normal": 4.0}},
                       "a2": {"cardmarket": {"normal": 3.0}, "tcgplayer": {"normal": 6.0}}},
            "boosters": {}, "deck_dupes": set(),
            "decks": {"NEW/D": {"releaseDate": new_date, "mainBoard": [{"uuid": "a", "count": 2}, {"uuid": "n"},
                                                                       {"uuid": "b"}]}},
            "sets": {"OLD": {"releaseDate": OLD}, "NEW": {"releaseDate": OLD}},
            "sealed": {"S": {"uuid": "S", "name": "Drop", "setCode": "NEW", "category": "box_set",
                             "releaseDate": new_date, "contents": {"deck": [{"set": "new", "name": "D"}]}}},
            "snapshot": {"ecb_usd_per_eur": 1.0}}


def res(W: dict, today: str = TODAY):
    return P.evaluate(W, "S", Sealed(), simulate=False, today=today)


def test_cards_take_the_cheapest_released_printing_any_finish():
    d = res(world()).doc
    assert d["upcoming"] == {"release": NEW, "stage": "upcoming"} and d["status"] == "ok"
    assert d["markets"]["cardmarket"]["value"] == 2 * 2.0     # a1 foil; the new card and unpriced reprint count 0
    assert d["markets"]["tcgplayer"]["value"] == 2 * 4.0      # a's own pre-order price (30) is not a released printing


def test_never_held_back_and_no_market_sealed_price():
    d = res(world()).doc
    for mk in d["markets"].values():
        assert mk["shown"] and mk["reasons"] == [] and mk["pack_price"] is None and "pack_price_not_used" not in mk
    row = index_row(res(world()))
    assert row["upcoming"] == {"release": NEW, "stage": "upcoming", "priced": True}
    assert all(x["return"] is None for x in row["markets"].values())


def test_per_card_source_and_new():
    r = res(world())
    by = dict(zip([k[0] for k in r.keys], r.origins))
    assert by["a"]["priced_from"] == {"cardmarket": {"set": "OLD", "finish": "foil"},
                                      "tcgplayer": {"set": "OLD", "finish": "normal"}}
    assert by["n"] == {"priced_from": {"cardmarket": None, "tcgplayer": None}, "new": True}
    assert by["b"] == {"priced_from": {"cardmarket": None, "tcgplayer": None}}   # printed before, no price: 0, not new
    t = SetTables(world())
    t.add("NEW", {"keys": r.keys, "prices": r.prices, "sources": r.sources, "sheets": {}, "decks": {}, "origins": r.origins})
    assert t.cards["a:normal"]["price"] == {"cardmarket": 2.0, "tcgplayer": 4.0} and t.cards["n:normal"]["new"]


def test_released_on_its_release_day():
    W = world()
    assert upcoming.release_if_upcoming(W, W["sealed"]["S"], NEW) is None
    d = res(world(), today=NEW).doc
    assert "upcoming" not in d and d["markets"]["tcgplayer"]["value"] == 2 * 30.0   # its own price, as any product
    assert d["markets"]["cardmarket"]["pack_price"]["value"] == 99.0


def test_a_printing_is_released_when_one_deck_listing_it_is():
    W = world()
    W["decks"]["OLD/E"] = {"releaseDate": OLD, "mainBoard": [{"uuid": "n"}]}
    assert {"n", "a1", "a2", "b1"} == upcoming.released_printings(W, TODAY)


def test_a_listed_row_names_its_set():
    W = world()
    W["sets"]["NEW"]["name"] = "New Set"
    row = upcoming.list_row(W, "S", "new-drop", NEW, [], {"cardmarket": "https://store/eu/1"})
    assert row["set_name"] == "New Set" and row["status"] == "upcoming"
    assert row["upcoming"] == {"release": NEW, "stage": "upcoming", "priced": False,
                               "store": {"cardmarket": "https://store/eu/1"}}
