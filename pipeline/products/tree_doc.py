"""A compiled product tree as published data: the product file's `contents` and the set file's sheets and decks."""

from __future__ import annotations

from .model import Fixed, Group, Pack, Variable


def _key(k) -> str:
    return f"{k[0]}:{k[1]}"


def contents_doc(W: dict, node, ids: dict) -> dict | list:
    if isinstance(node, Group):
        return [{"count": c, "label": lab, "item": contents_doc(W, n, ids)} for c, lab, n in node.items]
    if isinstance(node, Variable):
        return {"one_of": [{"probability": round(p, 9), "contents": contents_doc(W, n, ids)} for p, n in node.options]}
    if isinstance(node, Pack):
        return {"pack": node.key, "name": node.name, "configs": len(node.config_probs),
                "sheet_columns": ["sheet", "foil", "cards", "expected_draws", "fixed", "allowDuplicates",
                                  "balanceColors"],
                "sheets": [[s.name, s.foil, len(s.keys), round(node.expected_draws(s), 9), s.fixed, s.allow_dup,
                            s.balance] for s in node.sheets]}
    if len(node.entries) == 1 and node.entries[0][0] == "card":
        return {"card": _key(node.entries[0][1])}
    return {"deck": node.label, "cards": sum(c for _, _, c in node.entries),
            "boards": sorted({slot for slot, _, _ in node.entries})}   # card list: sets/<set>.json "decks"


def structure(node, sheets: dict | None = None, decks: dict | None = None) -> tuple[dict, dict]:
    """Sheet and deck membership of a compiled tree: {"SET/code:sheet": [[key, weight]]}, {deck: [[slot, key, n]]}."""
    sheets = {} if sheets is None else sheets
    decks = {} if decks is None else decks
    if isinstance(node, Group):
        for _, label, n in node.items:
            if isinstance(n, Fixed) and label.startswith("deck "):
                decks[label[5:]] = [[slot, _key(k), c] for slot, k, c in n.entries]
            else:
                structure(n, sheets, decks)
    elif isinstance(node, Variable):
        for _, n in node.options:
            structure(n, sheets, decks)
    elif isinstance(node, Pack):
        for sh in node.sheets:
            sheets[f"{node.key}:{sh.name}"] = [[_key(k), int(w)] for k, w in zip(sh.keys, sh.weights)]
    return sheets, decks
