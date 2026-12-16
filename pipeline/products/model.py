"""Product models: compiles a product's MTGJSON contents into a tree of nodes (nodes.py), priced by pricer.py.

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

import numpy as np

from .nodes import Fixed, Group, Pack, Quarantine, SheetModel, Variable, has_random, linear_rows, tree_value  # noqa: F401
from .pricer import CURRENCY, MARKETS, OTHER, Pricer  # noqa: F401

MAX_DEPTH = 20
DECK_BOARDS_COUNTED = ("commander", "displayCommander", "mainBoard", "sideBoard", "planes", "schemes",
                       "tokens")   # rule 71; tokens are cards like any other (DECISIONS 115)
UNPRICED = ("converted", "missing")   # price sources that count as unpriced; "token" = a token with no price: 0, not unpriced
ONLINE_SUBTYPES = {"mtgo_redemption"}
DIGITAL_BOOSTERS = ("arena", "mtgo")   # rule 73: booster types no sold product uses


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


# False reproduces the v0.5 rule (k x weight / total weight), which Quinn's golden.json still uses (DECISIONS 80)
SUCCESSIVE_EXACT = True


def _compile_sheet(W: dict, key: str, b: dict, s: str, cfgs: list, notes: list) -> SheetModel:
    cards = W["cards"]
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
    return SheetModel(s, foil, keys, np.array(list(entries.values()), dtype=float), fixed, allow,
                      bool(sh.get("balanceColors")), n_by)


def _set_successive_copies(key: str, pk: Pack, s: SheetModel) -> None:
    """invariants (DECISIONS 80): every inclusion probability in [0, 1], k per draw of k cards; then the expected copies."""
    for k in sorted({int(x) for x in s.n_by_config if x > 0}):
        pi = s.inclusion(k)
        if pi.min() < -1e-12 or pi.max() > 1 + 1e-12 or abs(pi.sum() - k) > 1e-9 * k:
            raise Quarantine("invariant", f"{key}/{s.name}: inclusion probabilities for {k} draws out of "
                                          f"[0, 1] or sum {pi.sum():.12g} != {k}")
    s.copies = pk.expected_copies(s)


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
    sheets = [_compile_sheet(W, key, b, s, cfgs, notes) for s in used]
    probs = np.array([c["weight"] for c in cfgs], dtype=float) / tw
    pk = Pack(key, b.get("name") or key, probs, sheets)
    if any(s.balance for s in sheets):
        notes.append(("balance_colors", "real packs spread their commons over the colours and our model doesn't: the average hardly changes"))
    if any(s.allow_dup for s in sheets):
        notes.append(("allow_duplicates", "some slots can hold the same card more than once"))
    for s in sheets:
        if s.successive and SUCCESSIVE_EXACT:
            _set_successive_copies(key, pk, s)
    if any(s.copies is not None for s in sheets):
        notes.append(("successive_draws", "some slots hold several different cards, some likelier than others: each card's "
                                          "chance is computed exactly, with no card twice in the slot"))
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
                        notes.append(("equal_chances", "one of several possible contents: we assume each is equally likely"))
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
