"""DECISIONS 129: single booster packs get a collector's note era by the set's release date; dates and sentences live
once in pack_eras and rules.json; nothing numeric changes."""

from __future__ import annotations

from products import pack_eras as E
from products import product as P
from products import rules


def test_eras_by_release_date_and_category():
    pack = "booster_pack"
    assert E.era(pack, "draft", "1993-08-05") == "readable_wrapper" and E.era(pack, "draft", "1995-03-31") == "readable_wrapper"
    assert E.era(pack, "draft", "1995-04-01") == "mapped_boxes" and E.era(pack, "draft", "2013-12-31") == "mapped_boxes"
    assert E.era(pack, "draft", "2014-01-01") is None and E.era(pack, "draft", None) is None
    for other in ("booster_box", "bundle", "booster_case", "deck", None):
        assert E.era(other, None, "1993-08-05") is None
    assert E.era(pack, "promotional", "2000-02-05") is None            # promo lands never came in booster boxes


def test_rules_json_publishes_dates_and_both_sentences():
    t, c = rules.thresholds(), rules.codes()["pack_era"]
    assert t["pack_eras.READABLE_BEFORE"] == "1995-04-01" and t["pack_eras.MAPPED_THROUGH"] == "2013-12-31"
    assert set(c) == {"readable_wrapper", "mapped_boxes"}
    assert all("Collectors report" in x["label"] for x in c.values())


def test_product_carries_the_era_and_no_numbers_change():
    def run(category, released):
        W = {"cards": {"c": {"name": "c"}}, "prices": {"c": {"cardmarket": {"normal": 2.0}}}, "boosters": {},
             "decks": {"T/D": {"mainBoard": [{"uuid": "c", "count": 3}]}}, "deck_dupes": set(),
             "sets": {"T": {"releaseDate": released}}, "snapshot": {"ecb_usd_per_eur": 1.0, "prices_today_date": "x"},
             "sealed": {"S": {"uuid": "S", "name": "Toy", "setCode": "T", "category": category, "contents": {
                 "deck": [{"set": "t", "name": "D"}]}}}}
        return P.evaluate(W, "S", None, simulate=False).doc
    old, mid, new, box = run("booster_pack", "1994-01-01"), run("booster_pack", "2000-01-01"), \
        run("booster_pack", "2020-01-01"), run("booster_box", "1994-01-01")
    assert (old["pack_era"], mid["pack_era"]) == ("readable_wrapper", "mapped_boxes")
    assert "pack_era" not in new and "pack_era" not in box
    assert old["markets"] == mid["markets"] == new["markets"]
