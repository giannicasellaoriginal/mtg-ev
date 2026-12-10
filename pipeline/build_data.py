"""One command to regenerate everything:

    .venv\\Scripts\\python pipeline\\build_data.py            # download fresh data
    .venv\\Scripts\\python pipeline\\build_data.py --offline  # reuse pipeline/cache

Writes data/out/chk.json, which the Astro site reads at build time.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

import ev
import sources

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "pipeline" / "cache"
OUT = ROOT / "data" / "out" / "chk.json"

SET_CODE = "CHK"
PRODUCT_NAME = "Champions of Kamigawa Booster Pack"
BOOSTER_TYPE = "draft"

# --- Assumptions (see DECISIONS.md) -------------------------------------------------
# Applied in each market's own currency; currencies are never converted.
BULK_THRESHOLD = 0.50  # cards priced below this are treated as unsellable (worth 0) in net EV
FEE_RATE = 0.10  # share of the sale price lost to marketplace/payment fees in net EV
N_PACKS = 100_000
SEED = 20041001  # CHK release date, 1 Oct 2004
REFERENCE_VALUES = [1, 2, 5, 10, 20, 50]
TOP_N = 15
HIST_BINS = 50

MARKETS = {
    "cardmarket": {"label": "Cardmarket", "expect_currency": "EUR"},
    "tcgplayer": {"label": "TCGplayer", "expect_currency": "USD"},
}


def build(offline: bool) -> dict:
    set_path = sources.download(f"{sources.MTGJSON_BASE}/{SET_CODE}.json", CACHE / f"{SET_CODE}.json", offline)
    price_path = sources.download(
        f"{sources.MTGJSON_BASE}/AllPricesToday.json.gz", CACHE / "AllPricesToday.json.gz", offline
    )
    set_data = sources.load_set(set_path)
    cards = sources.card_index(set_data)
    booster, flip_fixes = sources.parse_booster(set_data, BOOSTER_TYPE)

    # Prices for every face of every card on a sheet (a flip card's price may sit on either face uuid).
    needed = set()
    for sh in booster.sheets.values():
        for u in sh.cards:
            needed.add(u)
            needed.update(cards[u].get("otherFaceIds", []))
    prices = sources.load_prices(price_path, needed)

    out_markets = {}
    for mkey, minfo in MARKETS.items():
        currency = sources.provider_currency(prices, mkey)
        if currency != minfo["expect_currency"]:
            raise RuntimeError(f"{mkey}: expected currency {minfo['expect_currency']}, got {currency}")
        dates: set[str] = set()

        def price_of(uuid: str, foil: bool, _m=mkey, _dates=dates):
            finish = "foil" if foil else "normal"
            for u in [uuid, *cards[uuid].get("otherFaceIds", [])]:
                p, d = sources.latest_retail(prices.get(u), _m, finish)
                if p is not None:
                    _dates.add(d)
                    return p
            return None

        gross = {s: ev.sheet_values(sh, price_of) for s, sh in booster.sheets.items()}
        net = {
            s: ev.SheetValues(
                ids=sv.ids,
                probs=sv.probs,
                values=np.array([ev.net_value(v, BULK_THRESHOLD, FEE_RATE) for v in sv.values]),
                missing=sv.missing,
            )
            for s, sv in gross.items()
        }
        ev_gross = ev.pack_ev(booster, gross)
        ev_net = ev.pack_ev(booster, net)

        sim_gross, sim_net = ev.simulate(booster, [gross, net], N_PACKS, SEED)
        mc = ev.summarize(sim_gross, REFERENCE_VALUES, HIST_BINS)
        mc_net = ev.summarize(sim_net, REFERENCE_VALUES, HIST_BINS)
        for label, analytic, s in (("gross", ev_gross, mc), ("net", ev_net, mc_net)):
            z = abs(s["mean"] - analytic) / s["stderr"]
            if z > 4:
                raise RuntimeError(f"{mkey} {label}: simulated mean {s['mean']:.4f} vs analytic {analytic:.4f} (z={z:.1f})")
            s["z_vs_analytic"] = float(z)

        counts = ev.expected_sheet_counts(booster)
        slots = [
            {
                "sheet": s,
                "foil": booster.sheets[s].foil,
                "cards": len(gross[s].ids),
                "expected_count": counts[s],
                "avg_value": gross[s].mean(),
                "contribution": counts[s] * gross[s].mean(),
                "missing_prices": len(gross[s].missing),
            }
            for s in booster.sheets
            if counts[s] > 0
        ]
        contrib = sorted(ev.card_contributions(booster, gross), key=lambda r: -r["contribution"])
        top = []
        for r in contrib[:TOP_N]:
            c = cards[r["id"]]
            top.append(
                {
                    "name": c["name"],
                    "number": c["number"],
                    "rarity": c["rarity"],
                    "foil": r["foil"],
                    "price": r["value"],
                    "expected_copies": r["expected_copies"],
                    "contribution": r["contribution"],
                    "share": r["contribution"] / ev_gross if ev_gross else 0.0,
                }
            )
        total_slots = sum(len(sv.ids) for sv in gross.values())
        missing = sum(len(sv.missing) for sv in gross.values())
        out_markets[mkey] = {
            "label": minfo["label"],
            "currency": currency,
            "prices_as_of": max(dates) if dates else None,
            "ev_gross": ev_gross,
            "ev_net": ev_net,
            "mc": mc,
            "mc_net": {k: mc_net[k] for k in ("mean", "median", "p10", "p90", "prob_exceed", "z_vs_analytic")},
            "slots": slots,
            "top_cards": top,
            "price_coverage": {"priced": total_slots - missing, "total": total_slots},
        }

    sheet_sizes = {s: len(sh.cards) for s, sh in booster.sheets.items()}
    return {
        "schema": 1,
        "product": {"set_code": SET_CODE, "name": PRODUCT_NAME, "booster_type": BOOSTER_TYPE, "cards_per_pack": 15},
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sources": {
            "mtgjson_version": set_data["meta"]["version"],
            "mtgjson_date": set_data["meta"]["date"],
        },
        "assumptions": {
            "bulk_threshold": BULK_THRESHOLD,
            "fee_rate": FEE_RATE,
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
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--offline", action="store_true", help="reuse cached downloads in pipeline/cache")
    args = ap.parse_args()
    data = build(args.offline)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=1), encoding="utf-8")
    for m in data["markets"].values():
        c = m["currency"]
        print(
            f"{m['label']:<10} EV gross {m['ev_gross']:.2f} {c} | net {m['ev_net']:.2f} | "
            f"MC mean {m['mc']['mean']:.2f} median {m['mc']['median']:.2f} | "
            f"prices {m['price_coverage']['priced']}/{m['price_coverage']['total']} as of {m['prices_as_of']}"
        )
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
