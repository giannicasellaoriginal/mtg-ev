"""Product models: finishes, prices, pack models and the recursive `contents` evaluator.

A product compiles to a tree of nodes that does not depend on prices:

    Pack      one booster: weighted configs, each drawing n cards from named sheets
    Fixed     cards that are always there (deck boards, `card` entries)
    Group     a `contents` object: [(count, child)]
    Variable  one of several contents, [(probability, child)]

`linear_rows` flattens the tree into (part, slot, card key, expected copies) rows: the exact value in any market is
sum(expected copies x price), so values, sellable values, slots and top cards all come from the same rows. The
tree is also what the Monte Carlo walks.

Rules (DECISIONS 52, 69-73, 80; pipeline/verify/QUESTIONS.md): see the functions below. Anything the model can't
represent raises Quarantine with a code and a message; the product is then not valued.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np

MARKETS = ("cardmarket", "tcgplayer")
CURRENCY = {"cardmarket": "EUR", "tcgplayer": "USD"}
OTHER = {"cardmarket": "tcgplayer", "tcgplayer": "cardmarket"}
MAX_DEPTH = 20
DECK_BOARDS_COUNTED = ("commander", "displayCommander", "mainBoard", "sideBoard", "planes", "schemes",
                       "tokens")   # rule 71; tokens are cards like any other (DECISIONS 115)
UNPRICED = ("converted", "missing")   # price sources that count as unpriced; "token" = a token with no price: 0, not unpriced
ONLINE_SUBTYPES = {"mtgo_redemption"}
DIGITAL_BOOSTERS = ("arena", "mtgo")   # rule 73: booster types no sold product uses


class Quarantine(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code, self.message = code, message


# --- finishes (DECISIONS 69) --------------------------------------------------------------------------------------
def sheet_finish(sheet_name: str, foil_sheet: bool, finishes: list[str]) -> str:
    """etched if the sheet name contains "etched", or (foil sheet) the card has etched but not foil;
    otherwise foil for a foil sheet and normal for a non-foil one."""
    if "etched" in sheet_name.lower():
        return "etched"
    if not foil_sheet:
        return "normal"
    if "etched" in finishes and "foil" not in finishes:
        return "etched"
    return "foil"


def deck_entry_finish(e: dict) -> str:
    if e.get("isEtched"):
        return "etched"
    return "foil" if e.get("isFoil") else "normal"


def card_item_finish(it: dict) -> str:
    fins = it.get("finishes") or []
    if it.get("etched") or fins == ["etched"]:
        return "etched"
    return "foil" if it.get("foil") else "normal"


# --- prices (DECISIONS 52, 70) ------------------------------------------------------------------------------------
class Pricer:
    """Price of a card key in one market.

    1. this market's price for the exact finish; if the uuid has none, another face of the same card (Q-faces);
    2. else the other market's price (same lookup), converted at the ECB rate and rounded to the cent;
    3. else None (counts 0). Zero, negative or NaN prices are missing. A finish is never borrowed from another.
    """

    def __init__(self, world: dict, market: str):
        self.W, self.market = world, market
        self.rate = (world.get("snapshot") or {}).get("ecb_usd_per_eur")
        self._cache: dict = {}
        self.face_fallbacks: set = set()

    def own(self, uuid: str, finish: str, market: str | None = None) -> float | None:
        market = market or self.market
        prices = self.W["prices"]
        p = prices.get(uuid, {}).get(market, {}).get(finish)
        if p is None and f"{uuid}:{finish}" not in (self.W.get("spikes") or {}).get(market, ()):
            # (a replaced outlier, DECISIONS 113, is converted from the other market, never taken from another face)
            for other in self.W["cards"].get(uuid, {}).get("otherFaceIds", []) or []:
                q = prices.get(other, {}).get(market, {}).get(finish)
                if q is not None:
                    if market == self.market:
                        self.face_fallbacks.add((uuid, finish))
                    p = q
                    break
        if p is not None and not p > 0:
            p = None
        return p

    def lookup(self, key: tuple[str, str]) -> tuple[float | None, str]:
        """-> (price or None, "own" | "converted" | "missing" | "token"); "token": a token with no price anywhere
        (DECISIONS 115), valued 0 but not unpriced."""
        hit = self._cache.get(key)
        if hit is not None:
            return hit
        uuid, finish = key
        p = self.own(uuid, finish)
        res = (p, "own")
        if p is None:
            res = (None, "token" if self.W["cards"].get(uuid, {}).get("token") else "missing")
            if self.rate:
                q = self.own(uuid, finish, OTHER[self.market])
                if q is not None:
                    conv = round(q * self.rate if self.market == "tcgplayer" else q / self.rate, 2)
                    if conv > 0:
                        res = (conv, "converted")
        self._cache[key] = res
        return res


# --- nodes --------------------------------------------------------------------------------------------------------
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
# False reproduces the v0.5 rule (k x weight / total weight), which Quinn's golden.json still uses (DECISIONS 80)
SUCCESSIVE_EXACT = True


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


def compile_pack(W: dict, key: str, notes: list) -> Pack:
    if key.split("/", 1)[1].endswith(DIGITAL_BOOSTERS) or "-arena" in key:
        raise Quarantine("digital_booster", f"booster {key} is digital-only")
    b = W["boosters"].get(key)
    if b is None:
        raise Quarantine("unresolved", f"booster {key} not in MTGJSON")
    cfgs = b.get("boosters") or []
    tw = sum(c["weight"] for c in cfgs)
    if not cfgs or tw != b.get("boostersTotalWeight") or tw <= 0:
        raise Quarantine("invariant", f"{key}: config weights {tw} != boostersTotalWeight {b.get('boostersTotalWeight')}")
    used = sorted({s for c in cfgs for s, n in c["contents"].items() if n > 0})
    cards = W["cards"]
    sheets = []
    for s in used:
        sh = b["sheets"].get(s)
        if sh is None:
            raise Quarantine("unresolved", f"{key}: sheet {s} not defined")
        sw = sum(sh["cards"].values())
        if sw != sh.get("totalWeight"):
            raise Quarantine("invariant", f"{key}/{s}: card weights {sw} != totalWeight {sh.get('totalWeight')}")
        # Q-faces: a side-b uuid is replaced by its side-a uuid; a card listed twice keeps its first entry
        entries: dict[str, int] = {}
        for u, w in sh["cards"].items():
            c = cards.get(u)
            if c is None:
                raise Quarantine("unresolved", f"{key}/{s}: card {u} not in MTGJSON")
            if c.get("side") not in (None, "a"):
                a = [o for o in c.get("otherFaceIds") or [] if cards.get(o, {}).get("side") == "a"]
                if a:
                    u = a[0]
                    notes.append(("face_normalised", f"{key}/{s}: a side-b entry was replaced by side a"))
            if u in entries:
                notes.append(("face_normalised", f"{key}/{s}: both faces of one card listed; counted once"))
                continue
            entries[u] = w
        foil = bool(sh.get("foil"))
        keys = [(u, sheet_finish(s, foil, cards[u].get("finishes") or [])) for u in entries]
        n_by = np.array([c["contents"].get(s, 0) for c in cfgs], dtype=float)
        fixed = bool(sh.get("fixed"))
        allow = bool(sh.get("allowDuplicates"))
        if fixed and any(n not in (0, sw) for n in n_by):
            raise Quarantine("unsupported", f"{key}/{s}: fixed sheet drawn {sorted(set(n_by))} != totalWeight {sw}")
        if not fixed and not allow and n_by.max() > len(entries):
            raise Quarantine("unsupported", f"{key}/{s}: {int(n_by.max())} draws from {len(entries)} cards without duplicates")
        sheets.append(SheetModel(s, foil, keys, np.array(list(entries.values()), dtype=float), fixed, allow,
                                 bool(sh.get("balanceColors")), n_by))
    probs = np.array([c["weight"] for c in cfgs], dtype=float) / tw
    pk = Pack(key, b.get("name") or key, probs, sheets)
    if any(s.balance for s in sheets):
        notes.append(("balance_colors", "colour balancing not modelled (mean effect negligible)"))
    if any(s.allow_dup for s in sheets):
        notes.append(("allow_duplicates", "a sheet allows duplicates: its draws are independent"))
    for s in sheets:
        if s.successive and SUCCESSIVE_EXACT:
            # invariants (DECISIONS 80): every inclusion probability in [0, 1], k per draw of k cards
            for k in sorted({int(x) for x in s.n_by_config if x > 0}):
                pi = s.inclusion(k)
                if pi.min() < -1e-12 or pi.max() > 1 + 1e-12 or abs(pi.sum() - k) > 1e-9 * k:
                    raise Quarantine("invariant", f"{key}/{s.name}: inclusion probabilities for {k} draws out of "
                                                  f"[0, 1] or sum {pi.sum():.12g} != {k}")
            s.copies = pk.expected_copies(s)
    if any(s.copies is not None for s in sheets):
        notes.append(("successive_draws", "a sheet with unequal weights gives several different cards: each card's "
                                          "chance is computed exactly for draws without replacement"))
    return pk


def list_in_token_slot(pack: Pack) -> float:
    """Expected cards per pack that MTGJSON's cardCount does not count (DECISIONS 77).

    In Set Boosters (ZNR to WOE, CLB, CMM) the 'token or ad card' slot holds a card from The List in 25% of packs
    (Wizards' 'Collecting ...' articles). MTGJSON's booster data lists that card, so its configurations hold 13 cards
    (16 in CLB/CMM) 25% of the time, while the product's cardCount counts the 12 (15) Magic cards outside that slot.
    The model is right: the List card is a real card in the pack and is valued; only the cardCount check allows it.
    """
    if not pack.key.endswith("/set"):
        return 0.0
    return sum(pack.expected_draws(sh) for sh in pack.sheets if sh.name == "theList")


def compile_deck(W: dict, set_code: str, name: str, notes: list) -> Fixed:
    key = f"{set_code.upper()}/{name}"
    if key in W.get("deck_dupes", ()):
        raise Quarantine("unresolved", f"deck {key}: name not unique in its set")
    dk = W["decks"].get(key)
    if dk is None:
        raise Quarantine("unresolved", f"deck {key} not in MTGJSON")
    entries = []
    for board in DECK_BOARDS_COUNTED:
        for e in dk.get(board) or []:
            if e["uuid"] not in W["cards"]:
                raise Quarantine("unresolved", f"deck {key}: card {e['uuid']} not in MTGJSON")
            entries.append((board, (e["uuid"], deck_entry_finish(e)), int(e.get("count", 1))))
    if dk.get("displayCommander"):
        notes.append(("display_commander", "the deck's display commander is counted as a card"))
    return Fixed(name, entries)


def compile_contents(W: dict, contents: dict, notes: list, depth: int = 0) -> Group:
    if depth >= MAX_DEPTH:
        raise Quarantine("unsupported", "contents nested too deep (cycle?)")
    items = []
    for kind, lst in (contents or {}).items():
        for it in lst:
            cnt = it.get("count", 1)
            if kind == "pack":
                key = f"{it['set'].upper()}/{it['code']}"
                items.append((cnt, f"pack {key}", compile_pack(W, key, notes)))
            elif kind == "sealed":
                p = W["sealed"].get(it.get("uuid"))
                if p is None:
                    raise Quarantine("unresolved", f"sealed product {it.get('name')} ({it.get('uuid')}) not in MTGJSON")
                items.append((cnt, p["name"], compile_contents(W, p.get("contents") or {}, notes, depth + 1)))
            elif kind == "deck":
                items.append((cnt, f"deck {it['name']}", compile_deck(W, it["set"], it["name"], notes)))
            elif kind == "card":
                if it.get("uuid") not in W["cards"]:
                    raise Quarantine("unresolved", f"card {it.get('name')} ({it.get('uuid')}) not in MTGJSON")
                items.append((cnt, f"card {it.get('name', it['uuid'])}",
                              Fixed(it.get("name", ""), [("card", (it["uuid"], card_item_finish(it)), 1)])))
            elif kind == "variable":
                for v in [it]:
                    cfgs = v.get("configs") or []
                    if not cfgs:
                        raise Quarantine("unsupported", "variable contents without configs")
                    ps = []
                    for cf in cfgs:
                        vc = cf.get("variable_config")
                        ps.append(vc[0]["chance"] / vc[0]["weight"] if vc else None)
                    if None in ps:
                        ps = [1 / len(cfgs)] * len(cfgs)
                        notes.append(("equal_chances", "one of several contents: assumed equal chances"))
                    if abs(sum(ps) - 1) > 1e-9:
                        raise Quarantine("invariant", f"variable chances sum to {sum(ps):.6f}, not 1")
                    opts = [(p, compile_contents(W, {k: x for k, x in cf.items() if k != "variable_config"},
                                                 notes, depth + 1)) for p, cf in zip(ps, cfgs)]
                    items.append((cnt, "one of several contents", Variable(opts)))
            elif kind == "other":
                notes.append(("other", "accessories and other non-card items are valued 0"))
            else:
                raise Quarantine("unsupported", f"unknown contents kind '{kind}'")
    return Group(items)


def compile_product(W: dict, sealed_uuid: str) -> tuple[Group, list]:
    p = W["sealed"].get(sealed_uuid)
    if p is None:
        raise Quarantine("unresolved", f"sealed product {sealed_uuid} not in MTGJSON")
    if p.get("subtype") in ONLINE_SUBTYPES:
        raise Quarantine("unsupported", "online redemption product")
    notes: list = []
    tree = compile_contents(W, p.get("contents") or {}, notes)
    seen, uniq = set(), []
    for n in notes:
        if n[0] not in seen:
            seen.add(n[0])
            uniq.append(n)
    return tree, uniq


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
