"""v0.5 engine: golden values, invariants, Monte Carlo checks and quarantine triggers. Offline (Quinn's fixture)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import numpy as np
import pytest

from products import model as M
from products import montecarlo as mc
from products import product as P
from products import world as Wd
from products.sealed_prices import FixtureSealedPrices

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "pipeline" / "verify" / "fixtures" / "inputs.json"
GOLDEN = json.loads((ROOT / "pipeline" / "verify" / "golden.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def W():
    return Wd.load_fixture(FIXTURE)


@pytest.fixture(scope="module")
def exact(W):
    """Every pilot evaluated without simulation."""
    sp = FixtureSealedPrices(W)
    return {pid: P.evaluate(W, row["sealed_uuid"], sp, simulate=False) for pid, row in GOLDEN["products"].items()}


# --- golden values -------------------------------------------------------------------------------------------------
def test_golden_snapshot_matches_fixture(W):
    assert GOLDEN["snapshot"] == W["snapshot"]
    assert GOLDEN["rules"]["ecb_usd_per_eur"] == W["snapshot"]["ecb_usd_per_eur"]
    assert GOLDEN["rules"]["HIDE_SHARE"] == P.HIDE_SHARE


@pytest.mark.parametrize("pid", sorted(GOLDEN["products"]))
def test_engine_equals_golden(exact, pid):
    g = GOLDEN["products"][pid]
    d = exact[pid].doc
    assert d["status"] == "ok", d["reasons"]
    for m in M.MARKETS:
        x, gm = d["markets"][m], g[m]
        cov = x["coverage"]
        assert x["currency"] == gm["currency"]
        assert x["value"] == pytest.approx(gm["ev_full"], abs=1e-6), m
        assert cov["total"] == gm["reachable"], m
        assert cov["total"] - cov["priced"] == gm["unpriced"], m
        assert cov["expected_unpriced_copies"] == pytest.approx(gm["expected_unpriced_copies"], abs=1e-6), m
        assert cov["value_share_unpriced"] == pytest.approx(gm["unpriced_value_share"], abs=1e-6), m
        assert x["shown"] == gm["shown"], m
        assert (x["pack_price"] or {}).get("value") == gm["sealed_price"], m


def test_hidden_markets(exact):
    hidden = sorted((pid, m) for pid, r in exact.items() for m, x in r.doc["markets"].items() if not x["shown"])
    assert hidden == [("MH2-collector-pack", "cardmarket"), ("MKM-collector-pack", "tcgplayer")]
    for pid, m in hidden:
        assert exact[pid].doc["markets"][m]["reasons"][0]["code"] == "too_many_unpriced"


# --- invariants ----------------------------------------------------------------------------------------------------
def test_expected_cards_per_pack_equal_cardcount(W, exact):
    checked = 0
    for pid, r in exact.items():
        p = W["sealed"][GOLDEN["products"][pid]["sealed_uuid"]]
        if r.doc["kind"] == "pack":
            assert r.doc["expected_cards"] == pytest.approx(p["cardCount"], abs=1e-9), pid
            checked += 1
    assert checked == 10


@pytest.mark.parametrize("pid", sorted(GOLDEN["products"]))
def test_contributions_sum_to_value(exact, pid):
    for m, x in exact[pid].doc["markets"].items():
        assert sum(s["contribution"] for s in x["slots"]) == pytest.approx(x["value"], abs=1e-5)
        assert x["sellable_by"]["1"] >= x["sellable_by"]["2"] >= x["sellable_by"]["5"]
        assert x["value"] >= x["sellable_by"]["1"]
        assert x["sellable_by"]["0"] == pytest.approx(x["value"], rel=1e-12)  # threshold 0: nothing is bulk


def test_composite_identities(exact):
    for m in M.MARKETS:
        box = exact["MKM-play-box"].doc["markets"][m]["value"]
        pack = exact["MKM-play-pack"].doc["markets"][m]["value"]
        assert box == pytest.approx(36 * pack, rel=1e-12)


@pytest.mark.parametrize("pid", ["CHK-draft-pack", "MH2-draft-pack", "JMP-pack", "2X2-collector-pack",
                                 "MKM-bundle", "MKC-deep-clue-sea"])
def test_monte_carlo_z_check(W, pid):
    r = P.evaluate(W, GOLDEN["products"][pid]["sealed_uuid"], FixtureSealedPrices(W), n=20_000)
    assert r.doc["status"] == "ok", r.doc["reasons"]
    for m, x in r.doc["markets"].items():
        st = x["mc"]
        assert abs(st["z"]) <= 4 and all(abs(v["z"]) <= 4 for v in st["sellable_by"].values())
        assert sum(st["hist"]["shares"]) == pytest.approx(1.0, abs=1e-5)
        assert st["p10"] <= st["median"] <= st["p90"]
        pp = x["pack_price"]
        assert 0 <= pp["share_worth_more"] <= 1
        by = pp["share_worth_more_by"]
        assert set(by) == {"0", "1", "2", "5"} and by["0"] == pp["share_worth_more"]
        vals = [by[k] for k in ("0", "1", "2", "5")]
        assert vals == sorted(vals, reverse=True)  # a higher threshold counts fewer cards


def test_monte_carlo_is_deterministic(W):
    u = GOLDEN["products"]["CHK-draft-pack"]["sealed_uuid"]
    a = P.evaluate(W, u, None, n=5_000).doc["markets"]["cardmarket"]["mc"]
    b = P.evaluate(W, u, None, n=5_000).doc["markets"]["cardmarket"]["mc"]
    assert a == b and a["seed"] == mc.SEED


def test_successive_sampling_inclusion_probabilities():
    """Draws without replacement = successive weighted draws (Efraimidis-Spirakis): check inclusion probabilities."""
    w = np.array([1.0, 2.0, 3.0, 4.0, 10.0])
    k, n = 2, 200_000
    # exact inclusion probability for 2 successive draws: p_i + sum_j p_j * p_i / (1 - p_j)
    p = w / w.sum()
    incl = p + np.array([sum(p[j] * p[i] / (1 - p[j]) for j in range(len(p)) if j != i) for i in range(len(p))])
    picks = mc.SheetSampler(w).draw(np.random.default_rng(1), n, k, replace=False)
    assert (picks[:, 0] != picks[:, 1]).all()
    freq = np.bincount(picks.ravel(), minlength=len(w)) / n
    se = np.sqrt(incl * (1 - incl) / n)
    assert np.all(np.abs(freq - incl) <= 4 * se)


def test_alias_table_matches_weights():
    w = np.array([1.0, 5.0, 2.0, 2.0])
    x = mc.SheetSampler(w).one(np.random.default_rng(2), 400_000)
    freq = np.bincount(x, minlength=4) / len(x)
    assert np.allclose(freq, w / w.sum(), atol=4 * np.sqrt(0.25 / len(x)))


# --- rules ---------------------------------------------------------------------------------------------------------
def test_finish_rule_69():
    assert M.sheet_finish("foilCommon", True, ["etched", "foil"]) == "foil"
    assert M.sheet_finish("etchedRare", True, ["etched", "foil"]) == "etched"
    assert M.sheet_finish("etchedFoil", True, ["foil"]) == "etched"          # name wins (QUESTIONS rulings note)
    assert M.sheet_finish("x", True, ["etched"]) == "etched"
    assert M.sheet_finish("x", False, ["etched"]) == "normal"
    assert M.deck_entry_finish({"isFoil": True, "isEtched": True}) == "etched"


def toy():
    cards = {"a": {"name": "A", "finishes": ["nonfoil", "foil"]}, "b": {"name": "B", "finishes": ["nonfoil", "foil"]},
             "c": {"name": "C", "finishes": ["etched"]}, "d": {"name": "D", "finishes": ["nonfoil"], "otherFaceIds": ["d2"]},
             "d2": {"name": "D2", "finishes": ["nonfoil"]}}
    prices = {"a": {"cardmarket": {"normal": 1.0, "foil": 4.0}, "tcgplayer": {"normal": 1.0, "foil": 4.0}},
              "b": {"cardmarket": {"normal": 3.0}, "tcgplayer": {"normal": 3.0}},
              "c": {"cardmarket": {"etched": 10.0}, "tcgplayer": {"etched": 11.0}},
              "d2": {"cardmarket": {"normal": 7.0}, "tcgplayer": {"normal": 7.0}}}
    booster = {"boostersTotalWeight": 4, "boosters": [
        {"weight": 3, "contents": {"main": 2}},
        {"weight": 1, "contents": {"main": 1, "foilMixed": 1}}],
        "sheets": {"main": {"foil": False, "totalWeight": 4, "cards": {"a": 1, "b": 3}},
                   "foilMixed": {"foil": True, "totalWeight": 2, "cards": {"c": 1, "a": 1}}}}
    sealed = {
        "P": {"uuid": "P", "name": "Toy Box", "setCode": "TOY", "category": "box",
              "contents": {"pack": [{"set": "toy", "code": "x"}], "other": [{"name": "box"}],
                           "card": [{"uuid": "d", "finishes": ["nonfoil"]}],
                           "variable": [{"configs": [
                               {"card": [{"uuid": "a", "foil": True}], "variable_config": [{"chance": 1, "weight": 4}]},
                               {"card": [{"uuid": "b"}], "variable_config": [{"chance": 3, "weight": 4}]}]}]}},
        "K": {"uuid": "K", "name": "Toy Pack", "setCode": "TOY", "category": "booster_pack", "cardCount": 2,
              "contents": {"pack": [{"set": "toy", "code": "x"}]}},
    }
    return {"cards": cards, "prices": prices, "boosters": {"TOY/x": booster}, "sealed": sealed, "decks": {},
            "deck_dupes": set(), "sets": {"TOY": {"name": "Toy Set"}},
            "snapshot": {"ecb_usd_per_eur": 1.0855}}


def ev(T, u="P", m="cardmarket", **kw):
    r = P.evaluate(T, u, None, simulate=kw.pop("simulate", False), **kw)
    return r.doc


def test_toy_values():
    T = toy()
    # main: 1.75 draws x 2.5 = 4.375; foilMixed: 0.25 x (10 + 4)/2 = 1.75; card d via face d2 = 7;
    # variable 1/4 x 4 + 3/4 x 3 = 3.25; other = 0
    d = ev(T)
    assert d["status"] == "ok" and d["kind"] == "composite"
    assert d["markets"]["cardmarket"]["value"] == pytest.approx(4.375 + 1.75 + 7 + 3.25)
    assert {n["code"] for n in d["notes"]} >= {"other"}
    assert ev(T, "K")["kind"] == "pack"


def test_toy_cross_market_fill():
    T = toy()
    del T["prices"]["c"]["cardmarket"]
    d = ev(T, "K")
    mk = d["markets"]["cardmarket"]
    # c etched: 11 / 1.0855 = 10.13 (to the cent), counted as converted, not priced
    assert mk["value"] == pytest.approx(4.375 + 0.25 * (10.13 + 4.0) / 2)
    assert mk["coverage"]["converted"] == 1 and mk["coverage"]["missing"] == 0
    assert mk["coverage"]["value_share_unpriced"] == pytest.approx(0.25 * 10.13 / 2 / mk["value"])
    del T["prices"]["c"]["tcgplayer"]
    mk = ev(T, "K")["markets"]["cardmarket"]
    assert mk["value"] == pytest.approx(4.375 + 0.25 * 4.0 / 2) and mk["coverage"]["missing"] == 1


def test_toy_monte_carlo():
    T = toy()
    d = ev(T, simulate=True, n=50_000)
    for x in d["markets"].values():
        assert abs(x["mc"]["z"]) <= 4


# --- quarantine triggers -------------------------------------------------------------------------------------------
def reasons(d):
    return [r["code"] for r in d["reasons"]]


def test_quarantine_unresolved_booster():
    T = toy()
    T["sealed"]["K"]["contents"]["pack"][0]["code"] = "nope"
    d = ev(T, "K")
    assert d["status"] == "quarantined" and reasons(d) == ["unresolved"] and d["markets"] == {}


def test_quarantine_unresolved_card():
    T = toy()
    T["sealed"]["P"]["contents"]["card"][0]["uuid"] = "zzz"
    assert reasons(ev(T)) == ["unresolved"]


def test_quarantine_sheet_weights():
    T = toy()
    T["boosters"]["TOY/x"]["sheets"]["main"]["totalWeight"] = 5
    assert reasons(ev(T, "K")) == ["invariant"]


def test_quarantine_config_weights():
    T = toy()
    T["boosters"]["TOY/x"]["boostersTotalWeight"] = 5
    assert reasons(ev(T, "K")) == ["invariant"]


def test_quarantine_fixed_sheet_partial_draw():
    T = toy()
    T["boosters"]["TOY/x"]["sheets"]["main"]["fixed"] = True
    assert reasons(ev(T, "K")) == ["unsupported"]


def test_quarantine_unknown_contents_kind():
    T = toy()
    T["sealed"]["P"]["contents"]["hologram"] = [{"x": 1}]
    assert reasons(ev(T)) == ["unsupported"]


def test_quarantine_variable_sum():
    T = toy()
    T["sealed"]["P"]["contents"]["variable"][0]["configs"][1]["variable_config"][0]["chance"] = 2
    assert reasons(ev(T)) == ["invariant"]


def test_variable_without_weights_is_flagged():
    T = toy()
    for cf in T["sealed"]["P"]["contents"]["variable"][0]["configs"]:
        del cf["variable_config"]
    d = ev(T)
    assert d["status"] == "ok" and "equal_chances" in {n["code"] for n in d["notes"]}


def test_quarantine_nothing_to_value():
    T = toy()
    T["sealed"]["O"] = {"uuid": "O", "name": "Toy Spindown", "setCode": "TOY", "contents": {"other": [{"name": "x"}]}}
    assert reasons(ev(T, "O")) == ["nothing_to_value"]


def test_quarantine_cardcount_mismatch():
    T = toy()
    T["sealed"]["K"]["cardCount"] = 3
    assert reasons(ev(T, "K")) == ["invariant"]


def test_quarantine_online_product():
    T = toy()
    T["sealed"]["K"]["subtype"] = "mtgo_redemption"
    assert reasons(ev(T, "K")) == ["unsupported"]


def test_quarantine_duplicate_deck_name():
    T = toy()
    T["decks"]["TOY/D"] = {"mainBoard": [{"uuid": "a", "count": 2}]}
    T["sealed"]["K"]["contents"] = {"deck": [{"set": "toy", "name": "D"}]}
    T["sealed"]["K"].pop("cardCount")
    d = ev(T, "K")
    assert d["status"] == "ok" and d["markets"]["cardmarket"]["value"] == 2.0 and d["kind"] == "fixed"
    T["deck_dupes"] = {"TOY/D"}
    assert reasons(ev(T, "K")) == ["unresolved"]


def test_quarantine_too_many_unpriced_in_both_markets():
    T = toy()
    del T["prices"]["c"]["cardmarket"]       # c is filled from TCGplayer: 37% of the Cardmarket value
    d = ev(T, "K")
    assert d["status"] == "ok"
    assert not d["markets"]["cardmarket"]["shown"] and d["markets"]["tcgplayer"]["shown"]
    T["prices"]["a"]["tcgplayer"].pop("foil")
    T["prices"]["b"]["tcgplayer"].pop("normal")
    d = ev(T, "K")
    assert d["status"] == "quarantined" and reasons(d) == ["too_many_unpriced"]


def test_quarantine_z_check(monkeypatch):
    T = toy()
    real = mc.simulate
    monkeypatch.setattr(mc, "simulate", lambda *a, **k: real(*a, **k) + 0.5)   # a biased simulator
    d = ev(T, "K", simulate=True, n=20_000)
    assert reasons(d) == ["z_check"]


def test_product_id():
    T = toy()
    assert P.product_id(T, "P") == "toy-toy-box"
    T["sets"]["TOY"]["name"] = "Toy"
    assert P.product_id(T, "K") == "toy-pack"
    W = {"sealed": {"u": {"name": "Murders at Karlov Manor Commander Deck Deep Clue Sea", "setCode": "MKC"}},
         "sets": {"MKC": {"name": "Murders at Karlov Manor Commander", "parentCode": "MKM"},
                  "MKM": {"name": "Murders at Karlov Manor"}}}
    assert P.product_id(W, "u") == "mkc-commander-deck-deep-clue-sea"


def test_fixture_world_is_not_mutated(W):
    before = copy.deepcopy(W["prices"])
    P.evaluate(W, GOLDEN["products"]["CHK-draft-pack"]["sealed_uuid"], None, simulate=False)
    assert W["prices"] == before
