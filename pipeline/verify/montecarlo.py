"""Second, independent check of pack EVs: simulate packs and compare the mean with reference.py.

Written separately from reference.py on purpose: it reads the fixture itself, has its own finish and price
lookup, and draws whole packs. Shared only: the fixture and the documented rules (QUESTIONS.md).

    python pipeline/verify/montecarlo.py [N]
"""
import bisect
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PACK_PRODUCTS = ["CHK-draft-pack", "ONS-draft-pack", "M10-draft-pack", "KLD-draft-pack", "MH2-draft-pack",
                 "MH2-collector-pack", "MKM-play-pack", "MKM-collector-pack", "JMP-pack", "2X2-collector-pack"]


def _load():
    with open(os.path.join(HERE, "fixtures", "inputs.json"), encoding="utf-8") as f:
        return json.load(f)


def _finish(sheet_name, foil_sheet, finishes):
    if "etched" in sheet_name.lower() or ("etched" in finishes and "foil" not in finishes and foil_sheet):
        return "etched"
    return "foil" if foil_sheet else "normal"


def _price(F, uuid, finish, market):
    def look(u, mk):
        v = F["prices"].get(u, {}).get(mk, {}).get(finish)
        return v if (v is not None and v > 0) else None

    def faces(mk):
        for u in [uuid] + F["cards"][uuid].get("otherFaceIds", []):
            v = look(u, mk)
            if v is not None:
                return v
        return None
    v = faces(market)
    if v is None:                                   # DECISIONS 52: other market x ECB, to the cent
        rate = F["snapshot"]["ecb_usd_per_eur"]
        o = faces("cardmarket" if market == "tcgplayer" else "tcgplayer")
        if o is not None:
            v = round(o * rate if market == "tcgplayer" else o / rate, 2)
    return v or 0.0


def booster_of(F, pid):
    """The booster key of a pilot pack product (contents = exactly one pack)."""
    c = F["sealed"][F["pilots"][pid]]["contents"]
    assert list(c) == ["pack"] and len(c["pack"]) == 1
    return f"{c['pack'][0]['set'].upper()}/{c['pack'][0]['code']}"


def simulate(F, key, market, n, seed):
    """Return per-pack totals for n simulated packs. Fixed sheets whole; allowDuplicates (or k = 1, or k > number of
    cards) with replacement; otherwise k distinct cards by literal successive weighted draws: each draw is
    proportional to weight among the cards not yet drawn (implemented as redraw-until-new, which has exactly that
    conditional law). Deliberately not the exponential-clock/keys construction reference.py uses."""
    rng = random.Random(seed)
    b = F["boosters"][key]
    sheets = {}
    sh_dup = {s: bool(sh.get("allowDuplicates")) for s, sh in b["sheets"].items()}
    for s, sh in b["sheets"].items():
        uu = list(sh["cards"])
        pr = [_price(F, u, _finish(s, sh.get("foil"), F["cards"][u].get("finishes", [])), market) for u in uu]
        cw, acc = [], 0
        for u in uu:
            acc += sh["cards"][u]
            cw.append(acc)
        fixed_val = sum(sh["cards"][u] * p for u, p in zip(uu, pr)) if sh.get("fixed") else None
        sheets[s] = (pr, cw, fixed_val)
    cfgs = b["boosters"]
    ccw, acc = [], 0
    for c in cfgs:
        acc += c["weight"]
        ccw.append(acc)
    picks = rng.choices(range(len(cfgs)), cum_weights=ccw, k=n)
    totals = []
    for ci in range(len(cfgs)):
        m = picks.count(ci)
        if not m:
            continue
        tot = [0.0] * m
        for s, k in cfgs[ci]["contents"].items():
            pr, cw, fixed_val = sheets[s]
            if fixed_val is not None:
                for i in range(m):
                    tot[i] += fixed_val
                continue
            if k == 1 or sh_dup[s] or k > len(pr):
                draws = rng.choices(pr, cum_weights=cw, k=m * k)
                for i in range(m):
                    tot[i] += sum(draws[i * k:(i + 1) * k])
            else:
                for i in range(m):
                    seen = set()
                    while len(seen) < k:
                        seen.add(min(bisect.bisect(cw, rng.random() * cw[-1]), len(pr) - 1))
                    tot[i] += sum(pr[j] for j in seen)
        totals += tot
    return totals


def mean_se(xs):
    n = len(xs)
    mu = sum(xs) / n
    var = sum((x - mu) ** 2 for x in xs) / (n - 1)
    return mu, math.sqrt(var / n)


def nodupe_sheet_delta(F, key, sheet, k, market, n, seed):
    """E[sum of k DISTINCT weighted draws] - k * weighted mean, by simulation (Efraimidis-Spirakis keys,
    = successive weighted sampling without replacement). Measures what the with-replacement mean overstates
    or understates when a sheet with unequal weights is drawn k > 1 times with no allowDuplicates."""
    rng = random.Random(seed)
    sh = F["boosters"][key]["sheets"][sheet]
    uu = list(sh["cards"])
    w = [sh["cards"][u] for u in uu]
    pr = [_price(F, u, _finish(sheet, sh.get("foil"), F["cards"][u].get("finishes", [])), market) for u in uu]
    lin = k * sum(a * b for a, b in zip(w, pr)) / sum(w)
    xs = []
    for _ in range(n):
        keys = sorted(range(len(uu)), key=lambda i: -math.log(rng.random()) / w[i])[:k]
        xs.append(sum(pr[i] for i in keys))
    mu, se = mean_se(xs)
    return mu - lin, se, lin


def main():
    import reference as R
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 100_000
    F = _load()
    print(f"{'product':20} {'market':10} {'analytic':>10} {'MC mean':>10} {'SE':>8} {'z':>6}")
    for i, pid in enumerate(PACK_PRODUCTS):
        for j, m in enumerate(("cardmarket", "tcgplayer")):
            ref = R.sealed_ev(F, F["pilots"][pid], m).ev
            mu, se = mean_se(simulate(F, booster_of(F, pid), m, n, seed=20041001 + 10 * i + j))
            print(f"{pid:20} {m:10} {ref:10.4f} {mu:10.4f} {se:8.4f} {(mu - ref) / se:6.2f}")


if __name__ == "__main__":
    sys.path.insert(0, HERE)
    main()
