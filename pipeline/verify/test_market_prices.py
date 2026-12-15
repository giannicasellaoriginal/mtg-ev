"""Hand-worked examples of the price rulings (DECISIONS 113, 120, 125-127) and of the product checks in sample_check."""
import pytest

import market_prices as MP
import reference as R
import sample_check as SC


@pytest.mark.parametrize("trend, avg30, avg7, low, price, floor", [
    (5.0, 3.0, 4.0, 2.0, 3.0, 2.0),                   # roof
    (2.5, 3.0, 4.0, 2.0, 2.5, 2.0),                   # trend under the roof
    (5.0, 3.0, 4.0, 3.5, 3.5, 3.5),                   # the listing wins over the roof
    (5.0, None, 4.0, 2.0, 5.0, 2.0),                  # no 30-day average: no roof
    (5.0, 0, 4.0, 2.0, 5.0, 2.0),
    (0.40, 0.40, 0.40, 1000.0, 0.40, None),           # placeholder listing
    (0.40, 0.40, None, 1000.0, 1000.0, 1000.0),       # an average missing: the floor applies
    (0, 3.0, 3.0, 2.0, None, 2.0),                    # a listing alone makes no price
])
def test_cardmarket(trend, avg30, avg7, low, price, floor):
    assert MP.cardmarket_price(trend, avg30, avg7, low) == (price, floor)


@pytest.mark.parametrize("market, low, mid, cm, want", [
    (10.0, 2.0, 4.0, 3.0, (3.0, True)),               # 5x the listing, 2.5x the median: Cardmarket's price
    (10.0, 2.0, 4.0, 1.5, (2.0, False)),              # Cardmarket under the listing: the listing
    (10.0, 2.0, 4.0, 12.0, (10.0, False)),            # Cardmarket not lower: the price stands (113)
    (10.0, 2.0, 4.0, None, (2.0, False)),
    (10.0, 2.0, 5.0, 3.0, (10.0, False)),             # exactly 2x the median: no outlier
    (0.30, 0.09, 0.10, None, (0.30, False)),          # moves less than 0.25
    (1.0, 2.0, 4.0, None, (2.0, False)),              # floor
    (None, 2.0, 4.0, 3.0, (None, False)),
])
def test_tcgplayer(market, low, mid, cm, want):
    assert MP.tcgplayer_price(market, low, mid, cm) == want


def world():
    def row(trend, low, foil=None):
        return {"trend": trend, "avg30": trend, "avg7": trend, "low": low, "trend-foil": foil, "avg30-foil": foil}
    cards = {"a": {"finishes": ["nonfoil", "foil", "etched"], "identifiers": {
                 "mcmId": "1", "tcgplayerProductId": "11", "tcgplayerAlternativeFoilProductId": "12"}},
             "e": {"finishes": ["etched"], "identifiers": {"mcmId": "2", "tcgplayerEtchedProductId": "13"}},
             "n": {"finishes": ["nonfoil"], "identifiers": {"mcmId": "3", "tcgplayerProductId": "14"}}}
    tcg = {(p, s): {"marketPrice": m, "lowPrice": low, "midPrice": m} for p, s, m, low in (
        (11, "Normal", 2.0, 1.0), (11, "Foil", 99.0, 90.0), (12, "Foil", 6.0, 5.0), (13, "Foil", 7.0, 6.0),
        (14, "Normal", None, 9.0))}
    guide = {1: row(2.0, 1.0, 5.0), 2: row(None, None, 8.0), 3: row(4.0, 1.0, 50.0)}
    return cards, guide, tcg


def test_fields_per_finish_and_converted_floor():
    cards, guide, tcg = world()
    P = MP.card_prices(cards, guide, tcg, 1.1)
    assert P.own["a"] == {"cardmarket": {"normal": 2.0, "foil": 5.0}, "tcgplayer": {"normal": 2.0, "foil": 6.0}}
    assert P.own["e"] == {"cardmarket": {"etched": 8.0}, "tcgplayer": {"etched": 7.0}}
    assert P.own["n"] == {"cardmarket": {"normal": 4.0}}                    # no market price; foil not a finish
    F = {"snapshot": {"ecb_usd_per_eur": 1.1}, "cards": cards, "prices": P.own, "floors": P.floor}
    pr = R.Pricer(F, "tcgplayer")
    assert pr.price("n", "normal") == 9.0 and not pr.filled                 # 4.40 converted, raised: the market's own
    P.floor["n"]["tcgplayer"]["normal"] = 1.0
    assert pr.price("n", "normal") == 4.4 and pr.filled == {("n", "normal"): 4.4}


def test_undated_market_is_not_used():
    cards, _, tcg = world()
    assert all("cardmarket" not in m for m in MP.card_prices(cards, {}, tcg, 1.1).own.values())


def test_pack_era():
    doc = {"category": "booster_pack", "subtype": "draft"}
    assert [SC.era(doc, d) for d in ("1995-03-31", "1995-04-01", "2013-12-31", "2014-01-01")] == [
        "readable_wrapper", "mapped_boxes", "mapped_boxes", None]
    assert SC.era(doc | {"subtype": "promotional"}, "1994-01-01") is None
    assert SC.era(doc | {"category": "booster_box"}, "1994-01-01") is None
