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

from .composition_packs import pack_composition
from .composition_words import cards_word, num, r6, strip_set
from .model import Fixed, Group, Pack, Variable, linear_rows

MAX_SIZE = 1500           # bytes of JSON; over it the composition is dropped rather than truncated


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
