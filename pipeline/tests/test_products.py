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


@pytest.fixture(scope="module")
def exact_v05(W):
    """Every pilot under the old v0.5 rule for multi-draw weighted sheets (k x weight / total weight); used only to
    show which pilots the successive-draw rule changes (golden.json follows the successive rule, DECISIONS 80)."""
    sp = FixtureSealedPrices(W)
    M.SUCCESSIVE_EXACT = False
    try:
        return {pid: P.evaluate(W, row["sealed_uuid"], sp, simulate=False) for pid, row in GOLDEN["products"].items()}
    finally:
        M.SUCCESSIVE_EXACT = True


# DECISIONS 80: pilots with a sheet drawn several times without duplicates and unequal weights.
SUCCESSIVE_PILOTS = {"2X2-collector-pack", "MH2-collector-pack", "MH2-draft-pack", "MKM-bundle", "MKM-play-box",
                     "MKM-play-pack"}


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


@pytest.mark.parametrize("pid", sorted(GOLDEN["products"]))
def test_successive_draws_change_only_their_pilots(exact, exact_v05, pid):
    """Equal weights, single draws, duplicates allowed: bit-for-bit the v0.5 values; the pilots in
    SUCCESSIVE_PILOTS differ (their values are checked against golden.json above)."""
    d, d5 = exact[pid].doc, exact_v05[pid].doc
    codes = {n["code"] for n in d["notes"]}
    assert ("successive_draws" in codes) == (pid in SUCCESSIVE_PILOTS)
    for m in M.MARKETS:
        v, v5 = d["markets"][m]["value"], d5["markets"][m]["value"]
        if pid in SUCCESSIVE_PILOTS:
            assert 0 < (v - v5) / v5 < 3e-4, m   # rarer cards gain a little: they are never redrawn
        else:
            assert v == v5 and d["markets"][m]["sellable_by"] == d5["markets"][m]["sellable_by"], m
    assert d["expected_cards"] == pytest.approx(d5["expected_cards"], abs=1e-9)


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


@pytest.mark.parametrize("pid", sorted(GOLDEN["products"]))
def test_slot_sellable_sums_to_product_sellable(exact, pid):
    # DECISIONS 82: slot sellable_by[t] uses the product rule (unit value >= t) restricted to the slot
    for m, x in exact[pid].doc["markets"].items():
        for t, tot in x["sellable_by"].items():
            assert all(set(s["sellable_by"]) == set(x["sellable_by"]) for s in x["slots"])
            assert sum(s["sellable_by"][t] for s in x["slots"]) == pytest.approx(tot, rel=1e-6, abs=1e-5), (m, t)
        for s in x["slots"]:
            assert s["sellable_by"]["0"] == pytest.approx(s["contribution"], abs=1e-9)   # both rounded to 6 dp
            assert s["sellable_by"]["0"] >= s["sellable_by"]["1"] >= s["sellable_by"]["2"] >= s["sellable_by"]["5"]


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


# --- successive weighted draws without duplicates (DECISIONS 80) ---------------------------------------------------
def sheet(w, k_by_config=(2,)):
    w = np.asarray(w, dtype=float)
    return M.SheetModel("s", False, [(str(i), "normal") for i in range(len(w))], w, False, False, False,
                        np.asarray(k_by_config, dtype=float))


def brute_inclusion(w, k):
    """Every ordered draw of k distinct cards, with its successive-sampling probability."""
    from fractions import Fraction
    from itertools import permutations
    pi = [Fraction(0)] * len(w)
    for seq in permutations(range(len(w)), k):
        pr, rem = Fraction(1), Fraction(sum(w))
        for i in seq:
            pr *= Fraction(w[i]) / rem
            rem -= w[i]
        for i in seq:
            pi[i] += pr
    return np.array([float(x) for x in pi])


def test_inclusion_hand_checked():
    # A=2, B=1, C=1, two draws: A is missed only if B then C or C then B: 1 - 2 x (1/4 x 1/3) = 5/6 (k w / sum w = 1)
    pi = sheet([2, 1, 1]).inclusion(2)
    assert np.allclose(pi, [5 / 6, 7 / 12, 7 / 12], rtol=0, atol=1e-15)
    assert np.allclose(sheet([2, 1, 1]).inclusion(3), 1.0) and np.allclose(sheet([2, 1, 1]).inclusion(1), [.5, .25, .25])
    assert np.allclose(sheet([1, 3]).inclusion(2), [1.0, 1.0])
    # k w / sum w can exceed 1 (10 / 12 x 2 = 1.67): the exact chance cannot
    assert np.allclose(sheet([10, 1, 1]).inclusion(2), [1 - 2 * (1 / 12) * (1 / 11), *(2 * [1 / 12 + 10 / 12 / 2 + 1 / 12 / 11])])
    # two draws: p_i + sum_j p_j p_i / (1 - p_j)
    w = np.array([1.0, 2.0, 3.0, 4.0, 10.0])
    p = w / w.sum()
    two = p + np.array([sum(p[j] * p[i] / (1 - p[j]) for j in range(5) if j != i) for i in range(5)])
    assert np.allclose(sheet(w).inclusion(2), two, rtol=1e-13, atol=0)


@pytest.mark.parametrize("w,k", [([1, 1, 2, 3, 3, 5], 3), ([4, 4, 4, 1, 1, 1, 1], 4), ([7, 1, 2, 2, 9], 2),
                                 ([1, 2, 3, 4, 5, 6, 7], 5)])
def test_inclusion_equals_brute_force(w, k):
    pi = sheet(w).inclusion(k)
    assert np.allclose(pi, brute_inclusion(w, k), rtol=1e-13, atol=1e-15)
    assert pi.min() >= 0 and pi.max() <= 1 and pi.sum() == pytest.approx(k, abs=1e-12)


def test_inclusion_equal_weights_and_monotone():
    assert np.allclose(sheet([3] * 8).inclusion(3), 3 / 8)
    pi = sheet([1, 2, 5, 9, 9, 20]).inclusion(4)
    assert np.all(np.diff(pi) >= -1e-15)   # a heavier card is never less likely to be drawn


def test_expected_copies_mix_configs():
    """A sheet drawn once in some configs and twice in others: P(config) x inclusion for its k."""
    sh = sheet([2, 1, 1], (1, 2))
    pk = M.Pack("T/x", "T", np.array([0.25, 0.75]), [sh])
    ec = pk.expected_copies(sh)
    assert np.allclose(ec, 0.25 * np.array([.5, .25, .25]) + 0.75 * np.array([5 / 6, 7 / 12, 7 / 12]))
    assert ec.sum() == pytest.approx(pk.expected_draws(sh), abs=1e-12)


def test_exact_equals_simulation_for_successive_draws():
    """Exact expected copies vs the sampler (successive draws and Efraimidis-Spirakis keys), within 4 SE per card."""
    rng = np.random.default_rng(7)
    for w, k in (([4, 4, 4, 2, 2, 1, 1, 1, 1, 1, 1, 1, 1, 1], 2), ([46, 10, 10, 3, 3, 1, 1, 1], 5)):
        w = np.asarray(w, dtype=float)
        pi, n = sheet(w).inclusion(k), 200_000
        picks = mc.SheetSampler(w).draw(rng, n, k, replace=False)
        freq = np.bincount(picks.ravel(), minlength=len(w)) / n
        assert np.all(np.abs(freq - pi) <= 4 * np.sqrt(pi * (1 - pi) / n) + 1e-12)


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
            "snapshot": {"ecb_usd_per_eur": 1.0855, "prices_today_date": "2026-12-01"}}


def ev(T, u="P", m="cardmarket", **kw):
    r = P.evaluate(T, u, None, simulate=kw.pop("simulate", False), **kw)
    return r.doc


def test_toy_values():
    T = toy()
    # main (DECISIONS 80): 2 draws without duplicates from {a: 1, b: 3} always give both; 1 draw gives a 1/4, b 3/4:
    # 0.75 x (1 + 3) + 0.25 x (0.25 x 1 + 0.75 x 3) = 3.625 (the v0.5 linear mean said 4.375); foilMixed: 0.25 x (10 + 4)/2 = 1.75; card d via face d2 = 7;
    # variable 1/4 x 4 + 3/4 x 3 = 3.25; other = 0
    d = ev(T)
    assert d["status"] == "ok" and d["kind"] == "composite"
    assert d["markets"]["cardmarket"]["value"] == pytest.approx(3.625 + 1.75 + 7 + 3.25)
    assert {n["code"] for n in d["notes"]} >= {"other"}
    assert ev(T, "K")["kind"] == "pack"


def test_toy_cross_market_fill():
    T = toy()
    del T["prices"]["c"]["cardmarket"]
    d = ev(T, "K")
    mk = d["markets"]["cardmarket"]
    # c etched: 11 / 1.0855 = 10.13 (to the cent), counted as converted, not priced
    assert mk["value"] == pytest.approx(3.625 + 0.25 * (10.13 + 4.0) / 2)
    assert mk["coverage"]["converted"] == 1 and mk["coverage"]["missing"] == 0
    assert mk["coverage"]["value_share_unpriced"] == pytest.approx(0.25 * 10.13 / 2 / mk["value"])
    del T["prices"]["c"]["tcgplayer"]
    mk = ev(T, "K")["markets"]["cardmarket"]
    assert mk["value"] == pytest.approx(3.625 + 0.25 * 4.0 / 2) and mk["coverage"]["missing"] == 1


def mc_toy():
    """The toy with independent draws on `main` (allowDuplicates)."""
    T = toy()
    T["boosters"]["TOY/x"]["sheets"]["main"]["allowDuplicates"] = True
    return T


def test_toy_monte_carlo():
    for T, u in ((mc_toy(), "P"), (mc_toy(), "K"), (toy(), "P"), (toy(), "K")):
        d = ev(T, u, simulate=True, n=50_000)
        assert d["status"] == "ok", d["reasons"]
        for x in d["markets"].values():
            assert abs(x["mc"]["z"]) <= 4


def test_pooled_copies_keep_the_z_check_exact():
    """DECISIONS 77: a box of 16 packs takes its packs from one pool; its mean is exactly 16 x the pool's mean."""
    T = mc_toy()
    T["sealed"]["B"] = {"uuid": "B", "name": "Toy Booster Box", "setCode": "TOY", "category": "booster_box",
                        "contents": {"pack": [{"set": "toy", "code": "x", "count": 16}]}}
    tree, _ = M.compile_product(T, "B")
    assert tree.items[0][0] == 16 < mc.COPIES_ALONE
    pack = P.evaluate(T, "K", None, n=40_000).doc["markets"]["cardmarket"]["mc"]
    box = P.evaluate(T, "B", None, n=40_000).doc["markets"]["cardmarket"]["mc"]
    assert box["mean"] == pytest.approx(16 * pack["mean"], rel=1e-12)
    assert box["stderr"] == pytest.approx(16 * pack["stderr"], rel=1e-9)
    assert box["z"] == pytest.approx(pack["z"], rel=1e-9)
    # the spread is that of 16 independent packs: sd(box) = 4 sd(pack) (within sampling error)
    kidx = {k: i for i, k in enumerate([("a", "normal"), ("b", "normal"), ("a", "foil"), ("c", "etched")])}
    V = np.array([[1.0, 3.0, 4.0, 10.0]])
    xs, _ = mc.simulate(M.compile_product(T, "K")[0], V, kidx, n=40_000)
    xb, _ = mc.simulate(tree, V, kidx, n=40_000)
    assert xb[0].std() == pytest.approx(4 * xs[0].std(), rel=0.02)


def test_many_copies_are_simulated_one_by_one():
    """DECISIONS 131: from COPIES_ALONE copies on, no pool: the products are independent, so the simulator's standard
    error is the rows' own s / sqrt(n), and shares of different seeds differ by no more than sampling."""
    T = mc_toy()
    T["sealed"]["B"] = {"uuid": "B", "name": "Toy Booster Box", "setCode": "TOY", "category": "booster_box",
                        "contents": {"pack": [{"set": "toy", "code": "x", "count": 36}]}}
    T["sealed"]["C"] = {"uuid": "C", "name": "Toy Booster Box Case", "setCode": "TOY", "category": "booster_case",
                        "contents": {"sealed": [{"set": "toy", "uuid": "B", "count": 6, "name": "Toy Booster Box"}]}}
    tree, _ = M.compile_product(T, "C")
    assert mc.most_copies(tree) == 216
    kidx = {k: i for i, k in enumerate([("a", "normal"), ("b", "normal"), ("a", "foil"), ("c", "etched")])}
    V = np.array([[1.0, 3.0, 4.0, 10.0]])
    runs = [mc.simulate(tree, V, kidx, seed=s) for s in range(6)]
    for x, se in runs:
        assert x.shape[1] == mc.N_ALONE
        assert se[0] == pytest.approx(x[0].std(ddof=1) / mc.N_ALONE ** 0.5, rel=0.02)
    cut = np.median(runs[0][0][0])
    shares = [(x[0] > cut).mean() for x, _ in runs]
    assert np.std(shares, ddof=1) < 3 * 0.5 / mc.N_ALONE ** 0.5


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
    assert reasons(ev(T, "K")) == ["cardcount_mismatch"]


def set_booster_toy(sheet="theList", code="set"):
    """A Set Booster as MTGJSON has it: 2 cards, plus a List card in 1 of 4 packs (the token/ad slot)."""
    T = toy()
    b = copy.deepcopy(T["boosters"]["TOY/x"])
    b["boosters"] = [{"contents": {"main": 2}, "weight": 3}, {"contents": {"main": 2, sheet: 1}, "weight": 1}]
    b["boostersTotalWeight"] = 4
    b["sheets"][sheet] = {"cards": {"d": 1}, "totalWeight": 1}
    T["boosters"][f"TOY/{code}"] = b
    T["sealed"]["K"]["contents"] = {"pack": [{"set": "toy", "code": code}]}
    return T


def test_set_booster_list_card_in_token_slot():
    # DECISIONS 77: 2.25 expected cards vs cardCount 2 is accepted for The List in a Set Booster, and the card is valued
    T = set_booster_toy()
    T["boosters"]["TOY/set"]["sheets"]["main"]["allowDuplicates"] = True
    d = ev(T, "K", simulate=True, n=20_000)
    assert d["status"] == "ok" and d["expected_cards"] == 2.25
    assert "list_in_token_slot" in {n["code"] for n in d["notes"]}
    assert d["markets"]["cardmarket"]["value"] == pytest.approx(2 * 2.5 + 0.25 * 7.0)   # d priced via its face
    assert abs(d["markets"]["cardmarket"]["mc"]["z"]) <= 4
    assert reasons(ev(set_booster_toy(code="draft"), "K")) == ["cardcount_mismatch"]    # only Set Boosters
    assert reasons(ev(set_booster_toy(sheet="bonus"), "K")) == ["cardcount_mismatch"]   # only The List
    T = set_booster_toy()
    T["sealed"]["K"]["cardCount"] = 3        # fewer cards in the data than in the pack (as UGL): quarantined
    d = ev(T, "K")
    assert reasons(d) == ["cardcount_mismatch"] and "miss a card" in d["reasons"][0]["message"]


def test_quarantine_online_product():
    T = toy()
    T["sealed"]["K"]["subtype"] = "mtgo_redemption"
    assert reasons(ev(T, "K")) == ["unsupported"]


def test_skip_reasons():
    T = toy()
    assert P.skip_reason(T, "K") is None and P.skip_reason(T, "P") is None
    T["sealed"]["K"]["subtype"] = "mtgo_redemption"
    assert P.skip_reason(T, "K")["code"] == "online_product"
    T["sealed"]["O"] = {"uuid": "O", "name": "Spindown", "setCode": "TOY", "contents": {"other": [{"name": "x"}]}}
    T["sealed"]["E"] = {"uuid": "E", "name": "Empty", "setCode": "TOY"}
    T["sealed"]["S"] = {"uuid": "S", "name": "Case of spindowns", "setCode": "TOY",
                        "contents": {"sealed": [{"uuid": "O", "count": 6}]}}
    T["sealed"]["U"] = {"uuid": "U", "name": "Case of something", "setCode": "TOY",
                        "contents": {"sealed": [{"uuid": "missing"}]}}
    assert [P.skip_reason(T, u)["code"] for u in "OES"] == ["no_card_contents"] * 3
    assert P.skip_reason(T, "U") is None    # an unresolved reference is evaluated and quarantined, not skipped


def test_build_with_workers_equals_sequential(tmp_path):
    """The full build in worker processes writes the same files as the sequential one; status.json counts reasons."""
    import build_products as B
    W = Wd.load_fixture(FIXTURE)
    uuids = [GOLDEN["products"][k]["sealed_uuid"] for k in ("CHK-draft-pack", "MKM-play-box", "MKC-deep-clue-sea")]
    outs = []
    for workers in (1, 2):
        out = tmp_path / f"w{workers}"
        B.build(uuids, W, FixtureSealedPrices(W), out, 2_000, 0.0, write_history=False, workers=workers,
                source="fixture", verbose=False)
        outs.append(out)
    for sub in ("products", "sets", "cards"):
        a = sorted(p.name for p in (outs[0] / sub).iterdir())
        assert a == sorted(p.name for p in (outs[1] / sub).iterdir()) and a
        for name in a:
            assert (outs[0] / sub / name).read_bytes() == (outs[1] / sub / name).read_bytes(), name
    st = json.loads((outs[1] / "status.json").read_text(encoding="utf-8"))
    assert st["counts"]["evaluated"] == 3 and st["counts"]["ok"] == 3 and st["counts_by_reason"]["skipped"] == {}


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
    T = mc_toy()
    assert ev(T, "K", simulate=True, n=20_000)["status"] == "ok"
    real = mc.simulate
    def biased(*a, **k):   # a biased simulator
        x, se = real(*a, **k)
        return x + 0.5, se
    monkeypatch.setattr(mc, "simulate", biased)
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


def test_mojibake_card_numbers_are_repaired():
    """DECISIONS 77: UTF-8 read as Windows-1252 ("310â€ ") is repaired in the engine; real text is left alone."""
    for good in ("310†", "1★", "633Φ", "Æther Vial", "Lim-Dûl's Vault", "Dandân", "Ifh-Bíff Efreet", "Jötun Grunt",
                 "Sol Ring", "", "A–B"):
        bad = good.encode("utf-8").decode("cp1252", errors="replace")
        assert Wd.fix_mojibake(good) == good
        if "�" not in bad:
            assert Wd.fix_mojibake(bad) == good, bad
            assert Wd.fix_mojibake(bad.encode("utf-8").decode("cp1252")) == good   # mis-decoded twice
    assert Wd.fix_mojibake("310â€ ") == "310†"
    assert Wd.fix_mojibake(None) is None
    cards = {"x": {"name": "Fanatical Strength", "number": "310â€ "},
             "y": {"name": "Sol Ring", "number": "1"}}
    assert Wd.repair_cards(cards) == 1 and cards["x"]["number"] == "310†" and cards["y"]["number"] == "1"
    cards["z"] = {"number": "200â˜…"}
    world = Wd.make_world({"cards": cards, "boosters": {}, "decks": {}, "sealed": {}, "sets": {}, "meta": {}}, None)
    assert world["cards"]["z"]["number"] == "200★" and world["repaired_text"] == 1


def test_fixture_world_is_not_mutated(W):
    before = copy.deepcopy(W["prices"])
    P.evaluate(W, GOLDEN["products"]["CHK-draft-pack"]["sealed_uuid"], None, simulate=False)
    assert W["prices"] == before


def test_summarize_all_values_equal():
    """A product whose simulated value never varies (a fixed deck) must still give a histogram (DECISIONS 77)."""
    for v in (0.0, 0.004, 3.5):
        st = mc.summarize(np.full(1000, v), v, [1.0, 5.0])
        assert st["z"] == 0.0 and abs(st["mean"] - v) < 1e-12
        e = st["hist"]["edges"]
        assert all(b > a for a, b in zip(e, e[1:])) and abs(sum(st["hist"]["shares"]) - 1) < 1e-4
