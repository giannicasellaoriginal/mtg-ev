"""Vectorised Monte Carlo over a compiled product tree (DECISIONS 8, 9, 72).

All value tables (both markets x full / sellable at 1, 2, 5) are evaluated on the SAME simulated products.
- configs drawn with their weights; per sheet, rows are grouped by how many cards their config draws
- `fixed` sheets yield their whole list (no randomness inside)
- `allowDuplicates` sheets: independent draws
- otherwise draws without replacement by successive weighted sampling (= Efraimidis-Spirakis): draw with
  replacement and redraw any position that repeats an earlier card of the same row
- composites: each of `count` copies is simulated independently; `variable` picks one option per product
"""

from __future__ import annotations

import numpy as np

from .model import Fixed, Group, Pack, Variable, has_random

N = 100_000
SEED = 20041001


def alias_table(w: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Walker/Vose alias table: one weighted draw = one integer + one uniform."""
    S = len(w)
    p = w * S / w.sum()
    prob, alias = np.ones(S), np.arange(S)
    small = [i for i in range(S) if p[i] < 1]
    large = [i for i in range(S) if p[i] >= 1]
    while small and large:
        s, g = small.pop(), large.pop()
        prob[s], alias[s] = p[s], g
        p[g] -= 1 - p[s]
        (small if p[g] < 1 else large).append(g)
    return prob, alias


class SheetSampler:
    def __init__(self, weights: np.ndarray):
        self.S = len(weights)
        self.w = weights
        self.equal = bool(np.all(weights == weights[0]))
        if not self.equal:
            self.prob, self.alias = alias_table(weights)

    def one(self, rng, size):
        i = rng.integers(0, self.S, size=size)
        if self.equal:
            return i
        return np.where(rng.random(size) < self.prob[i], i, self.alias[i])

    def prefix_ok(self, k: int, replace: bool) -> bool:
        """True when draw() returns cards in draw order (so any prefix is a valid smaller draw)."""
        return replace or k == 1 or 2 * k <= self.S

    def draw(self, rng, m: int, k: int, replace: bool) -> np.ndarray:
        if replace or k == 1:
            return self.one(rng, (m, k))
        if 2 * k > self.S:  # dense draw: Efraimidis-Spirakis keys
            keys = rng.random((m, self.S)) ** (1.0 / self.w)
            return np.argpartition(-keys, k - 1, axis=1)[:, :k]
        # successive sampling: i.i.d. draws, then any position that repeats an earlier card of its row is redrawn
        picks = self.one(rng, (m, k))
        srt = np.sort(picks, axis=1)
        bad = np.flatnonzero((srt[:, 1:] == srt[:, :-1]).any(axis=1))
        if len(bad):
            sub = picks[bad]
            for j in range(1, k):
                idx = np.flatnonzero((sub[:, :j] == sub[:, j:j + 1]).any(axis=1))
                while len(idx):
                    sub[idx, j] = self.one(rng, len(idx))
                    idx = idx[(sub[idx, :j] == sub[idx, j:j + 1]).any(axis=1)]
            picks[bad] = sub
        return picks


BATCH_ROWS = 1_000_000


def max_cards(node) -> float:
    """Most cards one product can hold (bounds the integer totals)."""
    if isinstance(node, Group):
        return sum(c * max_cards(n) for c, _, n in node.items)
    if isinstance(node, Variable):
        return max(max_cards(n) for _, n in node.options)
    if isinstance(node, Pack):
        return float(sum(sh.n_by_config for sh in node.sheets).max()) if node.sheets else 0.0
    return float(sum(c for _, _, c in node.entries))


class _RowGather:
    def __init__(self, a: np.ndarray):
        self.a = a
        self.T, self.dt = a.shape[1], a.dtype
        self.v = a.view(np.dtype((np.void, a.shape[1] * a.dtype.itemsize))).ravel()

    def __getitem__(self, idx):
        return self.v[idx].view(self.dt).reshape(len(idx), self.T)


class Simulator:
    """Totals are kept as (n, T) so one card's T values are contiguous when gathered."""

    def __init__(self, V: np.ndarray, kidx: dict, rng, tree):
        # Prices are whole cents (MTGJSON prices and converted prices are rounded to the cent): simulate in integer
        # cents, which is exact and halves the memory traffic. Otherwise fall back to float64.
        # int32 when no product total can overflow it (max cents x max cards < 2^31), else int64.
        cents = np.rint(V * 100)
        self.scale = 100.0 if np.all(np.abs(cents - V * 100) < 1e-6) else 1.0
        bound = float(cents.max(initial=0)) * max_cards(tree)
        self.dtype = (np.int32 if bound < 2**31 - 1 else np.int64) if self.scale == 100.0 else np.float64
        Vs = cents.astype(self.dtype) if self.scale == 100.0 else V
        self.Vt = np.ascontiguousarray(Vs.T)          # (K, T)
        self.T = V.shape[0]
        self.kidx, self.rng = kidx, rng
        self._sheet_cache: dict = {}

    def const(self, node) -> np.ndarray:
        """Value vector (T,) of a node without random parts."""
        if isinstance(node, Group):
            return sum((c * self.const(n) for c, _, n in node.items), np.zeros(self.T, dtype=self.dtype))
        cols = [self.kidx[k] for _, k, _ in node.entries]
        cnt = np.array([c for _, _, c in node.entries], dtype=self.dtype)
        return cnt @ self.Vt[cols].astype(self.dtype) if cols else np.zeros(self.T, dtype=self.dtype)

    def _sheet(self, sh):
        hit = self._sheet_cache.get(id(sh))
        if hit is None:
            cols = np.array([self.kidx[k] for k in sh.keys])
            Vs = np.ascontiguousarray(self.Vt[cols])   # (S, T)
            # each card's T values as one opaque item: a 1-D gather of these is faster than a 2-D fancy index
            Vs = _RowGather(Vs)
            fixed_val = (sh.weights.astype(self.dtype) @ Vs.a.astype(self.dtype)) if sh.fixed else None
            hit = (Vs, SheetSampler(sh.weights), fixed_val)
            self._sheet_cache[id(sh)] = hit
        return hit

    def run(self, node, n: int) -> np.ndarray:
        if not has_random(node):
            return np.repeat(self.const(node)[None, :], n, axis=0)
        tot = np.zeros((n, self.T), dtype=self.dtype)
        if isinstance(node, Group):
            for cnt, _, child in node.items:
                if not has_random(child):
                    tot += cnt * self.const(child)[None, :]
                    continue
                left = cnt
                while left:   # copies are independent: simulate b copies of n products at once
                    b = max(1, min(left, BATCH_ROWS // n))
                    tot += self.run(child, b * n).reshape(b, n, self.T).sum(axis=0)
                    left -= b
        elif isinstance(node, Variable):
            probs = np.array([p for p, _ in node.options])
            pick = self.rng.choice(len(probs), size=n, p=probs / probs.sum())
            for i, (_, child) in enumerate(node.options):
                rows = np.flatnonzero(pick == i)
                if len(rows):
                    tot[rows] = self.run(child, len(rows))
        elif isinstance(node, Pack):
            nc = len(node.config_probs)
            cfg = self.rng.choice(nc, size=n, p=node.config_probs) if nc > 1 else np.zeros(n, dtype=np.int64)
            fixed = [sh for sh in node.sheets if sh.fixed]
            if fixed:   # fixed sheets: one value per config, added in one step
                per_cfg = np.zeros((nc, self.T), dtype=self.dtype)
                for sh in fixed:
                    per_cfg += (sh.n_by_config > 0)[:, None] * self._sheet(sh)[2][None, :].astype(self.dtype)
                tot += per_cfg[cfg]
            for sh in node.sheets:
                if sh.fixed:
                    continue
                Vs, sampler, _ = self._sheet(sh)
                k_row = sh.n_by_config[cfg]
                kmax = int(k_row.max())
                if kmax <= 0:
                    continue
                if sampler.prefix_ok(kmax, sh.allow_dup):
                    # draw kmax cards for every row and keep the first k of each row: a prefix of successive
                    # draws without replacement is itself such a draw, so no per-row grouping is needed
                    picks = sampler.draw(self.rng, n, kmax, sh.allow_dup)
                    kmin = int(k_row.min())
                    for j in range(kmax):   # column by column: cheaper than gathering (n, k, T) and summing
                        if j < kmin:
                            tot += Vs[picks[:, j]]
                        else:
                            tot += Vs[picks[:, j]] * (k_row > j)[:, None]
                else:
                    for k in np.unique(k_row):
                        k = int(k)
                        if k > 0:
                            rows = np.flatnonzero(k_row == k)
                            tot[rows] += Vs.a[sampler.draw(self.rng, len(rows), k, sh.allow_dup)].sum(axis=1)
        return tot


def simulate(tree, V: np.ndarray, kidx: dict, n: int = N, seed: int = SEED) -> np.ndarray:
    """-> (T, n) totals: row t = value table t of each simulated product."""
    sim = Simulator(V, kidx, np.random.default_rng(seed), tree)
    out = sim.run(tree, n).T
    return out / sim.scale if sim.scale != 1.0 else out


def summarize(x: np.ndarray, exact: float, refs: list[float], bins: int = 50, hist: bool = True) -> dict:
    n = len(x)
    mean = float(x.mean())
    se = float(x.std(ddof=1) / np.sqrt(n)) if n > 1 else 0.0
    if se > 0:
        z = (mean - exact) / se
    else:
        z = 0.0 if abs(mean - exact) <= 1e-9 * max(1.0, abs(exact)) else float("inf")
    out = {"n": n, "mean": mean, "stderr": se, "z": z,
           "median": float(np.median(x)), "p10": float(np.percentile(x, 10)), "p90": float(np.percentile(x, 90))}
    if hist:
        lo, hi = max(float(x.min()), 1e-2), max(float(x.max()), 2e-2)
        edges = np.geomspace(lo, hi, bins + 1)
        counts, _ = np.histogram(np.clip(x, lo, hi), bins=edges)
        out["hist"] = {"scale": "log", "edges": [round(float(e), 4) for e in edges],
                       "shares": [round(float(c) / n, 6) for c in counts]}
        out["tails"] = {f"{r:g}": float((x > r).mean()) for r in refs}
    return out
