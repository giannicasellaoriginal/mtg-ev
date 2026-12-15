"""Collector's note on old single booster packs (DECISIONS 129): by the set's release date, a pack may have been read
through its wrapper or left over from a mapped box. Collectors' reports, not a statement by Wizards; nothing numeric
changes. Dates and sentences are defined here once and published in rules.json."""

from __future__ import annotations

READABLE_BEFORE = "1995-04-01"    # packs released before this date: era "readable_wrapper"
MAPPED_THROUGH = "2013-12-31"     # from READABLE_BEFORE through this date: era "mapped_boxes"; later: none
NOT_FROM_BOXES = ("promotional",)   # subtypes never sold in booster boxes (promo lands, samplers, demo packs): no note
NOTES = {
    "readable_wrapper": "Collectors report that packs from this period can sometimes be read through the wrapper with "
                        "a strong light, so a loose pack may have been checked before sale.",
    "mapped_boxes": "Collectors report that boxes from this period could be mapped (opening some packs told which "
                    "others held the good cards), so a loose pack may be one left over from a mapped box.",
}


def era(category: str | None, subtype: str | None, released: str | None) -> str | None:
    """The era code of a single booster pack released on `released` (YYYY-MM-DD), else None."""
    if category != "booster_pack" or subtype in NOT_FROM_BOXES or not released:
        return None
    if released < READABLE_BEFORE:
        return "readable_wrapper"
    return "mapped_boxes" if released <= MAPPED_THROUGH else None
