"""DECISIONS 122: an upcoming product's official price is the schema.org offer of the store page named in
pipeline/official_prices.csv; the currency must match the market; no price, a wrong currency or a released product
gives no official price, never a guess. Return = (value - official price) / official price."""

from __future__ import annotations

import hashlib
import os
import time
from pathlib import Path

import pytest

from products import official_prices as O

PAGE = (Path(__file__).parent / "official_price_page.html").read_text(encoding="utf-8")
TODAY = "2026-12-14"


def test_parser_reads_the_json_ld_offer():
    assert O.parse_price(PAGE) == (39.99, "USD")


def test_no_offer_or_two_different_offers_give_none():
    assert O.parse_price("<html><p>$39.99</p></html>") is None
    two = PAGE + PAGE.replace('"39.99"', '"49.99"')
    assert O.parse_price(two) is None
    assert O.parse_price(PAGE + PAGE) == (39.99, "USD")


def test_mapping_file_has_the_agreed_columns():
    rows = O.load_rows()
    assert all(r["uuid"] and (r["us_url"] or r["eu_url"]) for r in rows)


def world(release: str) -> dict:
    return {"sealed": {"S": {"uuid": "S", "setCode": "X", "releaseDate": release}}, "sets": {"X": {}}}


def reader(tmp_path: Path, release: str, html: str) -> O.OfficialPrices:
    csv = tmp_path / "map.csv"
    csv.write_text("uuid,us_url,eu_url,added_by,added_on\nS,https://store/us/1,https://store/eu/1,t,2026-12-14\n",
                   encoding="utf-8")
    op = O.OfficialPrices(world(release), tmp_path, True, TODAY, csv)
    for url in ("https://store/us/1", "https://store/eu/1"):   # today's cached pages: no request is made
        p = tmp_path / f"official_{hashlib.sha1(url.encode()).hexdigest()[:16]}.html"
        p.write_text(html, encoding="utf-8")
        t = time.mktime(time.strptime(TODAY + " 12", "%Y-%m-%d %H"))
        os.utime(p, (t, t))
    op.read()
    return op


def test_currency_must_match_the_market(tmp_path):
    op = reader(tmp_path, "2026-12-16", PAGE)
    assert op.entries["S"]["store"] == {"tcgplayer": "https://store/us/1", "cardmarket": "https://store/eu/1"}
    assert op.get("S") == {"tcgplayer": {"value": 39.99, "currency": "USD", "source_url": "https://store/us/1",
                                         "date": TODAY}}
    assert len(op.errors) == 1 and "currency USD, expected EUR" in op.errors[0]
    assert op.requests == 0


def test_a_released_product_is_not_read(tmp_path):
    op = reader(tmp_path, TODAY, PAGE)
    assert op.get("S") == {} and op.errors == []


def test_return_on_the_official_price_at_every_bulk_threshold_and_store_links():
    doc = {"upcoming": {"release": "2026-12-16"}, "status": "ok",
           "markets": {"tcgplayer": {"value": 10.0, "sellable_by": {"0": 10.0, "1": 8.0, "2": 6.0, "5": 0.0}}}}
    store = {"tcgplayer": "https://store/us/1", "cardmarket": "https://store/eu/1"}
    O.apply(doc, {"store": store,
                  "prices": {"tcgplayer": {"value": 40.0, "currency": "USD", "source_url": "u", "date": TODAY}}})
    op = doc["markets"]["tcgplayer"]["official_price"]
    assert op["return"] == pytest.approx(-0.75)
    assert op["return_by"] == pytest.approx({"0": -0.75, "1": -0.8, "2": -0.85, "5": -1.0})
    assert doc["upcoming"]["store"] == store              # both links, also where no price was read
    released = {"status": "ok", "markets": {"tcgplayer": {"value": 10.0, "sellable_by": {"0": 10.0}}}}
    O.apply(released, {"store": store, "prices": {"tcgplayer": {"value": 40.0}}})
    assert "official_price" not in released["markets"]["tcgplayer"] and "upcoming" not in released


def test_build_reports_upcoming_secret_lairs_missing_official_prices(tmp_path):
    import build_products as B
    W = {"cards": {}, "prices": {}, "boosters": {}, "deck_dupes": set(), "decks": {},
         "sets": {"SLD": {"name": "Secret Lair Drop", "releaseDate": "2019-12-02", "type": "box"}},
         "sealed": {"u-new": {"uuid": "u-new", "name": "New Drop", "setCode": "SLD", "category": "box_set",
                              "subtype": "secret_lair", "releaseDate": "2099-01-01", "contents": {}}},
         "snapshot": {"ecb_usd_per_eur": 1.0, "prices_today_date": TODAY}}
    res = B.build(["u-new"], W, type("SP", (), {"offline": True, "get": lambda *a: None})(), tmp_path, 100, 0.0,
                  write_history=False, source="fixture", verbose=False)
    assert res["status"]["missing_official_prices"] == [{
        "id": "sld-new-drop", "name": "New Drop", "uuid": "u-new", "release": "2099-01-01", "stage": "upcoming",
    }]
