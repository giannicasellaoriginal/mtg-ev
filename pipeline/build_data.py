"""One command to regenerate everything:

    .venv\\Scripts\\python pipeline\\build_data.py            # download fresh data
    .venv\\Scripts\\python pipeline\\build_data.py --offline  # reuse pipeline/cache

Writes data/out/chk.json, which the Astro site reads at build time, and adds (or replaces)
the line for these prices' date in data/out/history/chk.jsonl.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import cm_guide
import ev
import history
import pack_price
import sources

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "pipeline" / "cache"
OUT = ROOT / "data" / "out" / "chk.json"
HISTORY = ROOT / "data" / "out" / "history" / "chk.jsonl"
# Daily Cardmarket price guide rows for CHK products only (see cm_guide.py; never the whole file).
CM_GUIDE_HISTORY = ROOT / "data" / "out" / "history" / "cm_guide_chk.jsonl"

SET_CODE = "CHK"
PRODUCT_NAME = "Champions of Kamigawa Booster Pack"
BOOSTER_TYPE = "draft"

# --- Assumptions (see DECISIONS.md) -------------------------------------------------
# Bulk thresholds for "EV excluding bulk": cards priced strictly below the threshold count as 0.
# Each is in its own market's currency. The only currency conversion anywhere is the fill below.
BULK_THRESHOLD_EUR = 0.00  # Cardmarket (default shown on load; 0 = nothing is bulk, DECISIONS 76)
BULK_THRESHOLD_USD = 0.00  # TCGplayer (default shown on load)
# Thresholds the reader can switch between on the site; every one is computed in full each day (same units per market).
BULK_THRESHOLD_CHOICES = [0.00, 1.00, 2.00, 5.00]
# Marketplace fees are deliberately NOT modelled (removed in v0.2, see DECISIONS.md).
N_PACKS = 100_000
SEED = 20041001  # CHK release date, 1 Oct 2004
REFERENCE_VALUES = [1, 2, 5, 10, 20, 50]
TOP_N = 15
HIST_BINS = 50
# A card with no price in one market gets the other market's price converted at the ECB euro reference rate
# (added after v0.2.1, see DECISIONS.md). Every filled card is listed on the site.
FILL_MISSING_WITH_CONVERTED = True

# What MTGJSON's paper "retail" price is for each market. MTGJSON does not document this; it was checked by hand
# on 2026-12-10 against the marketplaces' own product pages (see DECISIONS.md item 40).
MARKETS = {
    "cardmarket": {
        "label": "Cardmarket",
        "expect_currency": "EUR",
        "bulk_threshold": BULK_THRESHOLD_EUR,
        "price_basis": "Cardmarket Price Trend",
    },
    "tcgplayer": {
        "label": "TCGplayer",
        "expect_currency": "USD",
        "bulk_threshold": BULK_THRESHOLD_USD,
        "price_basis": "TCGplayer Market Price (Near Mint)",
    },
}


def missing_price_list(booster: ev.Booster, values: dict[str, ev.SheetValues], cards: dict[str, dict]) -> list[dict]:
    """Every sheet entry with no price in this market: name, collector number, finish, sheet."""
    counts = ev.expected_sheet_counts(booster)
    rows = [
        {
            "name": cards[cid]["name"],
            "number": cards[cid]["number"],
            "finish": "foil" if booster.sheets[s].foil else "normal",
            "sheet": s,
        }
        for s, sv in values.items()
        if counts[s] > 0
        for cid in sv.missing
    ]
    return sorted(rows, key=lambda r: (r["sheet"], r["name"], r["number"]))


def full_card_list(
    booster: ev.Booster,
    market_values: dict[str, dict[str, ev.SheetValues]],
    cards: dict[str, dict],
    converted_ids: dict[str, dict] | None = None,
) -> list[dict]:
    """Every sheet entry with its odds and, per market, price (None if missing) and full-EV contribution.

    Lets anyone re-add the contributions: per market they sum to the full EV.
    """
    counts = ev.expected_sheet_counts(booster)
    converted_ids = converted_ids or {}
    rows = []
    for s, sh in booster.sheets.items():
        if counts[s] <= 0:
            continue
        for cid in sh.cards:
            row = {
                "sheet": s,
                "name": cards[cid]["name"],
                "number": cards[cid]["number"],
                "rarity": cards[cid]["rarity"],
                "mcm_id": cards[cid].get("identifiers", {}).get("mcmId"),
                "finish": "foil" if sh.foil else "normal",
                "expected_copies": None,
                "prices": {},
                "contributions": {},
            }
            for mkey, values in market_values.items():
                sv = values[s]
                i = sv.ids.index(cid)
                exp_copies = counts[s] * float(sv.probs[i])
                row["expected_copies"] = exp_copies
                row["prices"][mkey] = None if cid in sv.missing else float(sv.values[i])
                conv = converted_ids.get(mkey, {})
                if (cid, sh.foil) in conv:
                    row.setdefault("converted", {})[mkey] = conv[(cid, sh.foil)]
                row["contributions"][mkey] = exp_copies * float(sv.values[i])
            rows.append(row)
    return rows


def load_set_inputs(set_path: Path):
    """Parse the set file once: card index, booster, flip fixes and every uuid whose price we need."""
    set_data = sources.load_set(set_path)
    cards = sources.card_index(set_data)
    booster, flip_fixes = sources.parse_booster(set_data, BOOSTER_TYPE)
    # Prices for every face of every card on a sheet (a flip card's price may sit on either face uuid).
    needed = set()
    for sh in booster.sheets.values():
        for u in sh.cards:
            needed.add(u)
            needed.update(cards[u].get("otherFaceIds", []))
    return set_data, cards, booster, flip_fixes, needed


def compute_market(
    booster: ev.Booster, cards: dict, prices: dict, mkey: str, on_date: str | None = None, fx: dict | None = None
):
    """Everything the site shows for one market. Shared by the daily build and the history backfill.

    on_date=None uses each card's latest price (daily build); a date uses exactly that day's price, and a card
    with no price on that day counts as missing (backfill). Returns (market dict, full SheetValues).

    fx = {"usd_per_eur": r, "date": d}: a card with no price here takes the other market's price, converted at r.
    Such cards are not "missing"; they are listed in market["converted_prices"].
    """
    minfo = MARKETS[mkey]
    currency = sources.provider_currency(prices, mkey)
    if currency != minfo["expect_currency"]:
        raise RuntimeError(f"{mkey}: expected currency {minfo['expect_currency']}, got {currency}")
    dates: set[str] = set()

    def own_price(uuid: str, finish: str, market: str):
        for u in [uuid, *cards[uuid].get("otherFaceIds", [])]:
            p, d = sources.retail_price(prices.get(u), market, finish, on_date)
            if p is not None and p > 0:
                return p, d
        return None, None

    other = next(k for k in MARKETS if k != mkey)
    converted: dict[tuple[str, bool], dict] = {}

    def price_of(uuid: str, foil: bool):
        finish = "foil" if foil else "normal"
        p, d = own_price(uuid, finish, mkey)
        if p is not None:
            dates.add(d)
            return p
        if fx:
            po, do = own_price(uuid, finish, other)
            if po is not None:
                r = fx["usd_per_eur"]
                conv = po * r if currency == "USD" else po / r
                converted[(uuid, foil)] = {
                    "from_market": other, "from_price": po, "from_date": do, "price": round(conv, 2),
                }
                return round(conv, 2)
        return None

    bulk = minfo["bulk_threshold"]
    full = {s: ev.sheet_values(sh, price_of) for s, sh in booster.sheets.items()}
    exb = {s: ev.exclude_bulk(sv, bulk) for s, sv in full.items()}
    ev_full = ev.pack_ev(booster, full)
    ev_ex_bulk = ev.pack_ev(booster, exb)

    choices = sorted(set(BULK_THRESHOLD_CHOICES) | {bulk})
    exb_by = {t: (exb if t == bulk else {s: ev.exclude_bulk(sv, t) for s, sv in full.items()}) for t in choices}
    # One simulation, valued at full prices and at every threshold, so all figures share the same packs.
    sims = ev.simulate(booster, [full, *(exb_by[t] for t in choices)], N_PACKS, SEED)
    sim_full, sim_by = sims[0], dict(zip(choices, sims[1:]))
    sim_exb = sim_by[bulk]
    mc = ev.summarize(sim_full, REFERENCE_VALUES, HIST_BINS)
    mc_exb = ev.summarize(sim_exb, REFERENCE_VALUES, HIST_BINS)
    for label, analytic, st in (("full", ev_full, mc), ("ex_bulk", ev_ex_bulk, mc_exb)):
        z = abs(st["mean"] - analytic) / st["stderr"]
        if z > 4:
            raise RuntimeError(f"{mkey} {label}: simulated mean {st['mean']:.4f} vs analytic {analytic:.4f} (z={z:.1f})")
        st["z_vs_analytic"] = float(z)

    counts = ev.expected_sheet_counts(booster)
    slots = [
        {
            "sheet": s,
            "foil": booster.sheets[s].foil,
            "cards": len(full[s].ids),
            "expected_count": counts[s],
            "avg_value": full[s].mean(),
            "contribution": counts[s] * full[s].mean(),
            "avg_value_ex_bulk": exb[s].mean(),
            "contribution_ex_bulk": counts[s] * exb[s].mean(),
            "at_or_above_bulk": int((full[s].values >= bulk).sum()),
            "missing_prices": len(full[s].missing),
        }
        for s in booster.sheets
        if counts[s] > 0
    ]
    stats_keys = ("n", "mean", "std", "stderr", "median", "p10", "p90", "prob_zero", "prob_exceed", "z_vs_analytic")
    bulk_variants = []
    for t in choices:
        ev_t = ev.pack_ev(booster, exb_by[t])
        st = mc_exb if t == bulk else ev.summarize(sim_by[t], REFERENCE_VALUES, HIST_BINS)
        z = abs(st["mean"] - ev_t) / st["stderr"]
        if z > 4:
            raise RuntimeError(f"{mkey} ex bulk {t}: simulated mean {st['mean']:.4f} vs analytic {ev_t:.4f} (z={z:.1f})")
        st["z_vs_analytic"] = float(z)
        bulk_variants.append({
            "threshold": t,
            "ev_ex_bulk": ev_t,
            "mc_ex_bulk": {k2: st[k2] for k2 in stats_keys},
            "slots": {
                s: {
                    "avg_value_ex_bulk": exb_by[t][s].mean(),
                    "contribution_ex_bulk": counts[s] * exb_by[t][s].mean(),
                    "at_or_above_bulk": int((full[s].values >= t).sum()),
                }
                for s in booster.sheets
                if counts[s] > 0
            },
        })
    contrib = sorted(ev.card_contributions(booster, full), key=lambda r: -r["contribution"])
    top = []
    for r in contrib[:TOP_N]:
        c = cards[r["id"]]
        top.append(
            {
                "name": c["name"],
                "number": c["number"],
                "rarity": c["rarity"],
                "sheet": r["sheet"],
                "foil": r["foil"],
                "price": r["value"],
                "expected_copies": r["expected_copies"],
                "contribution": r["contribution"],
                "share": r["contribution"] / ev_full if ev_full else 0.0,
            }
        )
    missing_list = missing_price_list(booster, full, cards)
    converted_list = sorted(
        (
            {
                "name": cards[cid]["name"], "number": cards[cid]["number"],
                "finish": "foil" if foil else "normal", "sheet": s, **info,
            }
            for (cid, foil), info in converted.items()
            for s, sh in booster.sheets.items()
            if cid in sh.cards and sh.foil == foil and counts[s] > 0
        ),
        key=lambda r: (r["sheet"], r["name"], r["number"]),
    )
    total_slots = sum(len(sv.ids) for s, sv in full.items() if counts[s] > 0)
    market = {
        "label": minfo["label"],
        "currency": currency,
        "prices_as_of": max(dates) if dates else None,
        "prices_oldest": min(dates) if dates else None,
        "bulk_threshold": bulk,
        "price_basis": minfo["price_basis"],
        "ev_full": ev_full,
        "ev_ex_bulk": ev_ex_bulk,
        "mc": mc,
        "mc_ex_bulk": {k: mc_exb[k] for k in stats_keys},
        "bulk_variants": bulk_variants,
        "slots": slots,
        "top_cards": top,
        "price_coverage": {
            "priced": total_slots - len(missing_list) - len(converted_list),
            "converted": len(converted_list),
            "total": total_slots,
        },
        "missing_prices": missing_list,
        "converted_prices": converted_list,
    }
    market["_converted_keys"] = converted
    market["_sim_full"] = sim_full  # popped by callers; used to compare packs with the sealed price
    market["_sims_by"] = sim_by  # same, per bulk threshold
    return market, full


def load_fx(offline: bool) -> dict | None:
    """ECB euro reference rate for USD, or None (then missing prices stay missing and the site says so)."""
    if not FILL_MISSING_WITH_CONVERTED:
        return None
    try:
        path = sources.download(sources.ECB_DAILY_URL, CACHE / "ecb_eurofxref_daily.xml", offline)
        rate, day = sources.parse_ecb_usd(path.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001 - optional input
        print(f"WARNING: ECB exchange rate unavailable ({e}); missing prices stay unfilled")
        return None
    return {"usd_per_eur": rate, "date": day, "source": "European Central Bank euro reference rate", "url": sources.ECB_DAILY_URL}


def add_cardmarket_guide(card_list: list[dict], cm_market: dict, offline: bool) -> dict | None:
    """Attach Cardmarket price-guide measures to each card row and an agreement summary to the Cardmarket market.

    Optional: if the guide can't be downloaded or read, the site is built without it (and says so).
    Returns source metadata for chk.json, or None.
    """
    global _guide_snapshot, _guide_full
    try:
        path = sources.download(cm_guide.GUIDE_URL, CACHE / "cm_price_guide_1.json", offline)
        meta, rows = cm_guide.load(path)
        _guide_full = (meta, rows)
    except Exception as e:  # noqa: BLE001 - any failure here must not stop the EV build
        print(f"WARNING: Cardmarket price guide unavailable ({e}); building without it")
        cm_market["price_agreement"] = None
        return None
    matches = judged = 0
    for r in card_list:
        row = rows.get(int(r["mcm_id"])) if r.get("mcm_id") else None
        r["cm_guide"] = cm_guide.card_entry(row, r["finish"] == "foil")
        site_price = r["prices"].get("cardmarket")
        if r["cm_guide"] and site_price is not None:
            judged += 1
            matches += abs(r["cm_guide"]["trend"] - site_price) < 0.005
    cm_market["price_agreement"] = cm_guide.summarize(card_list, "cardmarket", cm_market["ev_full"])
    cm_market["price_agreement"]["trend_matches_site_price"] = {"matches": matches, "compared": judged}
    ids = {int(r["mcm_id"]) for r in card_list if r.get("mcm_id")}
    _guide_snapshot = cm_guide.snapshot(meta, rows, ids)
    return {"url": cm_guide.GUIDE_URL, "created_at": meta["created_at"], "date": meta["date"], "version": meta["version"]}


_guide_snapshot: dict | None = None
_guide_full: tuple[dict, dict] | None = None


def build(offline: bool) -> dict:
    set_path = sources.download(f"{sources.MTGJSON_BASE}/{SET_CODE}.json", CACHE / f"{SET_CODE}.json", offline)
    price_path = sources.download(
        f"{sources.MTGJSON_BASE}/AllPricesToday.json.gz", CACHE / "AllPricesToday.json.gz", offline
    )
    set_data, cards, booster, flip_fixes, needed = load_set_inputs(set_path)
    prices = sources.load_prices(price_path, needed)

    fx = load_fx(offline)
    out_markets = {}
    market_values: dict[str, dict[str, ev.SheetValues]] = {}
    converted_ids = {}
    sims_full = {}
    sims_by = {}
    for mkey in MARKETS:
        out_markets[mkey], market_values[mkey] = compute_market(booster, cards, prices, mkey, fx=fx)
        converted_ids[mkey] = out_markets[mkey].pop("_converted_keys")
        sims_full[mkey] = out_markets[mkey].pop("_sim_full")
        sims_by[mkey] = out_markets[mkey].pop("_sims_by")

    sheet_sizes = {s: len(sh.cards) for s, sh in booster.sheets.items()}
    card_list = full_card_list(booster, market_values, cards, converted_ids)
    guide = add_cardmarket_guide(card_list, out_markets["cardmarket"], offline)
    for mkey, pp in pack_price.load(set_data, BOOSTER_TYPE, _guide_full, CACHE, offline).items():
        if pp:
            # Share of simulated packs whose cards are worth at least the sealed price (same packs as everything else).
            pp["share_packs_worth_more"] = float((sims_full[mkey] >= pp["value"]).mean())
            # Same share when only cards at or above each bulk threshold count (threshold 0 = all cards, same as above).
            pp["share_packs_worth_more_by"] = {
                f"{t:g}": float((sim >= pp["value"]).mean()) for t, sim in sims_by[mkey].items()
            }
        out_markets[mkey]["pack_price"] = pp
    return {
        "schema": 2,
        "product": {"set_code": SET_CODE, "name": PRODUCT_NAME, "booster_type": BOOSTER_TYPE, "cards_per_pack": 15},
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sources": {
            "mtgjson_version": set_data["meta"]["version"],
            "mtgjson_date": set_data["meta"]["date"],
            "cardmarket_guide": guide,
            "fx": fx,
        },
        "assumptions": {
            "bulk_thresholds": {k: v["bulk_threshold"] for k, v in MARKETS.items()},
            "bulk_threshold_choices": sorted(set(BULK_THRESHOLD_CHOICES) | {v["bulk_threshold"] for v in MARKETS.values()}),
            "missing_price_value": ev.MISSING_PRICE_VALUE,
            "n_packs": N_PACKS,
            "seed": SEED,
            "reference_values": REFERENCE_VALUES,
        },
        "booster": {
            "configs": [{"weight": c.weight, "contents": c.contents} for c in booster.configs],
            "sheet_sizes": sheet_sizes,
            "flip_face_fixes": flip_fixes,
        },
        "markets": out_markets,
        "cards": card_list,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--offline", action="store_true", help="reuse cached downloads in pipeline/cache")
    args = ap.parse_args()
    data = build(args.offline)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=1), encoding="utf-8", newline="\n")
    rows = history.upsert(HISTORY, history.snapshot(data))
    if _guide_snapshot and _guide_snapshot["date"]:
        g_rows = history.upsert(CM_GUIDE_HISTORY, {**_guide_snapshot, "source": "daily"})
        print(f"wrote {CM_GUIDE_HISTORY.relative_to(ROOT)} ({len(g_rows)} days)")
    for m in data["markets"].values():
        c = m["currency"]
        print(
            f"{m['label']:<10} full EV {m['ev_full']:.2f} {c} | ex bulk {m['ev_ex_bulk']:.2f} | "
            f"MC mean {m['mc']['mean']:.2f} median {m['mc']['median']:.2f} | "
            f"prices {m['price_coverage']['priced']}/{m['price_coverage']['total']} "
            f"(+{m['price_coverage']['converted']} converted) as of {m['prices_as_of']}"
        )
    pa = data["markets"]["cardmarket"].get("price_agreement")
    if pa:
        print(f"Cardmarket price agreement: {pa['entries_disagree']}/{pa['entries_judged']} entries disagree "
              f"(>{pa['threshold']:.0%}), {pa['disagree_share']:.1%} of full EV; EV at median measure "
              f"{pa['ev_median_measure']:.2f}; trend == site price {pa['trend_matches_site_price']}")
    print(f"wrote {OUT.relative_to(ROOT)} and {HISTORY.relative_to(ROOT)} ({len(rows)} days)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
