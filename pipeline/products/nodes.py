"""Product tree nodes (Pack, Fixed, Group, Variable), the exact draw maths and the exact values (see model.py)."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np


class Quarantine(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code, self.message = code, message


@dataclass
class SheetModel:
    name: str
    foil: bool
    keys: list            # card keys (uuid, finish), one per sheet entry
    weights: np.ndarray   # card weights
    fixed: bool
    allow_dup: bool
    balance: bool
    n_by_config: np.ndarray  # cards drawn from this sheet in each config

    copies: np.ndarray | None = None   # expected copies per card per pack, set only for `successive` sheets

    @property
    def probs(self) -> np.ndarray:
        return self.weights / self.weights.sum()

    @property
    def successive(self) -> bool:
        """Drawn more than once, without duplicates, with unequal weights (DECISIONS 72, 80): a card's chance to be
        in the pack is not k x weight / total weight, so it is computed by `inclusion`."""
        return (not self.fixed and not self.allow_dup and self.n_by_config.max() > 1
                and bool(np.any(self.weights != self.weights[0])))

    def inclusion(self, k: int) -> np.ndarray:
        """Chance that each card is among k successive weighted draws without replacement (sums to k)."""
        if k <= 0:
            return np.zeros(len(self.weights))
        ws, inv, cnt = np.unique(self.weights, return_inverse=True, return_counts=True)
        means = class_draw_means(tuple(zip(ws.tolist(), cnt.tolist())), int(k))[int(k)]
        return (means / cnt)[inv]


MAX_SUCCESSIVE_STATES = 200_000


@lru_cache(maxsize=4096)
def class_draw_means(classes: tuple, kmax: int) -> np.ndarray:
    """Successive weighted sampling without replacement, exactly (DECISIONS 80).

    classes = ((weight, cards), ...): the sheet's cards grouped by weight. Each draw picks a remaining card with
    chance weight / remaining total weight (what the Monte Carlo and Efraimidis-Spirakis keys do). Cards of equal
    weight are exchangeable, so the state after j draws is how many cards of each class were drawn: a Markov chain
    whose distribution is propagated exactly, step by step. Returns E[cards drawn from class g] for j = 0..kmax
    (row j); a card of class g is in a j-card draw with chance row_j[g] / cards_g. Only floating-point rounding
    separates this from the exact rational answer (relative error ~1e-15 per step).
    """
    G = len(classes)
    w = [float(c[0]) for c in classes]
    n = [int(c[1]) for c in classes]
    if kmax > sum(n):
        raise Quarantine("unsupported", f"{kmax} draws from {sum(n)} cards without duplicates")
    out = np.zeros((kmax + 1, G))
    dist = {(0,) * G: 1.0}
    for j in range(1, kmax + 1):
        nxt: dict = {}
        for m, p in dist.items():
            rem = [(n[g] - m[g]) * w[g] for g in range(G)]
            tot = sum(rem)
            for g in range(G):
                if rem[g] > 0:
                    s = m[:g] + (m[g] + 1,) + m[g + 1:]
                    nxt[s] = nxt.get(s, 0.0) + p * (rem[g] / tot)
        dist = nxt
        if len(dist) > MAX_SUCCESSIVE_STATES:
            raise Quarantine("unsupported", f"{kmax} weighted draws over {G} weight classes: too many states to "
                                            f"compute exactly")
        for m, p in dist.items():
            for g in range(G):
                out[j, g] += p * m[g]
    out.flags.writeable = False
    return out


@dataclass
class Pack:
    key: str              # "SET/code"
    name: str
    config_probs: np.ndarray
    sheets: list
    notes: list = field(default_factory=list)

    def expected_draws(self, sh: SheetModel) -> float:
        return float(self.config_probs @ sh.n_by_config)

    def expected_copies(self, sh: SheetModel) -> np.ndarray:
        """Expected copies of each card of the sheet per pack: sum over configs of P(config) x inclusion."""
        ec = np.zeros(len(sh.keys))
        for p, k in zip(self.config_probs, sh.n_by_config):
            if k > 0:
                ec += p * sh.inclusion(int(k))
        return ec


@dataclass
class Fixed:
    label: str
    entries: list         # [(slot, key, count)]


@dataclass
class Group:
    items: list           # [(count, part label, node)]


@dataclass
class Variable:
    options: list         # [(probability, node)]



def has_random(node) -> bool:
    if isinstance(node, (Pack, Variable)):
        return True
    if isinstance(node, Group):
        return any(has_random(n) for _, _, n in node.items)
    return False


# --- exact values -------------------------------------------------------------------------------------------------
def linear_rows(node, mult: float = 1.0, part: str | None = None, out: list | None = None) -> list:
    """[(part, slot, key, expected copies)]; part = top-level contents item, slot = sheet / deck board / card."""
    out = [] if out is None else out
    if isinstance(node, Group):
        for cnt, label, child in node.items:
            linear_rows(child, mult * cnt, part if part is not None else (f"{cnt} x {label}" if cnt != 1 else label),
                        out)
    elif isinstance(node, Variable):
        for p, child in node.options:
            linear_rows(child, mult * p, part, out)
    elif isinstance(node, Pack):
        for sh in node.sheets:
            if sh.copies is not None:   # successive draws (DECISIONS 80)
                for k, c in zip(sh.keys, sh.copies):
                    out.append((part, f"{node.key}:{sh.name}", k, mult * float(c)))
                continue
            ed = node.expected_draws(sh)
            for k, pr in zip(sh.keys, sh.probs):
                out.append((part, f"{node.key}:{sh.name}", k, mult * ed * pr))
    elif isinstance(node, Fixed):
        for slot, k, c in node.entries:
            out.append((part, slot, k, mult * c))
    return out


def tree_value(node, price) -> float:
    """Exact value by recursion (independent of linear_rows; used for the 'contributions sum' invariant)."""
    if isinstance(node, Group):
        return sum(c * tree_value(n, price) for c, _, n in node.items)
    if isinstance(node, Variable):
        return sum(p * tree_value(n, price) for p, n in node.options)
    if isinstance(node, Pack):
        return sum(float(sh.copies @ np.array([price(k) for k in sh.keys])) if sh.copies is not None else
                   node.expected_draws(sh) * float(sh.probs @ np.array([price(k) for k in sh.keys]))
                   for sh in node.sheets)
    return sum(c * price(k) for _, k, c in node.entries)
