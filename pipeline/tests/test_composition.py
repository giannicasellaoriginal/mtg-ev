"""Pack composition (DECISIONS 85): invariants on every pilot, hand-computed odds, snapshot texts, irregular shapes.

Offline (Quinn's fixture). The fixture has no set names, so the tests add the few they need.
Regenerate the snapshots after a deliberate change:  python pipeline/tests/test_composition.py --update
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "pipeline")]

from products import composition as C  # noqa: E402
from products import composition_packs as CP  # noqa: E402
from products import composition_words as CW  # noqa: E402
from products import model as M  # noqa: E402
from products import product as P  # noqa: E402
from products import world as Wd  # noqa: E402
from products.sealed_prices import FixtureSealedPrices  # noqa: E402

FIXTURE = ROOT / "pipeline" / "verify" / "fixtures" / "inputs.json"
GOLDEN = json.loads((ROOT / "pipeline" / "verify" / "golden.json").read_text(encoding="utf-8"))
SNAP = Path(__file__).with_name("composition_snapshots.json")
NAMES = {"MKM": "Murders at Karlov Manor", "MKC": "Murders at Karlov Manor Commander", "PLST": "The List",
         "SPG": "Special Guests", "MPS": "Kaladesh Inventions", "KLD": "Kaladesh", "H1R": "Modern Horizons 1 Timeshifts",
         "2X2": "Double Masters 2022", "CHK": "Champions of Kamigawa", "MH2": "Modern Horizons 2"}


def load_world():
    W = Wd.load_fixture(FIXTURE)
    for c, n in NAMES.items():
        W["sets"].setdefault(c, {})["name"] = n
    return W


@pytest.fixture(scope="module")
def W():
    return load_world()


def evaluate_all(W):
    sp = FixtureSealedPrices(W)
    return {pid: P.evaluate(W, row["sealed_uuid"], sp, simulate=False) for pid, row in GOLDEN["products"].items()}


@pytest.fixture(scope="module")
def docs(W):
    return {pid: r.doc for pid, r in evaluate_all(W).items()}


def lines_of(doc):
    return CW.render(doc["composition"])


# --- every pilot ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("pid", sorted(GOLDEN["products"]))
def test_every_pilot_has_a_composition(docs, pid):
    d = docs[pid]
    assert d["status"] == "ok"
    comp = d["composition"]
    assert comp["cards"] == pytest.approx(d["expected_cards"], abs=1e-6)
    assert len(json.dumps(comp, separators=(",", ":")).encode()) <= C.MAX_SIZE
    for line in CW.render(comp):
        assert line.strip()


def check_items(items, total):
    s = 0.0
    for it in items:
        assert it["text"] and isinstance(it["text"], str)
        k = it["cards"] if "cards" in it else it["avg"]
        assert ("cards" in it) != ("avg" in it)
        s += k
        if "odds" in it:
            ps = [o["p"] for o in it["odds"]]
            assert all(0 <= p <= 1 for p in ps)
            assert sum(ps) == pytest.approx(1.0, abs=1e-5)
            assert all(o["text"] for o in it["odds"])
        if "rarity" in it:
            assert sum(it["rarity"].values()) == pytest.approx(k, abs=1e-5)
            assert all(v >= 0 for v in it["rarity"].values())
    assert s == pytest.approx(total, abs=1e-5)


@pytest.mark.parametrize("pid", sorted(GOLDEN["products"]))
def test_composition_invariants(docs, pid):
    comp = docs[pid]["composition"]
    if "items" in comp:                                       # a pack: the slots add up to the pack
        check_items(comp["items"], comp["cards"])
        if "foil" in comp:
            assert 0 < comp["foil"] < 1
    else:                                                     # composite: parts add up to the product
        assert sum(p["count"] * p["cards"] for p in comp["parts"]) == pytest.approx(comp["cards"], abs=1e-5)
        for pk in comp.get("packs", {}).values():
            check_items(pk["items"], pk["cards"])
        for p in comp["parts"]:
            if "odds" in p:
                assert sum(o["p"] for o in p["odds"]) == pytest.approx(1.0, abs=1e-5)


def test_composition_is_generated_not_written(docs):
    """Same shape in, same words out: two packs with the same configuration read the same."""
    assert lines_of(docs["CHK-draft-pack"]) == lines_of(docs["ONS-draft-pack"])   # same sheets structure, same weights


# --- hand-computed odds --------------------------------------------------------------------------------------------
def test_chk_odds_from_config_weights(docs):
    comp = docs["CHK-draft-pack"]["composition"]
    commons = next(i for i in comp["items"] if i["sheets"] == ["common", "foilCommonOrBasic"])
    by = {o["text"]: o["p"] for o in commons["odds"]}
    total = 343000
    assert by["11 common cards"] == pytest.approx((272757 + 12213 + 3953 + 177) / total, abs=1e-6)
    assert by["10 common cards + 1 foil common card"] == pytest.approx((50853 + 2277 + 737 + 33) / total, abs=1e-6)
    # a foil in the pack: any config with a foil sheet
    assert comp["foil"] == pytest.approx(1 - 272757 / total, abs=1e-6)


def test_mkm_play_list_slot_and_foil(docs):
    comp = docs["MKM-play-pack"]["composition"]
    commons = comp["items"][0]
    assert commons["text"] == "7 cards, one of these mixes"
    p = {o["text"]: o["p"] for o in commons["odds"]}
    assert p["7 common cards"] == pytest.approx(35 / 40)
    assert p["6 common cards + 1 card of any rarity from The List and Special Guests"] == pytest.approx(5 / 40)
    assert "foil" not in comp          # every pack has a foil: no odds to give


def test_mythic_odds_single_draw(W, docs):
    comp = docs["CHK-draft-pack"]["composition"]
    rare = next(i for i in comp["items"] if "foilRare" in i["sheets"])
    assert "rarity" not in rare         # rare slot: one rarity only, nothing to split
    comp = docs["M10-draft-pack"]["composition"]
    rm = next(i for i in comp["items"] if i["sheets"] == ["rareMythic"])
    assert rm["text"] == "1 rare or mythic card"
    # 121 weight in all: 68 cards, 1 mythic-weighted at 1 and rares at 2 -> check against the sheet itself
    sh = W["boosters"]["M10/draft"]["sheets"]["rareMythic"]
    myth = sum(w for u, w in sh["cards"].items() if W["cards"][u]["rarity"] == "mythic")
    exp = 40 / 40 * myth / sh["totalWeight"]
    assert rm["rarity"]["mythic"] == pytest.approx(exp, abs=1e-6)


def test_slot_groups(W):
    tree, _ = M.compile_product(W, GOLDEN["products"]["CHK-draft-pack"]["sealed_uuid"])
    pack = tree.items[0][2]
    groups = CP.slot_groups(pack)
    names = sorted(sorted(pack.sheets[i].name for i in g) for g in groups)
    assert names == [["common", "foilCommonOrBasic"], ["foilRare", "rare"], ["foilUncommon", "uncommon"]]


# --- shapes the generator must not guess ------------------------------------------------------------------------------
def test_jumpstart_is_summarised(docs):
    assert lines_of(docs["JMP-pack"]) == ["20 cards per pack", "- one of 121 set packs of 20 cards, each equally likely"]


def test_too_many_varying_sheets_says_less(W):
    tree, _ = M.compile_product(W, GOLDEN["products"]["CHK-draft-pack"]["sealed_uuid"])
    pack = copy.copy(tree.items[0][2])
    old = CP.MAX_VARYING
    CP.MAX_VARYING = 1
    try:
        comp = CP.pack_composition(W, pack)
    finally:
        CP.MAX_VARYING = old
    assert comp["items"][0]["text"].endswith("(the slots vary too much to list)")
    assert comp["cards"] == pytest.approx(15)


def test_oversize_composition_is_left_out(W, monkeypatch):
    monkeypatch.setattr(P, "MAX_SIZE", 10)
    d = P.evaluate(W, GOLDEN["products"]["CHK-draft-pack"]["sealed_uuid"], FixtureSealedPrices(W), simulate=False).doc
    assert d["status"] == "ok" and "composition" not in d


def test_odds_phrase():
    assert CW.odds_phrase(0.125) == "1 in 8"
    assert CW.odds_phrase(0.8) == "80%"
    assert CW.odds_phrase(1 / 3) == "1 in 3"
    assert CW.odds_phrase(0.03) == "1 in 33"
    assert CW.odds_phrase(0.6) == "60%"


# --- snapshot texts ------------------------------------------------------------------------------------------------
SNAPSHOT_PILOTS = ["CHK-draft-pack", "MKM-play-pack", "MKM-collector-pack", "MH2-collector-pack",
                   "MKC-deep-clue-sea", "MKM-play-box", "SLD-sol-ring-promo", "2X2-collector-pack", "JMP-pack",
                   "KLD-draft-pack", "M10-draft-pack", "MH2-draft-pack", "MKM-bundle", "ONS-draft-pack"]


def snapshot_now(docs):
    return {pid: lines_of(docs[pid]) for pid in SNAPSHOT_PILOTS}


@pytest.mark.parametrize("pid", SNAPSHOT_PILOTS)
def test_snapshot_texts(docs, pid):
    snap = json.loads(SNAP.read_text(encoding="utf-8"))
    assert lines_of(docs[pid]) == snap[pid]


if __name__ == "__main__" and "--update" in sys.argv:
    W_ = load_world()
    ds = {pid: r.doc for pid, r in evaluate_all(W_).items()}
    SNAP.write_text(json.dumps(snapshot_now(ds), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("snapshots written:", SNAP)
