r"""Check of the engine's output against the independent reference, on live inputs (prices: market_prices.py).

    .venv\Scripts\python pipeline\verify\sample_check.py --out DIR [--ids FILE] [--sim 60] [--seed 1]

DIR is an engine output made from the same pipeline/cache (`build_products.py --offline --n 2000 --out DIR ...`, never
data/out). Every product in it (or the ids in FILE) is recomputed from the raw files; nothing of the engine is imported:
  exact   value, sellable_by, foil_by, slots[].cards_by at 0/1/2/5, expected cards, unpriced share, `shown`
  cards   every card row's price and `converted`; Cardmarket prices against the roof and the cheapest listing (125-127)
  dates   each market's price date (120); pack_era (129)
  sim     --sim products: sample_sim.py against both exact values and the engine's share_worth_more_by (4 std errors)
Upcoming products (121: priced from reprints) are not checked. Exit code 1 on any disagreement.
"""
import argparse
import glob
import json
import lzma
import math
import os
import random
import re
import sys
from collections import Counter, defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "..", "cache")
sys.path.insert(0, HERE)
import market_prices  # noqa: E402
import reference as R  # noqa: E402
from sample_sim import THRESH, simulate  # noqa: E402

REL_TOL = 1e-6
CENT = 0.0051               # card rows are published to the cent
ERAS = (("1995-04-01", "readable_wrapper"), ("2014-01-01", "mapped_boxes"))    # 129: released before the date


def load_world(cache=CACHE):
    """Reference fixture (the shape of fixtures/inputs.json) over all of MTGJSON, with the markets' own prices."""
    with lzma.open(os.path.join(cache, "AllPrintings.json.xz"), "rt", encoding="utf-8") as f:
        sets = json.load(f)["data"]
    with open(os.path.join(cache, "ecb_eurofxref_daily.xml"), encoding="utf-8") as f:
        rate = float(re.search(r"currency='USD' rate='([0-9.]+)'", f.read()).group(1))
    tokens = {c["uuid"]: c for s in sets.values() for c in s.get("tokens", [])}
    cards = {c["uuid"]: c for s in sets.values() for c in s.get("cards", [])} | tokens
    P = market_prices.load(cache, cards, rate)
    F = {"snapshot": {"ecb_usd_per_eur": rate}, "cards": cards, "tokens": set(tokens), "prices": P.own,
         "floors": P.floor, "borrowed": P.borrowed,
         "sealed": {p["uuid"]: p for s in sets.values() for p in s.get("sealedProduct", [])},
         "boosters": {f"{c}/{k}": b for c, s in sets.items() for k, b in s.get("booster", {}).items()},
         "decks": {f"{c}/{d['name']}": d for c, s in sets.items() for d in s.get("decks", [])}}
    return F, P, {c: s["releaseDate"] for c, s in sets.items()}


def exact(F, uuid, market):
    """The reference's figures for one product and market, named as in docs/product-schema.md."""
    pr = R.Pricer(F, market)
    r = R.sealed_ev(F, uuid, market, pr)
    by = {f: dict.fromkeys(THRESH, 0.0) for f in ("sellable_by", "foil_by")}
    slots = defaultdict(lambda: dict.fromkeys(THRESH, 0.0))
    for (slot, u, fin), copies in r.lines.items():
        p = pr.price(u, fin) or 0.0
        for t in THRESH:
            if p >= t:
                by["sellable_by"][t] += copies * p
                by["foil_by"][t] += copies * p * (fin != "normal")
                slots[slot][t] += copies
    return r, by, slots


def differs(a, b, rounding=0.0):
    return abs(a - b) > REL_TOL * max(abs(b), 1.0) + rounding


def check_slots(rows, mine):
    """cards_by per slot (parts sharing a slot name are summed); the merged "other slots" row only counts in the total."""
    theirs = defaultdict(Counter)
    for s in rows:
        for t in THRESH:
            theirs[s["slot"]][t] += s["cards_by"][f"{t:g}"]
            theirs[None][t] += s["cards_by"][f"{t:g}"]
    merged = set(theirs) - set(mine) - {None}
    pad = 1e-4 * max(len(rows), 1)
    out = [f"cards_by total@{t:g}: engine {theirs[None][t]:.4f} ref {x:.4f}" for t in THRESH
           if differs(theirs[None][t], x := sum(m[t] for m in mine.values()), pad)]
    for slot, m in () if merged else mine.items():
        out += [f"cards_by {slot}@{t:g}: engine {theirs[slot][t]:.4f} ref {m[t]:.4f}" for t in THRESH
                if differs(theirs[slot][t], m[t], pad)]
    return out


def check_market(F, uuid, market, e):
    r, by, slots = exact(F, uuid, market)
    out = [f"{f}@{t:g}: engine {e[f][f'{t:g}']:.6f} ref {by[f][t]:.6f}" for f in by for t in THRESH
           if differs(e[f][f"{t:g}"], by[f][t], 1e-4 if f == "foil_by" else 0.0)]
    if differs(e["value"], r.ev):
        out.append(f"value: engine {e['value']:.6f} ref {r.ev:.6f}")
    if bool(e["shown"]) != r.shown:
        out.append(f"shown: engine {e['shown']} ref {r.shown}")
    if abs(e["coverage"]["value_share_unpriced"] - r.unpriced_value_share) > 1e-4:
        out.append(f"unpriced share: engine {e['coverage']['value_share_unpriced']:.5f} ref {r.unpriced_value_share:.5f}")
    return [f"{market} {x}" for x in out + check_slots(e["slots"], slots)]


def era(doc, released):
    if doc["category"] != "booster_pack" or doc.get("subtype") == "promotional":
        return None
    return next((code for before, code in ERAS if released < before), None)


def check_sim(F, uuid, doc, rng, n=20000):
    pricers = [R.Pricer(F, m) for m in R.MARKETS]
    tot = simulate(F, uuid, pricers, n, rng)
    if tot is None:
        return []
    out, n = [], tot.shape[2]
    for i, m in enumerate(R.MARKETS):
        e = doc["markets"][m]
        price, engine_n = e.get("pack_price"), (e.get("mc") or {}).get("n") or math.inf
        for j, t in enumerate(THRESH):
            x, want = tot[i, j], e["sellable_by"][f"{t:g}"]
            se = x.std(ddof=1) / math.sqrt(n)
            if abs(x.mean() - want) > 4 * se + 1e-9 * max(1.0, want):
                out.append(f"{m} sim@{t:g}: mean {x.mean():.4f} +- {se:.4f}, engine {want:.4f}")
            if price:
                a, b = float((x >= price["value"] - 1e-9).mean()), price["share_worth_more_by"][f"{t:g}"]
                q = (a * n + b * min(engine_n, n)) / (n + min(engine_n, n))
                se = math.sqrt(max(q * (1 - q), 1 / n) * (1 / n + 1 / engine_n))
                if abs(a - b) > 4 * se + 1e-4:
                    out.append(f"{m} share@{t:g}: engine {b:.4f} ours {a:.4f}")
    return out


def check_cards(F, P, out_dir):
    """-> (card prices compared, [disagreement])."""
    pricers = {m: R.Pricer(F, m) for m in R.MARKETS}
    n, out = 0, []
    for path in glob.glob(os.path.join(out_dir, "cards", "*.json")):
        with open(path, encoding="utf-8") as f:
            table = json.load(f)
        for key, row in table.get("cards", table).items():
            if not isinstance(row, dict) or "priced_from" in row:
                continue                                  # priced from a reprint (121)
            uuid, fin = key.split(":")
            for m, pr in pricers.items():
                got, want = (row.get("price") or {}).get(m), pr.price(uuid, fin)
                n += 1
                raw = P.rows.get((uuid, m, fin))
                where = f"{row.get('set')} #{row.get('number')} {row.get('name')} {fin} {m}"
                if abs((got or 0) - (want or 0)) > CENT:
                    out.append(f"price {where}: engine {got} ref {want} raw {raw} {key}")
                if (m in row.get("converted", ())) != ((uuid, fin) in pr.filled):
                    out.append(f"converted {where}: engine {row.get('converted')} raw {raw} {key}")
                if m == "cardmarket" and raw and got and raw["trend"] and m not in row.get("converted", ()):
                    low, avg30 = raw["low"] or 0, raw["avg30"] or math.inf
                    if got > max(low, avg30) + CENT:
                        out.append(f"above avg30 and listing {where}: {got} raw {raw}")
                    if got < low - CENT and not market_prices.is_placeholder(low, raw["avg7"], raw["avg30"]):
                        out.append(f"below listing {where}: {got} raw {raw}")
    return n, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--ids", help="file of product ids; default: every product in --out")
    ap.add_argument("--sim", type=int, default=60)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    F, P, released = load_world()
    plain, by_id = R.expected_copies, {}             # exact fractions are slow: once per booster definition
    R.expected_copies = lambda b: by_id[id(b)] if id(b) in by_id else by_id.setdefault(id(b), plain(b))
    docs = []
    for path in sorted(glob.glob(os.path.join(a.out, "products", "*.json"))):
        with open(path, encoding="utf-8") as f:
            docs.append(json.load(f))
    if a.ids:
        with open(a.ids, encoding="utf-8") as f:
            wanted = set(f.read().split())
        docs = [d for d in docs if d["id"] in wanted]
    ok = [d for d in docs if d["status"] == "ok" and "upcoming" not in d]
    rng = random.Random(a.seed)
    sims = {d["id"] for d in rng.sample(ok, min(a.sim, len(ok)))}
    nprng = np.random.default_rng(a.seed)
    bad = {}
    for d in ok:
        fails = [x for m in R.MARKETS for x in check_market(F, d["uuid"], m, d["markets"][m])]
        want = era(d, released[d["set"]["code"].upper()])
        if d.get("pack_era") != want:
            fails.append(f"pack_era: engine {d.get('pack_era')} ref {want}")
        if d["sources"]["prices_dates"] != P.dates:
            fails.append(f"dates: engine {d['sources']['prices_dates']} ref {P.dates}")
        if d["id"] in sims:
            fails += check_sim(F, d["uuid"], d, nprng)
        if fails:
            bad[d["id"]] = fails
    n, cards = check_cards(F, P, a.out)
    for pid, fails in bad.items():
        print(pid, *fails[:8], sep="\n    ")
    print(*cards[:60], sep="\n")
    print(f"products {len(docs)}: {len(ok)} checked on both markets, {len(ok) - len(bad)} agree "
          f"(relative {REL_TOL:g}), {len(sims)} simulated; not checked: "
          f"{dict(Counter('upcoming' if 'upcoming' in d else d['status'] for d in docs if d not in ok))}")
    print(f"card prices {n}: {n - len({c.split(' ', 1)[1] for c in cards})} agree to the cent; "
          f"{dict(Counter(c.split(' ', 1)[0] for c in cards))}")
    return 1 if bad or cards else 0


if __name__ == "__main__":
    sys.exit(main())
