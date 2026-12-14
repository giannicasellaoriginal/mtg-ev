"""Composition of one pack: its slots, rarity mix and foil odds, from the compiled model (DECISIONS 85, 87)."""

from __future__ import annotations

from collections import defaultdict
from itertools import combinations

import numpy as np

from .composition_words import cards_word, num, odds_phrase, r6
from .model import Pack

MAX_VARYING = 14          # subset search over sheets whose draw count varies between configs
MAX_CONFIGS_LISTED = 16   # above this many pack configurations: summarise ("one of 121 decks")
RARITY_ORDER = ("common", "uncommon", "rare", "mythic")


# --- sheets -----------------------------------------------------------------------------------------------------
def _expected(pack: Pack, sh) -> np.ndarray:
    """Expected copies of each card of the sheet per pack (same numbers as `linear_rows`)."""
    if sh.copies is not None:
        return sh.copies
    return pack.expected_draws(sh) * sh.probs


def rarity_phrase(present: list) -> str:
    known = [r for r in RARITY_ORDER if r in present]
    other = sorted(r for r in present if r not in RARITY_ORDER)
    rs = known + other
    if not rs:
        return ""
    if len(rs) == 1:
        return rs[0]
    if known == list(RARITY_ORDER) and not other:
        return "of any rarity"
    return ", ".join(rs[:-1]) + " or " + rs[-1]


def sheet_facts(W: dict, pack: Pack, sh, own_sets: set) -> dict:
    """What the data proves about one sheet: rarity weights, finish words, other-set share."""
    cards = W["cards"]
    ec = _expected(pack, sh)
    by_rarity: dict = defaultdict(float)
    other: dict = defaultdict(float)
    basic = len(sh.keys) > 0
    for (u, _), e in zip(sh.keys, ec):
        c = cards.get(u) or {}
        by_rarity[c.get("rarity") or "unknown"] += float(e)
        basic = basic and bool(c.get("basicLand"))
        code = c.get("setCode")
        if code and code not in own_sets:
            other[code] += float(e)
    finishes = {k[1] for k in sh.keys}
    total = float(ec.sum())
    return {"by_rarity": dict(by_rarity), "other": dict(other), "total": total, "finishes": finishes,
            "basic_land": basic}


def finish_words(finishes: set) -> str:
    if finishes <= {"normal"}:
        return ""
    if finishes == {"etched"}:
        return "etched foil"
    if finishes == {"foil"}:
        return "foil"
    if "normal" not in finishes:
        return "foil or etched foil"
    return ""   # a mix of foil and non-foil copies: say nothing


def descriptor(W: dict, pack: Pack, sh, own_sets: set, n: float) -> str:
    """'3 uncommon cards', '1 foil rare or mythic card from The List', '20 fixed cards (always the same)'."""
    f = sheet_facts(W, pack, sh, own_sets)
    rs = [r for r, v in f["by_rarity"].items() if v > 0 and r != "unknown"]
    parts = [num(n)]
    fw = finish_words(f["finishes"])
    if fw:
        parts.append(fw)
    if sh.fixed:
        parts.append(f"fixed {cards_word(n)} (always the same)" if not rs else f"fixed {cards_word(n)}")
        return " ".join(parts)
    if f["basic_land"]:   # every card of the sheet is a basic land (supertype Basic, type Land): say so, not "common"
        parts.append("basic land" if round(n, 6) == 1 else "basic lands")
    else:
        rp = rarity_phrase(rs)
        parts.append((rp + " " if rp and rp != "of any rarity" else "") + cards_word(n))
        if rp == "of any rarity":
            parts.append("of any rarity")
    out = " ".join(parts)
    if f["other"]:
        names = [(W["sets"].get(c) or {}).get("name") or c for c, _ in sorted(f["other"].items(), key=lambda x: -x[1])]
        share = sum(f["other"].values()) / f["total"] if f["total"] else 0
        listed = " and ".join(names[:2]) if len(names) <= 2 else f"{len(names)} other sets"
        # the share of this slot's cards that come from the other set(s), by expected copies (draw weights)
        out += f" from {listed}" if share > 1 - 1e-9 else f" ({odds_phrase(share)} of these from {listed})"
    return out


# --- slots: sheets that share a slot --------------------------------------------------------------------------------
def slot_groups(pack: Pack) -> list | None:
    """Partition the pack's sheets into slots: a sheet whose draw count is the same in every configuration is its own
    slot; sheets that trade places between configurations (the foil replaces a common) form the smallest groups
    whose combined draw count is constant. None if the structure is irregular (say less)."""
    sheets = pack.sheets
    consts = [i for i, s in enumerate(sheets) if np.all(s.n_by_config == s.n_by_config[0])]
    varying = [i for i in range(len(sheets)) if i not in consts]
    groups = [[i] for i in consts]
    if len(varying) > MAX_VARYING:
        return None
    rest = list(varying)
    while rest:
        first, others = rest[0], rest[1:]
        found = None
        for size in range(1, len(others) + 1):
            for combo in combinations(others, size):
                tot = sheets[first].n_by_config + sum(sheets[j].n_by_config for j in combo)
                if np.all(tot == tot[0]):
                    found = [first, *combo]
                    break
            if found:
                break
        if found is None:
            groups.append([first])          # not a fixed-size slot: described by its own odds
            rest = others
        else:
            groups.append(found)
            rest = [i for i in rest if i not in found]
    return groups


def group_item(W: dict, pack: Pack, idx: list, own_sets: set) -> dict:
    sheets = sorted((pack.sheets[i] for i in idx), key=lambda s: (-float(s.n_by_config.max()), s.name))
    tot = sum(s.n_by_config for s in sheets)
    constant = bool(np.all(tot == tot[0]))
    patterns: dict = defaultdict(float)
    for c, p in enumerate(pack.config_probs):
        patterns[tuple(int(s.n_by_config[c]) for s in sheets)] += float(p)
    ed = sum(pack.expected_draws(s) for s in sheets)
    item: dict = {}
    if len(sheets) == 1 and constant:
        n = int(tot[0])
        item["text"] = descriptor(W, pack, sheets[0], own_sets, n)
        item["cards"] = n
        if "rarity" not in item_mix(W, pack, sheets, own_sets):
            item["_one"] = descriptor(W, pack, sheets[0], own_sets, 1)
    elif len(sheets) == 1:
        s = sheets[0]
        # a sheet drawn only in some packs: its own odds
        pats = sorted(patterns.items(), key=lambda x: -x[1])
        item["text"] = descriptor(W, pack, s, own_sets, max(1, int(s.n_by_config.max()))) + " in some packs"
        item["avg"] = r6(ed)
        item["odds"] = [{"text": (descriptor(W, pack, s, own_sets, n[0]) if n[0] else "none"), "p": r6(p)}
                        for n, p in pats]
    else:
        k = int(tot[0]) if constant else None
        item["text"] = (f"{num(k)} {cards_word(k)}, one of these mixes" if constant else
                        f"{num(ed)} cards on average, one of these mixes")
        item["cards" if constant else "avg"] = k if constant else r6(ed)
        odds = []
        for pat, p in sorted(patterns.items(), key=lambda x: -x[1]):
            bits = [descriptor(W, pack, s, own_sets, n) for s, n in zip(sheets, pat) if n > 0]
            odds.append({"text": " + ".join(bits) if bits else "none", "p": r6(p)})
        item["odds"] = odds
    item["sheets"] = [s.name for s in sheets]
    if len(sheets) == 1 or item.get("cards") == 1:   # a mix over several sheets of many cards says little
        item.update(item_mix(W, pack, sheets, own_sets))
    item["_pool"] = sum(len(s.keys) for s in sheets)
    return item


def item_mix(W: dict, pack: Pack, sheets: list, own_sets: set) -> dict:
    """{"rarity": {rarity: expected cards per pack}} for a slot that mixes rarities (sums to the slot's cards)."""
    mix: dict = defaultdict(float)
    for s in sheets:
        for r, v in sheet_facts(W, pack, s, own_sets)["by_rarity"].items():
            mix[r] += v
    if len([r for r, v in mix.items() if v > 1e-12]) > 1 and "unknown" not in mix:
        rs = [r for r in RARITY_ORDER if r in mix] + sorted(r for r in mix if r not in RARITY_ORDER)
        return {"rarity": {r: r6(mix[r]) for r in rs if mix[r] > 1e-12}}
    return {}


def foil_odds(pack: Pack) -> float:
    """Chance that a pack holds at least one foil or etched card."""
    has = np.zeros(len(pack.config_probs), dtype=bool)
    for s in pack.sheets:
        if any(k[1] != "normal" for k in s.keys):
            has |= s.n_by_config > 0
    return float(pack.config_probs[has].sum())


def pack_composition(W: dict, pack: Pack) -> dict | None:
    cfgs = len(pack.config_probs)
    exp = sum(pack.expected_draws(s) for s in pack.sheets)
    own = {pack.key.split("/", 1)[0]}   # not sourceSetCodes: for MKM play it lists The List and Special Guests
    out: dict = {"cards": r6(exp)}
    if cfgs > MAX_CONFIGS_LISTED:
        # Jumpstart-like: every configuration is its own pre-set pack
        per = {round(float(sum(s.n_by_config[c] for s in pack.sheets)), 9) for c in range(cfgs)}
        equal = bool(np.all(pack.config_probs == pack.config_probs[0]))
        if len(per) == 1:
            k = int(per.pop())
            out["items"] = [{"text": f"one of {cfgs} set packs of {k} cards" + (", each equally likely" if equal else ""),
                             "cards": k, "sheets": []}]
        else:
            out["items"] = [{"text": f"one of {cfgs} different packs", "avg": r6(exp), "sheets": []}]
        return out
    groups = slot_groups(pack)
    if groups is None:
        out["items"] = [{"text": f"{num(exp)} cards on average (the slots vary too much to list)", "avg": r6(exp),
                         "sheets": []}]
        return out
    items = [group_item(W, pack, g, own) for g in groups]
    # one line for slots with identical words (e.g. two foil-common sheets drawn alike)
    merged: dict = {}
    for it in items:
        one = it.get("_one")
        if one and one.endswith(" card"):
            if one in merged:
                m = merged[one]
                m["cards"] += it["cards"]
                m["sheets"] += it["sheets"]
                m["text"] = f"{m['cards']} {one[2:]}s"
                continue
            merged[one] = it
        else:
            merged[id(it)] = it
    items = list(merged.values())
    seen = defaultdict(int)
    for it in items:
        seen[it["text"]] += 1
    for it in items:   # two slots with the same words: tell them apart by the size of their card pool
        if seen[it["text"]] > 1 and it.get("sheets"):
            it["text"] += f" (from a pool of {it['_pool']})"
        it.pop("_one", None)
        it.pop("_pool", None)
    # biggest slots first
    items.sort(key=lambda it: (-(it.get("cards") or it.get("avg") or 0), it["text"]))
    out["items"] = items
    fo = foil_odds(pack)
    if 1e-9 < fo < 1 - 1e-9:
        out["foil"] = r6(fo)
    # colour balancing is stated once, in the product's notes (`balance_colors`, model.py), not here (DECISIONS 87)
    return out
