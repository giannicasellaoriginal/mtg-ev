"""DECISIONS 120: each market's prices carry their own source's date: history lines per market date, product
`sources.prices_dates`, index and status `prices_dates`; `prices_date` (older of the two) stays for older readers."""

from __future__ import annotations

import json
from pathlib import Path

import build_products as B
import history
from products import product as P
from products import world as Wd
from products.sealed_prices import FixtureSealedPrices

ROOT = Path(__file__).resolve().parents[2]
CM, TCG = "cardmarket", "tcgplayer"


def snap(cm_day, tcg_day, markets):
    return {"dates": {CM: cm_day, TCG: tcg_day}, "source": "daily", "usd_per_eur": 1.1, "markets": markets}


def test_each_market_goes_to_its_own_date():
    rows = history.merge([], snap("2026-12-12", "2026-12-13", {CM: {"value": 1}, TCG: {"value": 2}}))
    assert [(r["date"], sorted(r["markets"])) for r in rows] == [("2026-12-12", [CM]), ("2026-12-13", [TCG])]
    rows = history.merge(rows, snap("2026-12-14", "2026-12-13", {CM: {"value": 3}, TCG: {"value": 4}}))
    assert [(r["date"], r["markets"]) for r in rows] == [
        ("2026-12-12", {CM: {"value": 1}}), ("2026-12-13", {TCG: {"value": 4}}), ("2026-12-14", {CM: {"value": 3}})]


def test_a_line_from_before_keeps_the_other_market_and_a_hidden_market_is_removed():
    old = [{"date": "2026-12-13", "source": "daily", "usd_per_eur": 1.0,
            "markets": {CM: {"value": 1}, TCG: {"value": 2}}}]
    rows = history.merge(old, snap("2026-12-13", "2026-12-14", {CM: {"value": 5}}))     # TCGplayer hidden
    assert rows == [{**old[0], "usd_per_eur": 1.1, "markets": {CM: {"value": 5}, TCG: {"value": 2}}}]   # no new line
    rows = history.merge(old, snap("2026-12-12", "2026-12-13", {CM: {"value": 5}}))
    assert rows[1]["markets"] == {CM: {"value": 1}}     # TCGplayer hidden on its own date: its entry goes
    assert [r["date"] for r in history.merge([], snap(None, "2026-12-13", {}))] == []


def test_product_index_and_status_carry_both_dates(tmp_path):
    W = {"snapshot": {"prices_dates": {CM: "2026-12-12", TCG: "2026-12-13"}}}
    assert P.prices_dates(W) == {CM: "2026-12-12", TCG: "2026-12-13"} and P.prices_date(W) == "2026-12-12"
    assert P.prices_date({"snapshot": {"prices_dates": {CM: None, TCG: None}}}) is None
    F = Wd.load_fixture(ROOT / "pipeline" / "verify" / "fixtures" / "inputs.json")   # MTGJSON's one date, both markets
    day = F["snapshot"]["prices_today_date"]
    res = B.build([next(iter(F["sealed"]))], F, FixtureSealedPrices(F), tmp_path, 200, 0.0, write_history=False,
                  source="fixture", verbose=False)
    assert res["status"]["prices_dates"] == {CM: day, TCG: day} and res["status"]["prices_date"] == day
    index = json.loads((tmp_path / "index.json").read_text(encoding="utf-8"))
    assert index["prices_dates"] == {CM: day, TCG: day}
    doc = json.loads(next((tmp_path / "products").glob("*.json")).read_text(encoding="utf-8"))
    assert doc["sources"]["prices_dates"] == {CM: day, TCG: day} and doc["sources"]["guide_date"] == day
