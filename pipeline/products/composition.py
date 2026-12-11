"""Pack composition in plain English, generated from the compiled tree only (DECISIONS 85).

Nothing here is written per product: every sentence is built from what the engine knows (configuration weights,
sheet draws, the finishes and rarities of the sheet's cards, set codes, the `contents` tree). A word is used only when
the data proves it (rarity from the cards' rarity, "foil" from the sheet's finish, "from <set>" from the cards' set
code, "basic land" when every card of the sheet has supertype Basic and type Land, DECISIONS 87). Sheet names are
never turned into claims (no "showcase"): they are listed as `sheets` for whoever wants to look. A slot with cards of
another set gives their share by draw weight ("1 in 32 of these from Kaladesh Inventions"). Unknown or irregular
shapes say less, never guess.

Shape (all numbers are model output, rounded to 6 decimals):

    pack:       {"cards": 15, "items": [item], "foil": p?, "notes": [str]?}
    composite:  {"cards": 104.0, "parts": [part], "packs": {"SET/code": {"name","cards","items"}}?}

    item  {"text", "cards" | "avg", "sheets": [name], "odds": [{"text","p"}]?,
           "rarity": {rarity: per_pack}?}
          `cards` = a whole number of cards in every pack; `avg` = a varying number (expected value).
          `odds` = the alternative mixes of a slot, each with its probability (sum 1).
          `rarity` = expected cards of each rarity per pack from this slot (sum = cards), only if it mixes rarities.
    part  {"count", "text", "cards" (per unit), "pack": key?, "odds": [{"text","p"}]?, "parts": [part]?}
"""

from __future__ import annotations

import json
from collections import defaultdict
from itertools import combinations

import numpy as np

from .model import Fixed, Group, Pack, Variable, linear_rows

MAX_VARYING = 14          # subset search over sheets whose draw count varies between configs
MAX_CONFIGS_LISTED = 16   # above this many pack configurations: summarise ("one of 121 decks")
MAX_SIZE = 1500           # bytes of JSON; over it the composition is dropped rather than truncated
RARITY_ORDER = ("common", "uncommon", "rare", "mythic")


def r6(x: float) -> float:
    return round(float(x), 6)


def num(x: float) -> str:
    """15 -> '15', 14.0000001 -> '14', 2.5 -> '2.5'."""
    x = round(float(x), 2)
    return str(int(x)) if x == int(x) else f"{x:g}"


def odds_phrase(p: float) -> str:
    """0.125 -> '1 in 8', 0.8 -> '80%', 0.0625 -> '1 in 16' (for readers and tests; the data carries p)."""
    if 0 < p <= 0.5:
        n = 1 / p
        if abs(n - round(n)) < 0.05 or n >= 10:
            return f"1 in {round(n)}"
        return f"1 in {n:.1f}"
    pct = p * 100
    return f"{pct:.0f}%" if pct >= 10 else f"{pct:.1f}%"


def strip_set(label: str, names: list) -> str:
    for n in names:
        if n and n in label:
            return label.replace(n, " ", 1).strip().replace("  ", " ")
    return label


def cards_word(n: float) -> str:
    return "card" if round(n, 6) == 1 else "cards"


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


# --- parts of composite products -----------------------------------------------------------------------------------
def _expected_cards(node) -> float:
    return float(sum(r[3] for r in linear_rows(node)))


def _only_pack(node) -> Pack | None:
    """A sealed product that is exactly one pack."""
    while isinstance(node, Group) and len(node.items) == 1 and node.items[0][0] == 1:
        node = node.items[0][2]
    return node if isinstance(node, Pack) else None


def _is_random(pack: Pack) -> bool:
    return len(pack.config_probs) > 1 or any(not s.fixed for s in pack.sheets)


def describe_items(W: dict, items: list, names: list, packs: dict, depth: int = 0) -> list:
    parts = []
    for cnt, label, node in items:
        parts.append(describe_part(W, cnt, label, node, names, packs, depth))
    return parts


def describe_part(W: dict, cnt: int, label: str, node, names: list, packs: dict, depth: int) -> dict:
    unit = _expected_cards(node)
    part: dict = {"count": cnt, "cards": r6(unit)}
    plural = f"{cnt} x " if cnt != 1 else ""
    if isinstance(node, Fixed) and label.startswith("deck "):
        n = sum(c for _, _, c in node.entries)
        boards = {slot for slot, _, _ in node.entries}
        extra = " (includes its display commander)" if "displayCommander" in boards else ""
        name = strip_set(label[5:], names)
        art = "an" if str(n).startswith(("8", "11", "18")) else "a"
        part["text"] = f"{art if cnt == 1 else num(cnt)} {n}-card deck{'s' if cnt != 1 else ''}: {name}{extra}"
        part["cards"] = n
        return part
    if isinstance(node, Fixed):
        slot, key, _ = node.entries[0]
        card = W["cards"].get(key[0], {}).get("name") or label[5:]
        fin = {"foil": "foil ", "etched": "etched foil "}.get(key[1], "")
        part["text"] = f"{'a' if cnt == 1 else num(cnt)} {fin}card: {card}" if slot == "card" else \
            f"{num(cnt)} x {label}"
        return part
    pk = _only_pack(node)
    if pk is not None:
        names = names + [(W["sets"].get(pk.key.split("/", 1)[0]) or {}).get("name")]
        short = strip_set(pk.name if label.startswith("pack ") else label, names)   # a bare pack: its MTGJSON name
        random_ = _is_random(pk)
        per = num(unit)
        unit_txt = f"{per} {cards_word(unit)}" + (" on average" if abs(unit - round(unit)) > 1e-9 else "")
        if cnt == 1:
            part["text"] = f"1 {'random ' if random_ else ''}{short} ({unit_txt})"
        else:
            part["text"] = f"{num(cnt)} x {short} ({unit_txt} each)"
        part["pack"] = pk.key
        if pk.key not in packs:
            pc = pack_composition(W, pk)
            if pc is not None:
                packs[pk.key] = {"name": pk.name, "cards": pc["cards"], "items": pc["items"],
                                 **({"foil": pc["foil"]} if "foil" in pc else {})}
        return part
    if isinstance(node, Variable):
        part["text"] = f"{'one' if cnt == 1 else num(cnt)} of several possible contents"
        odds = [{"text": _brief(W, n_, names), "p": r6(p)} for p, n_ in node.options]
        if len({o["text"] for o in odds}) == 1 and len({o["p"] for o in odds}) == 1:   # all alike: one line, not N
            part["text"] = (f"{'one' if cnt == 1 else num(cnt)} of {len(odds)} possible contents, each equally "
                            f"likely ({odds[0]['text']} each)")
            return part
        part["odds"] = odds
        return part
    if isinstance(node, Group) and depth < 2:
        short = strip_set(label, names)
        part["text"] = f"{plural}{short}, containing:"
        part["parts"] = describe_items(W, node.items, names, packs, depth + 1)
        return part
    part["text"] = f"{plural}{strip_set(label, names)}"
    return part


def _brief(W: dict, node, names: list) -> str:
    n = _expected_cards(node)
    pk = _only_pack(node)
    if pk is not None:
        return f"a {strip_set(pk.name, names)}"
    return f"{num(n)} {cards_word(n)}"


def render(comp: dict) -> list:
    """Plain-text lines of a composition (reference rendering for tests and reports; the site may lay it out itself)."""
    lines = []

    def item_lines(items, ind):
        for it in items:
            lines.append(f"{ind}- {it['text']}")
            for o in it.get("odds", []):
                lines.append(f"{ind}    {odds_phrase(o['p'])}: {o['text']}")
            if "rarity" in it:
                lines.append(f"{ind}    rarity: " + ", ".join(
                    f"{r} {num(v)}/pack" if v >= 1 else f"{r} {odds_phrase(v)} packs" for r, v in it["rarity"].items()))

    if "items" in comp:
        lines.append(f"{num(comp['cards'])} cards per pack")
        item_lines(comp["items"], "")
        if "foil" in comp:
            lines.append(f"at least one foil card: {odds_phrase(comp['foil'])} packs")
        lines += comp.get("notes", [])
    else:
        def part_lines(parts, ind):
            for p in parts:
                lines.append(f"{ind}- {p['text']}")
                for o in p.get("odds", []):
                    lines.append(f"{ind}    {odds_phrase(o['p'])}: {o['text']}")
                part_lines(p.get("parts", []), ind + "    ")
        lines.append(f"{num(comp['cards'])} {cards_word(comp['cards'])} in total")
        part_lines(comp["parts"], "")
        for k, pk in comp.get("packs", {}).items():
            lines.append(f"{pk['name']} ({num(pk['cards'])} {cards_word(pk['cards'])}):")
            item_lines(pk["items"], "  ")
            if "foil" in pk:
                lines.append(f"  at least one foil card: {odds_phrase(pk['foil'])} packs")
    return lines


def composition(W: dict, tree: Group, kind: str, expected: float, set_names: list) -> dict | None:
    """The product's `composition` field, or None when nothing sensible can be said."""
    if kind == "pack":
        pc = pack_composition(W, tree.items[0][2])
    else:
        packs: dict = {}
        parts = describe_items(W, tree.items, set_names, packs)
        pc = {"cards": r6(expected), "parts": parts}
        if packs and len(packs) <= 2:
            pc["packs"] = packs
        # too big: say less, step by step (slots of the packs, then nested parts, then the tail of the part list)
        if _size(pc) > MAX_SIZE:
            pc.pop("packs", None)
        if _size(pc) > MAX_SIZE:
            for p in parts:
                if "parts" in p:
                    p["text"] = p["text"].replace(", containing:", f" ({len(p.pop('parts'))} items)")
        if _size(pc) > MAX_SIZE and len(parts) > 6:
            rest = parts[5:]
            more = {"count": 1, "cards": r6(sum(p["count"] * p["cards"] for p in rest)),
                    "text": f"{len(rest)} more kinds of contents"}
            pc["parts"] = parts[:5] + [more]
    return pc


def _size(c: dict) -> int:
    return len(json.dumps(c, separators=(",", ":")).encode())
