"""Product groups for the site's list filters (DECISIONS 117): one rule from MTGJSON fields, labels in rules.json."""

from __future__ import annotations

MAIN_CATEGORIES = ("booster_pack", "booster_box")
MAIN_SUBTYPES = ("play", "draft", "set", "collector", "default")
MAIN_SET_TYPES = ("expansion", "core", "masters", "draft_innovation")
SECRET_LAIR_SUBTYPES = ("secret_lair", "secret_lair_bundle")
LABELS = {"main": "Main boosters", "secret_lair": "Secret Lair"}


def groups_of(doc: dict) -> list[str]:
    """The groups of a product document (category, subtype, `set.type`), in LABELS order."""
    sub = doc.get("subtype")
    out = []
    if (doc.get("category") in MAIN_CATEGORIES and sub in MAIN_SUBTYPES
            and (doc.get("set") or {}).get("type") in MAIN_SET_TYPES):
        out.append("main")
    if sub in SECRET_LAIR_SUBTYPES:
        out.append("secret_lair")
    return out
