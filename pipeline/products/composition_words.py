"""Small text helpers and the plain-text rendering of a composition (DECISIONS 85)."""

from __future__ import annotations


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
