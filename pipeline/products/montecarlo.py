"""Vectorised Monte Carlo over a compiled product tree (DECISIONS 8, 9, 72).

All value tables (both markets x full / sellable at 1, 2, 5) are evaluated on the SAME simulated products.
- configs drawn with their weights; per sheet, rows are grouped by how many cards their config draws
- `fixed` sheets yield their whole list (no randomness inside)
- `allowDuplicates` sheets: independent draws
- otherwise draws without replacement by successive weighted sampling (= Efraimidis-Spirakis): draw with
  replacement and redraw any position that repeats an earlier card of the same row
- composites: `count` copies of a random part come from one pool of simulated copies, each pool row used exactly
  `count` times (DECISIONS 77), or from COPIES_ALONE copies on are all simulated (131); `variable` picks one option
- every node returns its totals and the variance of their mean, so the 4-standard-error check stays exact
"""

from __future__ import annotations

import numpy as np

from .model import Fixed, Group, Pack, Variable, has_random

N = 100_000
# A pool of N packs holds only about N / M independent products of M packs, so shares of large ones were off by up to
# 2 points: from COPIES_ALONE copies of a part on, N_ALONE products are simulated with every copy drawn (DECISIONS 131).
COPIES_ALONE = 24
N_ALONE = 20_000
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


BATCH_ROWS = 20_000   # small enough for the processor cache
# Pooled copies (DECISIONS 77): a product holding cnt copies of a random part takes them from one pool of n simulated
# copies (nested: a case's 6 boxes from a pool of boxes whose 36 packs come from a pool of packs). With M copies of a
# part per product (216 packs in a case), two of them coincide with chance about M^2 / 2n, which inflates the
# product's variance by about (M - 1) / n; pooling is used only when that is <= 0.5% (n >= 200 (M - 1)).
POOL_MIN_ROWS_PER_COPY = 200


def max_cards(node) -> float:
    """Most cards one product can hold (bounds the integer totals)."""
    if isinstance(node, Group):
        return sum(c * max_cards(n) for c, _, n in node.items)
    if isinstance(node, Variable):
        return max(max_cards(n) for _, n in node.options)
    if isinstance(node, Pack):
        return float(sum(sh.n_by_config for sh in node.sheets).max()) if node.sheets else 0.0
    return float(sum(c for _, _, c in node.entries))


def most_copies(node, copies: int = 1) -> int:
    """Most copies of one random part in a product (a case of 6 boxes of 36 packs: 216)."""
    if isinstance(node, Variable):
        return max((most_copies(c, copies) for _, c in node.options), default=1)
    if isinstance(node, Group):
        return max((most_copies(c, copies * cnt) for cnt, _, c in node.items if has_random(c)), default=1)
    return copies


class _RowGather:
    def __init__(self, a: np.ndarray):
        self.a = a
        self.T, self.dt = a.shape[1], a.dtype
        self.v = a.view(np.dtype((np.void, a.shape[1] * a.dtype.itemsize))).ravel()

    def __getitem__(self, idx):
        return self.v[idx].view(self.dt).reshape(len(idx), self.T)


class Simulator:
    """Totals are kept as (n, T) so one card's T values are contiguous when gathered."""

    def __init__(self, V: np.ndarray, kidx: dict, rng, tree, pooled: bool = True):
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
        self.kidx, self.rng, self.pooled = kidx, rng, pooled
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

    def run(self, node, n: int, copies: int = 1) -> tuple[np.ndarray, np.ndarray]:
        """-> (totals (n, T), v (T,)): v is the variance of totals.mean(axis=0) as an estimate of the node's exact
        expected value. Rows of a pack are independent (v = s^2 / n); pooled copies are not, so v is carried up the
        tree instead of being recomputed from the rows (DECISIONS 77). `copies`: copies of this node in one product."""
        v = np.zeros(self.T)
        if not has_random(node):
            return np.repeat(self.const(node)[None, :], n, axis=0), v
        tot = np.zeros((n, self.T), dtype=self.dtype)
        if isinstance(node, Group):
            for cnt, _, child in node.items:
                if not has_random(child):
                    tot += cnt * self.const(child)[None, :]
                    continue
                m = copies * cnt
                if self.pooled and cnt > 1 and n >= POOL_MIN_ROWS_PER_COPY * (m - 1):
                    # pooled copies: simulate n copies once and give every product cnt of them, through cnt random
                    # permutations of the pool. Every pool row is used exactly cnt times, so the item's mean is
                    # exactly cnt x the pool's mean: v = cnt^2 x v_pool, and the z-check stays exact.
                    pool, vp = self.run(child, n, m)
                    rows = _RowGather(np.ascontiguousarray(pool))
                    for _ in range(cnt):
                        tot += rows[self.rng.permutation(n)]
                    v += cnt * cnt * vp
                    continue
                left = cnt
                while left:   # independent copies: simulate b copies of n products at once
                    b = max(1, min(left, BATCH_ROWS // n))
                    a, vb = self.run(child, b * n, m)
                    tot += a.reshape(b, n, self.T).sum(axis=0)
                    v += b * b * vb       # item mean = sum over batches of b x (mean of the batch's b*n rows)
                    left -= b
        elif isinstance(node, Variable):
            probs = np.array([p for p, _ in node.options])
            pick = self.rng.choice(len(probs), size=n, p=probs / probs.sum())
            shares, means = [], []
            for i, (_, child) in enumerate(node.options):
                rows = np.flatnonzero(pick == i)
                if len(rows):
                    a, vi = self.run(child, len(rows), copies)
                    tot[rows] = a
                    s = len(rows) / n
                    shares.append(s)
                    means.append(a.mean(axis=0, dtype=np.float64))
                    v += s * s * vi
            mu = sum(s * m for s, m in zip(shares, means))
            v += sum(s * (m - mu) ** 2 for s, m in zip(shares, means)) / n   # which option each row got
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
            if n > 1:   # packs are drawn independently: the usual variance of a mean
                v = tot.var(axis=0, ddof=1, dtype=np.float64) / n
        return tot, v


def simulate(tree, V: np.ndarray, kidx: dict, n: int = N, seed: int = SEED) -> tuple[np.ndarray, np.ndarray]:
    """-> ((T, n) totals: row t = value table t of each simulated product, (T,) standard errors of their means);
    at most N_ALONE products when they hold COPIES_ALONE copies of a part or more."""
    alone = most_copies(tree) >= COPIES_ALONE
    sim = Simulator(V, kidx, np.random.default_rng(seed), tree, pooled=not alone)
    tot, v = sim.run(tree, min(n, N_ALONE) if alone else n)
    out, se = tot.T, np.sqrt(v)
    return (out / sim.scale, se / sim.scale) if sim.scale != 1.0 else (out, se)


HIST_BINS = 50     # log-scale bins of a value histogram
SHARE_DIGITS = 4   # decimals of the sellable histograms' shares and tails (file size: DECISIONS 119)


def log_edges(x: np.ndarray, bins: int = HIST_BINS) -> np.ndarray:
    """Log-spaced edges from the smallest value (at least 0.01) to the largest of x."""
    lo, hi = (max(float(x.min()), 1e-2), max(float(x.max()), 2e-2)) if len(x) else (1e-2, 2e-2)
    return np.geomspace(lo, max(hi, lo * 1.01), bins + 1)   # all values equal (a fixed deck): edges must still increase


def shares(x: np.ndarray, edges: np.ndarray, n: int, nd: int) -> list[float]:
    """Share of n draws in each bin; x outside the edges counts in the first or last bin."""
    counts, _ = np.histogram(np.clip(x, edges[0], edges[-1]), bins=edges)
    return [round(float(c) / n, nd) for c in counts]


def summarize(x: np.ndarray, exact: float, refs: list[float], bins: int = HIST_BINS, hist: bool = True,
              se: float | None = None) -> dict:
    """`se`: standard error of the mean from the simulator (needed when rows share pooled copies); default: the
    rows' own s / sqrt(n), valid for independent rows."""
    n = len(x)
    mean = float(x.mean())
    if se is None:
        se = float(x.std(ddof=1) / np.sqrt(n)) if n > 1 and x.min() != x.max() else 0.0
    se = float(se)
    if se > 0:
        z = (mean - exact) / se
    else:
        z = 0.0 if abs(mean - exact) <= 1e-9 * max(1.0, abs(exact)) else float("inf")
    out = {"n": n, "mean": mean, "stderr": se, "z": z,
           "median": float(np.median(x)), "p10": float(np.percentile(x, 10)), "p90": float(np.percentile(x, 90))}
    if hist:
        edges = log_edges(x, bins)
        out["hist"] = {"scale": "log", "edges": [round(float(e), 4) for e in edges], "shares": shares(x, edges, n, 6)}
        out["tails"] = {f"{r:g}": float((x > r).mean()) for r in refs}
    return out


def sellable_hists(rows: list[np.ndarray], refs: list[float]) -> tuple[list[float], list[dict]]:
    """Sellable values at the bulk thresholds above 0 (DECISIONS 119): one log scale for all, HIST_BINS bins from the
    smallest non-zero value to the largest, published as its range [lo, hi] (edge k = lo x (hi / lo)^(k / bins));
    draws worth 0 are left out of the shares (they are `zero_share_by`). -> ([lo, hi], [{hist_shares, tails}] per row)."""
    e = log_edges(np.concatenate([x[x > 0] for x in rows]))
    lo, hi = round(float(e[0]), 4), round(float(e[-1]), 4)
    edges = lo * (hi / lo) ** (np.arange(HIST_BINS + 1) / HIST_BINS)   # the schema's formula on the published range
    return ([lo, hi],
            [{"hist_shares": shares(x[x > 0], edges, len(x), SHARE_DIGITS),
              "tails": {f"{r:g}": round(float((x > r).mean()), SHARE_DIGITS) for r in refs}} for x in rows])
