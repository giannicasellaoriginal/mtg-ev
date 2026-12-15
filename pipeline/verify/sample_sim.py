"""Numpy simulation of whole products for sample_check.py: a second method next to reference.py's exact values.

Packs: fixed sheet whole; allowDuplicates (or one draw) with replacement; else distinct cards by successive weighted
sampling (Efraimidis-Spirakis keys). Arrays are (market, threshold, draw); pricers = one reference.Pricer per market.
"""
from fractions import Fraction

import numpy as np

import reference as R

THRESH = (0.0, 1.0, 2.0, 5.0)


def price_row(pricers, uuid, finish):
    p = np.array([[pr.price(uuid, finish) or 0.0] for pr in pricers])
    return np.where(p >= np.array(THRESH), p, 0.0)


def without_config(cf):
    return {k: v for k, v in cf.items() if k != "variable_config"}


class PackSim:
    def __init__(self, F, key, pricers):
        b = F["boosters"][key]
        self.sheets = {}
        for s, sh in b["sheets"].items():
            w = np.array(list(sh["cards"].values()), dtype=float)
            P = np.stack([price_row(pricers, u, R.sheet_finish(s, sh, F["cards"][u])) for u in sh["cards"]], axis=2)
            self.sheets[s] = dict(w=w, cum=np.cumsum(w) / w.sum(), P=P, dup=bool(sh.get("allowDuplicates")),
                                  fixed=(P * w).sum(axis=2) if sh.get("fixed") else None)
        self.cfgs = b["boosters"]
        cw = np.array([c["weight"] for c in self.cfgs], dtype=float)
        self.ccum = np.cumsum(cw) / cw.sum()

    def draw(self, sh, m, k, rng):
        S = len(sh["w"])
        if sh["dup"] or k == 1 or k > S:
            return np.minimum(np.searchsorted(sh["cum"], rng.random((m, k))), S - 1)
        out = np.empty((m, k), dtype=np.int64)
        step = max(1, 4_000_000 // S)
        for a in range(0, m, step):
            keys = -np.log(rng.random((min(step, m - a), S))) / sh["w"]
            out[a:a + step] = np.argpartition(keys, k - 1, axis=1)[:, :k]
        return out

    def sim(self, n, rng):
        ci = np.minimum(np.searchsorted(self.ccum, rng.random(n)), len(self.cfgs) - 1)
        tot = np.zeros((2, len(THRESH), n))
        for c in np.unique(ci):
            rows = np.flatnonzero(ci == c)
            for s, k in self.cfgs[c]["contents"].items():
                sh = self.sheets[s]
                if sh["fixed"] is not None:
                    tot[:, :, rows] += sh["fixed"][:, :, None]
                elif k:
                    tot[:, :, rows] += sh["P"][:, :, self.draw(sh, len(rows), k, rng)].sum(axis=3)
        return tot


class ProductSim:
    def __init__(self, F, pricers):
        self.F, self.pricers, self.packs = F, pricers, {}

    def npacks(self, contents):
        tot = 0
        for kind, items in contents.items():
            for it in items:
                if kind == "pack":
                    tot += it.get("count", 1)
                elif kind == "sealed":
                    tot += it.get("count", 1) * self.npacks(self.F["sealed"][it["uuid"]].get("contents", {}))
                elif kind == "variable":
                    tot += it.get("count", 1) * max(self.npacks(without_config(cf)) for cf in it["configs"])
        return tot

    def item(self, kind, it, n, rng):
        if kind == "pack":
            key = f"{it['set'].upper()}/{it['code']}"
            if key not in self.packs:
                self.packs[key] = PackSim(self.F, key, self.pricers)
            return self.packs[key].sim(n, rng)
        if kind == "sealed":
            return self.sim(self.F["sealed"][it["uuid"]].get("contents", {}), n, rng)
        tot = np.zeros((2, len(THRESH), n))
        if kind == "variable":
            vc = [cf.get("variable_config") for cf in it["configs"]]
            ps = [float(Fraction(v[0]["chance"], v[0]["weight"])) if all(vc) else 1 / len(vc) for v in vc]
            cum = np.cumsum(ps)
            pick = np.minimum(np.searchsorted(cum, rng.random(n) * cum[-1]), len(ps) - 1)
            for j, cf in enumerate(it["configs"]):
                rows = np.flatnonzero(pick == j)
                if len(rows):
                    tot[:, :, rows] = self.sim(without_config(cf), len(rows), rng)
        return tot

    def sim(self, contents, n, rng):
        tot = np.zeros((2, len(THRESH), n))
        for kind, items in contents.items():
            for it in items:
                if kind in ("deck", "card"):
                    lines = R.contents_ev(self.F, {kind: [it]}, R.MARKETS[0], self.pricers[0]).lines
                    tot += sum(k * price_row(self.pricers, u, fin) for (_, u, fin), k in lines.items())[:, :, None]
                elif kind != "other":
                    for _ in range(it.get("count", 1)):
                        tot += self.item(kind, it, n, rng)
        return tot


def simulate(F, uuid, pricers, n_max, rng):
    """(market, threshold, draw) values of the product, or None when nothing in it is random."""
    ps = ProductSim(F, pricers)
    contents = F["sealed"][uuid].get("contents", {})
    npk = ps.npacks(contents)
    return ps.sim(contents, int(min(n_max, max(4000, 3_000_000 // npk))), rng) if npk else None
