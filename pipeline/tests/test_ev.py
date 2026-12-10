import json
from pathlib import Path

import numpy as np
import pytest

import build_data
import ev
import history
import sources

CACHE_SET = Path(__file__).resolve().parents[1] / "cache" / "CHK.json"

# Toy pack, verified by hand:
#   sheet C (non-foil): a = 1.00, b = 3.00, equal weights -> mean 2.00
#   sheet R (non-foil): r = 10.00                          -> mean 10.00
#   config 1: 1 C + 1 R, weight 3 (p = 0.75)
#   config 2: 1 C,       weight 1 (p = 0.25)
#   E[#C] = 1, E[#R] = 0.75  ->  EV = 1 * 2 + 0.75 * 10 = 9.50
PRICES = {"a": 1.0, "b": 3.0, "r": 10.0}
TOY = ev.Booster(
    configs=[ev.PackConfig(3, {"C": 1, "R": 1}), ev.PackConfig(1, {"C": 1})],
    sheets={"C": ev.Sheet("C", False, {"a": 1, "b": 1}), "R": ev.Sheet("R", False, {"r": 1})},
)


def toy_values(prices=PRICES):
    return {s: ev.sheet_values(sh, lambda cid, foil: prices.get(cid)) for s, sh in TOY.sheets.items()}


def test_toy_pack_ev_by_hand():
    assert ev.pack_ev(TOY, toy_values()) == pytest.approx(9.5)


def test_toy_contributions_sum_to_ev():
    rows = ev.card_contributions(TOY, toy_values())
    by_id = {r["id"]: r["contribution"] for r in rows}
    assert by_id == pytest.approx({"a": 0.5, "b": 1.5, "r": 7.5})
    assert sum(by_id.values()) == pytest.approx(9.5)


def test_toy_monte_carlo_matches_analytic():
    (sim,) = ev.simulate(TOY, [toy_values()], n_packs=50_000, seed=1)
    s = ev.summarize(sim, [5], bins=10)
    assert abs(s["mean"] - 9.5) < 4 * s["stderr"]
    # Packs are worth 1, 3, 11 or 13; P(> 5) = P(config 1) = 0.75.
    assert set(np.unique(sim)) <= {1.0, 3.0, 11.0, 13.0}
    assert s["prob_exceed"]["5"] == pytest.approx(0.75, abs=0.01)
    assert sum(s["histogram"]["counts"]) == 50_000


def test_draw_without_replacement_within_sheet():
    b = ev.Booster([ev.PackConfig(1, {"C": 2})], {"C": TOY.sheets["C"]})
    (sim,) = ev.simulate(b, [toy_values()], n_packs=1000, seed=2)
    assert np.all(sim == 4.0)  # always a + b, never a + a or b + b


def test_slot_probabilities_sum_to_one_toy():
    assert TOY.config_probs().sum() == pytest.approx(1.0)
    for sv in toy_values().values():
        assert sv.probs.sum() == pytest.approx(1.0)


@pytest.mark.skipif(not CACHE_SET.exists(), reason="run build_data.py once to cache CHK.json")
def test_slot_probabilities_sum_to_one_chk():
    booster, _ = sources.parse_booster(json.loads(CACHE_SET.read_text(encoding="utf-8")))
    assert booster.config_probs().sum() == pytest.approx(1.0)
    for sh in booster.sheets.values():
        sv = ev.sheet_values(sh, lambda cid, foil: 1.0)
        assert sv.probs.sum() == pytest.approx(1.0)
    # Every configuration is a 15-card pack.
    assert all(sum(c.contents.values()) == 15 for c in booster.configs)


def test_missing_price_rule():
    prices = {"a": 1.0, "b": None, "r": 10.0}
    vals = toy_values(prices)
    assert vals["C"].missing == ["b"]
    assert vals["C"].values.tolist() == [1.0, ev.MISSING_PRICE_VALUE]
    # EV = 1 * (1 + 0) / 2 + 0.75 * 10 = 8.0
    assert ev.pack_ev(TOY, vals) == pytest.approx(8.0)
    for bad in (None, float("nan"), 0.0, -1.0):
        assert ev.apply_missing_rule(bad) == (ev.MISSING_PRICE_VALUE, True)


def test_full_ev_has_no_threshold():
    # Full EV counts every card at its price, however cheap: a 0.01 card still adds value.
    prices = {"a": 0.01, "b": 3.0, "r": 10.0}
    # EV = 1 * (0.01 + 3) / 2 + 0.75 * 10 = 9.005
    assert ev.pack_ev(TOY, toy_values(prices)) == pytest.approx(9.005)


def test_ev_excluding_bulk_at_threshold_2():
    # Threshold 2.00: a (1.00) is bulk -> 0; b (3.00) and r (10.00) keep their price.
    exb = {s: ev.exclude_bulk(sv, 2.0) for s, sv in toy_values().items()}
    assert exb["C"].values.tolist() == [0.0, 3.0]
    # EV ex bulk = 1 * (0 + 3) / 2 + 0.75 * 10 = 9.00 (full EV is 9.50)
    assert ev.pack_ev(TOY, exb) == pytest.approx(9.0)
    # Exactly at the threshold is NOT bulk; just below is.
    at = {s: ev.exclude_bulk(sv, 2.0) for s, sv in toy_values({"a": 2.0, "b": 1.99, "r": 10.0}).items()}
    assert at["C"].values.tolist() == [2.0, 0.0]
    # Monte Carlo on the same packs agrees with the analytic bulk-excluded EV.
    sim_full, sim_exb = ev.simulate(TOY, [toy_values(), exb], n_packs=50_000, seed=3)
    s = ev.summarize(sim_exb, [5], bins=10)
    assert abs(s["mean"] - 9.0) < 4 * s["stderr"]
    assert np.all(sim_exb <= sim_full)


def test_missing_price_list_output():
    vals = toy_values({"a": 1.0, "b": None, "r": None})
    assert vals["C"].missing == ["b"] and vals["R"].missing == ["r"]
    # Missing cards stay 0 (and stay listed) after bulk exclusion.
    exb = ev.exclude_bulk(vals["C"], 2.0)
    assert exb.missing == ["b"] and exb.values.tolist() == [0.0, 0.0]
    # The list written to chk.json: one row per unpriced sheet entry, with finish and sheet.
    foil_toy = ev.Booster(TOY.configs, {"C": TOY.sheets["C"], "R": ev.Sheet("R", True, {"r": 1})})
    cards = {"a": {"name": "A", "number": "1"}, "b": {"name": "B", "number": "2"}, "r": {"name": "R", "number": "3"}}
    assert build_data.missing_price_list(foil_toy, vals, cards) == [
        {"name": "B", "number": "2", "finish": "normal", "sheet": "C"},
        {"name": "R", "number": "3", "finish": "foil", "sheet": "R"},
    ]


def test_history_upsert_is_idempotent_per_date(tmp_path):
    path = tmp_path / "history" / "chk.jsonl"
    day1 = {"date": "2026-12-10", "source": "daily", "markets": {"cardmarket": {"ev_full": 5.0}}}
    day1b = {"date": "2026-12-10", "source": "daily", "markets": {"cardmarket": {"ev_full": 5.5}}}
    day0 = {"date": "2026-12-09", "source": "daily", "markets": {"cardmarket": {"ev_full": 4.0}}}
    history.upsert(path, day1)
    history.upsert(path, day1)
    assert history.read(path) == [day1]
    history.upsert(path, day1b)  # same date again: replaced, not appended
    assert history.read(path) == [day1b]
    history.upsert(path, day0)  # earlier date: kept sorted
    assert [r["date"] for r in history.read(path)] == ["2026-12-09", "2026-12-10"]
    assert len(path.read_text(encoding="utf-8").splitlines()) == 2


def test_backfill_never_replaces_daily(tmp_path):
    path = tmp_path / "chk.jsonl"
    daily = {"date": "2026-12-09", "source": "daily", "markets": {"m": {"ev_full": 5.0}}}
    back = {"date": "2026-12-09", "source": "backfill", "markets": {"m": {"ev_full": 4.0}}}
    history.upsert(path, daily)
    history.upsert(path, back)
    assert history.read(path) == [daily]
    # The other way round: a daily build replaces a backfilled day.
    path2 = tmp_path / "chk2.jsonl"
    history.upsert(path2, back)
    history.upsert(path2, daily)
    assert history.read(path2) == [daily]


def test_history_keyed_by_price_date():
    m = {"currency": "EUR", "ev_full": 5.0, "ev_ex_bulk": 3.0, "mc": {"median": 3.2, "p10": 1.6, "p90": 12.0},
         "prices_as_of": "2026-12-09", "price_coverage": {"priced": 594, "total": 594}}
    data = {"generated_at": "2026-12-10T12:30:00Z", "sources": {"mtgjson_version": "x"}, "markets": {"cardmarket": m}}
    snap = history.snapshot(data)
    assert snap["date"] == "2026-12-09" and snap["built"] == "2026-12-10" and snap["source"] == "daily"
    assert snap["markets"]["cardmarket"]["priced"] == 594
    # A line in the first v0.2 format (keyed by build date, no source) is re-keyed to its price date.
    old = {"date": "2026-12-10", "mtgjson_version": "x", "markets": {"cardmarket": {"prices_as_of": "2026-12-09"}}}
    new = history.normalize(old)
    assert new["date"] == "2026-12-09" and new["built"] == "2026-12-10" and new["source"] == "daily"


def test_retail_price_on_exact_date_only():
    obj = {"paper": {"cardmarket": {"retail": {"normal": {"2026-12-07": 1.0, "2026-12-09": 2.0}}}}}
    assert sources.retail_price(obj, "cardmarket", "normal") == (2.0, "2026-12-09")  # latest
    assert sources.retail_price(obj, "cardmarket", "normal", "2026-12-07") == (1.0, "2026-12-07")
    # No price on 2026-12-08: missing, never carried forward from the 7th.
    assert sources.retail_price(obj, "cardmarket", "normal", "2026-12-08") == (None, None)
    assert sources.price_dates({"u": obj}, "cardmarket") == ["2026-12-07", "2026-12-09"]


def test_flip_card_faces_not_double_counted():
    cards = {
        "A": {"name": "X // Y", "side": "a", "otherFaceIds": ["B"]},
        "B": {"name": "X // Y", "side": "b", "otherFaceIds": ["A"]},
        "C": {"name": "Z"},
    }
    norm, fixes = sources.normalize_flip_faces({"A": 1, "B": 1, "C": 1}, cards)
    assert norm == {"A": 1, "C": 1} and fixes == 1
    norm, fixes = sources.normalize_flip_faces({"B": 1}, cards)
    assert norm == {"A": 1} and fixes == 1


def test_full_card_list_sums_to_ev():
    vals = toy_values({"a": 1.0, "b": None, "r": 10.0})
    cards = {"a": {"name": "A", "number": "1", "rarity": "common"}, "b": {"name": "B", "number": "2", "rarity": "common"},
             "r": {"name": "R", "number": "3", "rarity": "rare"}}
    rows = build_data.full_card_list(TOY, {"m": vals}, cards)
    by = {r["name"]: r for r in rows}
    assert by["B"]["prices"]["m"] is None and by["B"]["contributions"]["m"] == 0.0
    assert by["A"]["expected_copies"] == pytest.approx(0.5) and by["R"]["expected_copies"] == pytest.approx(0.75)
    # EV = 1 * (1 + 0) / 2 + 0.75 * 10 = 8.0, and the list's contributions add up to it.
    assert sum(r["contributions"]["m"] for r in rows) == pytest.approx(ev.pack_ev(TOY, vals)) == pytest.approx(8.0)


# --- Cardmarket price guide: price agreement -------------------------------------------------------------------

import cm_guide


def _guide_row(trend, avg1, avg7, avg30, foil=None):
    row = {"trend": trend, "avg1": avg1, "avg7": avg7, "avg30": avg30}
    if foil:
        row.update({k + "-foil": v for k, v in zip(cm_guide.MEASURES, foil)})
    return row


def test_cm_spread_by_hand():
    # measures 10, 12, 8, 9 -> (12 - 8) / 10 = 0.40 -> below the 0.50 threshold
    e = cm_guide.card_entry(_guide_row(10, 12, 8, 9), foil=False)
    assert e["spread"] == pytest.approx(0.40) and e["disagree"] is False
    # measures 20, 11.5, 20.8, 19.98 (Shizo, 2026-12-09) -> (20.8 - 11.5) / 20 = 0.465 -> agree
    assert cm_guide.card_entry(_guide_row(20, 11.5, 20.8, 19.98), foil=False)["spread"] == pytest.approx(0.465)
    # exactly at the threshold is NOT a disagreement; just above is
    assert cm_guide.card_entry(_guide_row(10, 15, 10, 10), foil=False)["disagree"] is False
    assert cm_guide.card_entry(_guide_row(10, 15.01, 10, 10), foil=False)["disagree"] is True


def test_cm_foil_fields_and_missing_measures():
    row = _guide_row(1, 1, 1, 1, foil=(4, 2, 4, 4))
    assert cm_guide.card_entry(row, foil=True)["spread"] == pytest.approx(0.5)
    # any missing or zero measure -> no verdict (None), never a guess
    assert cm_guide.card_entry(_guide_row(10, None, 10, 10), foil=False) is None
    assert cm_guide.card_entry(_guide_row(10, 0, 10, 10), foil=False) is None
    assert cm_guide.card_entry(None, foil=False) is None


def test_cm_summary_shares_and_median_ev():
    rows = [
        {"expected_copies": 0.5, "contributions": {"cardmarket": 5.0},
         "cm_guide": cm_guide.card_entry(_guide_row(10, 20, 10, 10), foil=False)},   # spread 1.0 -> disagree
        {"expected_copies": 1.0, "contributions": {"cardmarket": 3.0},
         "cm_guide": cm_guide.card_entry(_guide_row(3, 3, 3, 3), foil=False)},       # spread 0 -> agree
        {"expected_copies": 1.0, "contributions": {"cardmarket": 2.0}, "cm_guide": None},  # no verdict
    ]
    s = cm_guide.summarize(rows, "cardmarket", ev_full=10.0)
    assert (s["entries_judged"], s["entries_disagree"], s["entries_total"]) == (2, 1, 3)
    assert s["disagree_share"] == pytest.approx(0.5)  # 5.0 of 10.0
    # median of (10, 20, 10, 10) = 10 -> 0.5 * 10 = 5; median of 3s = 3 -> 3; no verdict keeps its own 2.0
    assert s["ev_median_measure"] == pytest.approx(10.0)


def test_cm_snapshot_keeps_only_our_products():
    meta = {"date": "2026-12-09", "created_at": "2026-12-09T01:35:52+0100", "version": 1}
    rows = {1: {"trend": 1.0, "avg": 0.9}, 2: {"trend": 2.0}, 3: {"trend": 3.0}}
    snap = cm_guide.snapshot(meta, rows, {1, 3, 99})
    assert set(snap["products"]) == {"1", "3"}
    assert snap["products"]["1"][snap["fields"].index("trend")] == 1.0


def test_ecb_usd_rate_parsing():
    import sources

    xml = ("<gesmes:Envelope><Cube><Cube time='2026-12-09'><Cube currency='USD' rate='1.0880'/>"
           "<Cube currency='JPY' rate='160.1'/></Cube></Cube></gesmes:Envelope>")
    assert sources.parse_ecb_usd(xml) == (1.088, "2026-12-09")


def test_ecb_history_and_rate_on_weekend():
    import sources

    csv_text = "Date,USD,JPY,\n2026-12-04,1.0850,160.0,\n2026-12-07,1.0870,N/A,\n2026-12-08,N/A,1,\n"
    rates = sources.parse_ecb_hist_usd(csv_text)
    assert rates == {"2026-12-04": 1.085, "2026-12-07": 1.087}
    assert sources.rate_on(rates, "2026-12-06") == (1.085, "2026-12-04")  # Sunday -> Friday's rate
    assert sources.rate_on(rates, "2026-12-08") == (1.087, "2026-12-07")  # holiday N/A -> previous day
    assert sources.rate_on(rates, "2026-12-01") is None


def test_history_foil_ev_is_sum_of_foil_slots():
    import history

    m = {
        "currency": "EUR", "ev_full": 6.0, "ev_ex_bulk": 3.0, "prices_as_of": "2026-12-09",
        "mc": {"median": 3.0, "p10": 2.0, "p90": 12.0},
        "price_coverage": {"priced": 10, "converted": 0, "total": 10},
        "slots": [
            {"foil": False, "contribution": 5.0, "contribution_ex_bulk": 2.5},
            {"foil": True, "contribution": 0.6, "contribution_ex_bulk": 0.3},
            {"foil": True, "contribution": 0.4, "contribution_ex_bulk": 0.2},
        ],
    }
    snap = history.market_snapshot(m)
    assert snap["ev_foil"] == 1.0 and snap["ev_foil_ex_bulk"] == 0.5


def test_bulk_variants_are_monotone_and_default_matches():
    import json
    from pathlib import Path

    p = Path(__file__).resolve().parents[2] / "data" / "out" / "chk.json"
    if not p.exists():
        import pytest
        pytest.skip("no built data")
    d = json.loads(p.read_text(encoding="utf-8"))
    for m in d["markets"].values():
        v = sorted(m["bulk_variants"], key=lambda x: x["threshold"])
        evs = [x["ev_ex_bulk"] for x in v]
        assert evs == sorted(evs, reverse=True) and evs[0] <= m["ev_full"]  # higher threshold, lower EV
        default = next(x for x in v if x["threshold"] == m["bulk_threshold"])
        assert abs(default["ev_ex_bulk"] - m["ev_ex_bulk"]) < 1e-12
        for x in v:
            assert abs(sum(sl["contribution_ex_bulk"] for sl in x["slots"].values()) - x["ev_ex_bulk"]) < 1e-9


def test_bulk_threshold_zero_is_full_value_and_default():
    import numpy as np
    sv = ev.SheetValues(ids=["a", "b"], probs=np.array([0.5, 0.5]), values=np.array([0.0, 3.0]), missing=[])
    assert ev.exclude_bulk(sv, 0.0).mean() == sv.mean()  # nothing is strictly below 0
    import build_data as bd
    assert bd.BULK_THRESHOLD_CHOICES[0] == 0 and bd.BULK_THRESHOLD_EUR == 0 and bd.BULK_THRESHOLD_USD == 0


def test_share_worth_more_by_threshold():
    import json
    from pathlib import Path

    p = Path(__file__).resolve().parents[2] / "data" / "out" / "chk.json"
    if not p.exists():
        import pytest
        pytest.skip("no built data")
    d = json.loads(p.read_text(encoding="utf-8"))
    for m in d["markets"].values():
        assert m["bulk_threshold"] == 0
        v0 = next(x for x in m["bulk_variants"] if x["threshold"] == 0)
        assert v0["ev_ex_bulk"] == m["ev_full"]  # threshold 0: sellable value = average pack value
        pp = m.get("pack_price")
        if not pp:
            continue
        by = pp["share_packs_worth_more_by"]
        assert set(by) == {f"{x['threshold']:g}" for x in m["bulk_variants"]}
        assert by["0"] == pp["share_packs_worth_more"]
        vals = [by[k] for k in sorted(by, key=float)]
        assert vals == sorted(vals, reverse=True) and all(0 <= x <= 1 for x in vals)  # fewer cards count, fewer packs beat the price


def test_pack_price_lookup():
    import pack_price
    set_data = {"sealedProduct": [
        {"name": "X Booster Box", "category": "booster_box", "subtype": "draft", "identifiers": {"mcmId": "1"}},
        {"name": "X Booster Pack", "category": "booster_pack", "subtype": "draft",
         "identifiers": {"mcmId": "2", "tcgplayerProductId": "30"}},
    ]}
    pack = pack_price.find_pack(set_data, "draft")
    assert pack["name"] == "X Booster Pack"
    assert pack_price.find_pack(set_data, "set") is None
    cm = pack_price.cardmarket_price(pack, {2: {"trend": 25.2, "low": 15}}, "2026-12-09")
    assert cm["value"] == 25.2 and cm["date"] == "2026-12-09"
    assert pack_price.cardmarket_price(pack, {}, None) is None
    prices = {"results": [{"productId": 30, "marketPrice": 42.01, "lowPrice": 39.5, "subTypeName": "Normal"},
                          {"productId": 31, "marketPrice": 1.0, "subTypeName": "Normal"}]}
    tc = pack_price.tcgplayer_price(pack, prices, "2026-12-09T20:06:35+0000")
    assert tc["value"] == 42.01 and tc["date"] == "2026-12-09"
    assert pack_price.tcgplayer_price(pack, {"results": [{"productId": 30, "marketPrice": None}]}, None) is None
