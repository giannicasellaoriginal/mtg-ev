"""Tests for the independent reference implementation. Offline: everything comes from fixtures/inputs.json."""
import itertools
import json
import os
import random
from fractions import Fraction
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


def test_chk_tcgplayer_matches_live_with_fx_fill(F):
    """DECISIONS 52/70: the 4 foil commons with no TCGplayer price take Cardmarket x ECB 1.0855, to the cent."""
    assert F["snapshot"]["ecb_usd_per_eur"] == ECB_USD_PER_EUR
    pr = R.Pricer(F, "tcgplayer")
    r = R.sealed_ev(F, F["pilots"]["CHK-draft-pack"], "tcgplayer", pr)
    assert len(r.unpriced) == 4 and len(pr.filled) == 4
    assert r.ev == pytest.approx(LIVE_CHK["tcgplayer"], abs=1e-9)
    for (u, fin), p in pr.filled.items():
        assert p == round(F["prices"][u]["cardmarket"][fin] * ECB_USD_PER_EUR, 2)
    assert 0 < r.unpriced_value_share < 0.001


def test_fill_off_gives_strict_zero_rule(F):
    R.CROSS_MARKET_FILL = False
    try:
        assert ev(F, "CHK-draft-pack", "tcgplayer").ev == pytest.approx(12.325933566152969, abs=1e-9)
    finally:
        R.CROSS_MARKET_FILL = True


def test_hidden_markets(F):
    """DECISIONS 70: hide a market whose unpriced value share is over 10%."""
    res = R.compute_all(F)
    hidden = sorted((pid, m) for pid, row in res.items() for m in R.MARKETS if not row[m]["shown"])
    assert hidden == [("MH2-collector-pack", "cardmarket"), ("MKM-collector-pack", "tcgplayer")]
    for pid, row in res.items():
        for m in R.MARKETS:
            assert row[m]["shown"] == (row[m]["unpriced_value_share"] <= R.HIDE_SHARE)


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
            assert now[pid][m]["unpriced_value_share"] == pytest.approx(row[m]["unpriced_value_share"], abs=1e-6)
            assert now[pid][m]["shown"] == row[m]["shown"], (pid, m)


# --- successive weighted draws without replacement (PM ruling 2026-12-10) -------------------------
def brute_inclusion(ws, k):
    """Exact inclusion probability of each card, by enumerating every ordered draw (probabilities multiplied)."""
    inc = [Fraction(0)] * len(ws)
    for perm in itertools.permutations(range(len(ws)), k):
        p, rem = Fraction(1), sum(ws)
        for i in perm:
            p *= Fraction(ws[i], rem)
            rem -= ws[i]
        for i in perm:
            inc[i] += p
    return inc


def test_successive_hand_example():
    inc = R.inclusion_probabilities([2, 1, 1], 2)
    assert inc == {2: Fraction(5, 6), 1: Fraction(7, 12)}          # by hand: P(A) = 1 - P(B,C first two) = 1 - 1/4*1/3 - 1/4*1/3
    assert inc[2] != Fraction(2 * 2, 4)                            # NOT k*w/W = 1
    assert inc[2] + 2 * inc[1] == 2                                # always exactly k cards


def test_successive_matches_brute_force():
    rng = random.Random(20261210)
    for _ in range(300):
        n = rng.randint(1, 6)
        ws = [rng.randint(1, 5) for _ in range(n)]
        k = rng.randint(1, n)
        b, r = brute_inclusion(ws, k), R.inclusion_probabilities(ws, k)
        assert all(r[w] == b[i] for i, w in enumerate(ws)), (ws, k)
        assert sum(r[w] for w in ws) == k


def test_successive_reduces_to_linear():
    assert R.inclusion_probabilities([3, 3, 3, 3], 2) == {3: Fraction(1, 2)}      # equal weights
    ws = [1, 2, 5, 5, 9]
    assert R.inclusion_probabilities(ws, 1) == {w: Fraction(w, 22) for w in set(ws)}   # k = 1
    assert set(R.inclusion_probabilities(ws, 5).values()) == {Fraction(1)}            # k = n


def test_expected_copies_toy_sheet():
    T = toy()["boosters"]["TOY/x"]
    ec = R.expected_copies(T)
    # main: a=1, b=3. 3/4 of packs draw k=2: P(a)=1/4*... both distinct -> a and b each 1 copy; 1/4 draw k=1: a 1/4, b 3/4
    assert ec[("main", "a")] == Fraction(3, 4) * 1 + Fraction(1, 4) * Fraction(1, 4)
    assert ec[("main", "b")] == Fraction(3, 4) * 1 + Fraction(1, 4) * Fraction(3, 4)
    R.SUCCESSIVE = False
    try:
        assert R.expected_copies(T)[("main", "a")] == Fraction(3, 4) * Fraction(1, 2) + Fraction(1, 16)
    finally:
        R.SUCCESSIVE = True
    T["sheets"]["main"]["allowDuplicates"] = True       # independent draws: linear mean again
    assert R.expected_copies(T)[("main", "a")] == Fraction(3, 4) * Fraction(1, 2) + Fraction(1, 16)


def test_monte_carlo_successive_matches_exact_on_small_sheet():
    """Own MC (redraw-until-new) vs exact fractions on weights 5,1,1,1,1,1 with k=3 (not a pilot; a toy fixture)."""
    ws = {f"c{i}": w for i, w in enumerate([5, 1, 1, 1, 1, 1])}
    F = {"boosters": {"T/x": {"boostersTotalWeight": 1, "boosters": [{"weight": 1, "contents": {"s": 3}}],
                              "sheets": {"s": {"foil": False, "totalWeight": 10, "cards": ws}}}},
         "cards": {u: {"finishes": ["nonfoil"]} for u in ws},
         "prices": {u: {"cardmarket": {"normal": 100.0 if u == "c0" else 0.0}} for u in ws},
         "snapshot": {"ecb_usd_per_eur": 1.0855}}
    exact = float(R.expected_copies(F["boosters"]["T/x"])[("s", "c0")]) * 100.0
    mu, se = MC.mean_se(MC.simulate(F, "T/x", "cardmarket", 40_000, seed=5))
    assert abs(mu - exact) <= 4 * se, (exact, mu, se)


# --- rules on toy data ---------------------------------------------------------------------------
def toy():
    cards = {"a": {"finishes": ["nonfoil", "foil"]}, "b": {"finishes": ["nonfoil", "foil"]},
             "c": {"finishes": ["etched"]}, "d": {"finishes": ["nonfoil"], "otherFaceIds": ["d2"]},
             "d2": {"finishes": ["nonfoil"]}}
    prices = {"a": {"cardmarket": {"normal": 1.0, "foil": 4.0}}, "b": {"cardmarket": {"normal": 3.0}},
              "c": {"cardmarket": {"normal": 0.5, "foil": 2.0, "etched": 10.0}}, "d2": {"cardmarket": {"normal": 7.0}}}
    booster = {"boostersTotalWeight": 4, "boosters": [
        {"weight": 3, "contents": {"main": 2}},
        {"weight": 1, "contents": {"main": 1, "foilMixed": 1}}],
        "sheets": {"main": {"foil": False, "totalWeight": 4, "cards": {"a": 1, "b": 3}},
                   "foilMixed": {"foil": True, "totalWeight": 2, "cards": {"c": 1, "a": 1}}}}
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
    # main (a=1 EUR w1, b=3 EUR w3): 3/4 of packs draw 2 distinct cards (= both, 4 EUR); 1/4 draw 1 (mean 2.5)
    # -> 3 + 0.625 = 3.625. foilMixed: 0.25 draws, c etched 10 (etched-only card), a foil 4 -> mean 7 -> 1.75
    r = R.pack_ev(T, "TOY/x", "cardmarket")
    assert r.ev == pytest.approx(3.625 + 1.75)
    assert r.unpriced == set()
    # composite: pack + card d (face fallback to d2 = 7) + variable 1/4*4 + 3/4*3 + other 0
    s = R.sealed_ev(T, "P", "cardmarket")
    assert s.ev == pytest.approx(5.375 + 7 + 1 + 2.25)
    assert "other contents valued 0" in s.flags


def test_toy_missing_and_finish():
    T = toy()
    T["snapshot"] = {"ecb_usd_per_eur": 1.0855}
    del T["prices"]["c"]["cardmarket"]["etched"]
    r = R.pack_ev(T, "TOY/x", "cardmarket")
    assert r.unpriced == {("c", "etched")}           # no silent borrowing of the foil price
    assert r.ev == pytest.approx(3.625 + 0.25 * 4.0 / 2)
    T["prices"]["c"]["tcgplayer"] = {"etched": 11.0}  # other market x ECB, to the cent: 11 / 1.0855 = 10.13
    pr = R.Pricer(T, "cardmarket")
    r = R.pack_ev(T, "TOY/x", "cardmarket", pr)
    assert pr.filled == {("c", "etched"): 10.13} and r.unpriced == {("c", "etched")}
    assert r.filled_value == pytest.approx(0.25 * 10.13 / 2)
    assert r.ev == pytest.approx(3.625 + 0.25 * (10.13 + 4.0) / 2)
    assert R.sheet_finish("foilCommon", {"foil": True}, {"finishes": ["etched", "foil"]}) == "foil"
    assert R.sheet_finish("etchedRare", {"foil": True}, {"finishes": ["etched", "foil"]}) == "etched"
    assert R.sheet_finish("x", {"foil": True}, {"finishes": ["etched"]}) == "etched"
    assert R.sheet_finish("x", {"foil": False}, {"finishes": ["etched"]}) == "normal"
    assert R.sheet_finish("etchedBasic", {"foil": True}, {"finishes": ["foil", "nonfoil"]}) == "etched"   # DECISIONS 69
