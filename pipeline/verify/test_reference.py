"""Tests for the independent reference implementation. Offline: everything comes from fixtures/inputs.json."""
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import handcheck  # noqa: E402
import montecarlo as MC  # noqa: E402
import reference as R  # noqa: E402

ECB_USD_PER_EUR = 1.0855   # ECB reference rate 2026-12-10, used by the live site for its cross-market fill
LIVE_CHK = {"cardmarket": 5.808395385232744, "tcgplayer": 12.327940159559539}   # data/out/chk.json, 2026-12-10


@pytest.fixture(scope="module")
def F():
    return R.load()


def ev(F, pid, m):
    return R.sealed_ev(F, F["pilots"][pid], m)


# --- fixture integrity ---------------------------------------------------------------------------
def test_fixture_snapshot(F):
    s = F["snapshot"]
    assert s["mtgjson_date"] == "2026-12-10" and s["prices_today_date"] == "2026-12-10"
    assert s["price_dates_seen"] == ["2026-12-10"]
    assert os.path.getsize(R.FIXTURE) < 5e6
    assert F["missing_cards"] == []
    for b in F["boosters"].values():
        for sh in b["sheets"].values():
            assert all(u in F["cards"] for u in sh["cards"])
    assert len(F["pilots"]) == 14


def test_expected_cards_per_pack_match_cardcount(F):
    """Σ expected copies = the product's cardCount (an independent count published by MTGJSON)."""
    checked = 0
    for pid, uuid in F["pilots"].items():
        p = F["sealed"][uuid]
        if list(p["contents"]) == ["pack"] and "cardCount" in p:
            tot = sum(R.expected_copies(F["boosters"][MC.booster_of(F, pid)]).values())
            assert tot == p["cardCount"], (pid, float(tot), p["cardCount"])
            checked += 1
    assert checked >= 3


# --- the live site, CHK 2026-12-10 ---------------------------------------------------------------
def test_chk_cardmarket_matches_live_exactly(F):
    assert ev(F, "CHK-draft-pack", "cardmarket").ev == pytest.approx(LIVE_CHK["cardmarket"], abs=1e-9)


def test_chk_tcgplayer_matches_live_after_documented_fill(F):
    r = ev(F, "CHK-draft-pack", "tcgplayer")
    assert len(r.unpriced) == 4
    assert round(r.ev, 2) == round(LIVE_CHK["tcgplayer"], 2) == 12.33
    # the 0.0020 gap is exactly the live site's FX fill of the 4 unpriced foil commons
    b = F["boosters"]["CHK/draft"]
    ec = R.expected_copies(b)
    fill = 0.0
    for (s, u), e in ec.items():
        fin = R.sheet_finish(s, b["sheets"][s], F["cards"][u])
        if (u, fin) in r.unpriced:
            fill += float(e) * round(F["prices"][u]["cardmarket"][fin] * ECB_USD_PER_EUR, 2)
    assert r.ev + fill == pytest.approx(LIVE_CHK["tcgplayer"], abs=1e-9)


def test_handcheck_equals_reference(F):
    totals = handcheck.main()
    for key, pid in (("CHK/draft", "CHK-draft-pack"), ("M10/draft", "M10-draft-pack")):
        for m in R.MARKETS:
            assert float(totals[(key, m)]) == pytest.approx(ev(F, pid, m).ev, abs=1e-9)


# --- Monte Carlo cross-check ---------------------------------------------------------------------
@pytest.mark.parametrize("pid", MC.PACK_PRODUCTS)
def test_monte_carlo_within_4_se(F, pid):
    for j, m in enumerate(R.MARKETS):
        mu, se = MC.mean_se(MC.simulate(F, MC.booster_of(F, pid), m, 20_000, seed=1234 + j))
        ref = ev(F, pid, m).ev
        assert abs(mu - ref) <= 4 * se, (pid, m, ref, mu, se)


# --- composite identities ------------------------------------------------------------------------
def test_box_is_36_packs(F):
    for m in R.MARKETS:
        assert ev(F, "MKM-play-box", m).ev == pytest.approx(36 * ev(F, "MKM-play-pack", m).ev, rel=1e-12)


def test_bundle_decomposition(F):
    pr = R.Pricer(F, "cardmarket")
    pack = ev(F, "MKM-play-pack", "cardmarket").ev
    land = R.deck_ev(F, "MKM/Murders at Karlov Manor Bundle Land Pack", "cardmarket", pr).ev
    ferox = pr.price("3d459fbd-76c6-5dc0-8f38-b0f115053a5d", "foil")
    assert ev(F, "MKM-bundle", "cardmarket").ev == pytest.approx(9 * pack + land + ferox, rel=1e-12)


def test_commander_deck_decomposition(F):
    pr = R.Pricer(F, "tcgplayer")
    deck = R.deck_ev(F, "MKC/Deep Clue Sea", "tcgplayer", pr).ev
    sample = R.pack_ev(F, "MKM/collector-sample", "tcgplayer", pr).ev
    assert ev(F, "MKC-deep-clue-sea", "tcgplayer").ev == pytest.approx(deck + sample, rel=1e-12)
    dk = F["decks"]["MKC/Deep Clue Sea"]
    assert sum(e["count"] for b in ("commander", "mainBoard") for e in dk[b]) == 100


def test_jumpstart_fixed_sheets(F):
    b = F["boosters"]["JMP/jumpstart"]
    assert len(b["boosters"]) == 121
    for cf in b["boosters"]:
        (s, n), = cf["contents"].items()
        assert b["sheets"][s]["fixed"] and n == b["sheets"][s]["totalWeight"] == 20
    assert sum(R.expected_copies(b).values()) == 20


def test_sld_single_card(F):
    for m in R.MARKETS:
        r = ev(F, "SLD-sol-ring-promo", m)
        assert r.ev == F["prices"]["26b39849-6e36-58f3-9ac4-55eb4cfa4219"][m]["foil"]


# --- golden values -------------------------------------------------------------------------------
def test_golden_values(F):
    with open(R.GOLDEN, encoding="utf-8") as f:
        golden = json.load(f)
    assert golden["snapshot"] == F["snapshot"]
    now = R.compute_all(F)
    assert set(now) == set(golden["products"])
    for pid, row in golden["products"].items():
        for m in R.MARKETS:
            assert now[pid][m]["ev_full"] == pytest.approx(row[m]["ev_full"], abs=1e-6), (pid, m)
            assert now[pid][m]["unpriced"] == row[m]["unpriced"], (pid, m)


# --- rules on toy data ---------------------------------------------------------------------------
def toy():
    cards = {"a": {"finishes": ["nonfoil", "foil"]}, "b": {"finishes": ["nonfoil", "foil"]},
             "c": {"finishes": ["etched", "foil", "nonfoil"]}, "d": {"finishes": ["nonfoil"], "otherFaceIds": ["d2"]},
             "d2": {"finishes": ["nonfoil"]}}
    prices = {"a": {"cardmarket": {"normal": 1.0, "foil": 4.0}}, "b": {"cardmarket": {"normal": 3.0}},
              "c": {"cardmarket": {"normal": 0.5, "foil": 2.0, "etched": 10.0}}, "d2": {"cardmarket": {"normal": 7.0}}}
    booster = {"boostersTotalWeight": 4, "boosters": [
        {"weight": 3, "contents": {"main": 2}},
        {"weight": 1, "contents": {"main": 1, "foilEtched": 1}}],
        "sheets": {"main": {"foil": False, "totalWeight": 4, "cards": {"a": 1, "b": 3}},
                   "foilEtched": {"foil": True, "totalWeight": 2, "cards": {"c": 1, "a": 1}}}}
    sealed = {"P": {"name": "toy", "contents": {"pack": [{"set": "toy", "code": "x"}], "other": [{"name": "box"}],
                                                 "card": [{"uuid": "d", "finishes": ["nonfoil"]}],
                                                 "variable": [{"configs": [
                                                     {"card": [{"uuid": "a", "foil": True}],
                                                      "variable_config": [{"chance": 1, "weight": 4}]},
                                                     {"card": [{"uuid": "b"}],
                                                      "variable_config": [{"chance": 3, "weight": 4}]}]}]}}}
    return {"cards": cards, "prices": prices, "boosters": {"TOY/x": booster}, "sealed": sealed, "decks": {}}


def test_toy_rules():
    T = toy()
    # E[main] = (3*2 + 1*1)/4 = 1.75 draws, mean price (1*1 + 3*3)/4 = 2.5 -> 4.375
    # foilEtched: 0.25 draws, c etched 10 (sheet name says etched), a foil 4 -> mean 7 -> 1.75
    r = R.pack_ev(T, "TOY/x", "cardmarket")
    assert r.ev == pytest.approx(4.375 + 1.75)
    assert r.unpriced == set()
    # composite: pack + card d (face fallback to d2 = 7) + variable 1/4*4 + 3/4*3 + other 0
    s = R.sealed_ev(T, "P", "cardmarket")
    assert s.ev == pytest.approx(6.125 + 7 + 1 + 2.25)
    assert "other contents valued 0" in s.flags


def test_toy_missing_and_finish():
    T = toy()
    del T["prices"]["c"]["cardmarket"]["etched"]
    r = R.pack_ev(T, "TOY/x", "cardmarket")
    assert r.unpriced == {("c", "etched")}           # no silent borrowing of the foil price
    assert r.ev == pytest.approx(4.375 + 0.25 * 4.0 / 2)
    assert R.sheet_finish("foilCommon", {"foil": True}, {"finishes": ["etched", "foil"]}) == "foil"
    assert R.sheet_finish("etchedRare", {"foil": True}, {"finishes": ["etched", "foil"]}) == "etched"
    assert R.sheet_finish("x", {"foil": True}, {"finishes": ["etched"]}) == "etched"
    assert R.sheet_finish("x", {"foil": False}, {"finishes": ["etched"]}) == "normal"
