"""Card prices of each market from that market's own file (DECISIONS 120); a card missing from it is unpriced.

- Cardmarket: the price guide row of the card's `mcmId`: normal = `trend`, foil = `trend-foil`. Etched = `trend-foil`
  only when the card has no foil finish (an etched-only printing is its own Cardmarket product); else unpriced, as
  the row cannot tell foil from etched.
- TCGplayer: the tcgcsv row `marketPrice` of (`tcgplayerProductId`, "Normal") for normal; (`tcgplayerProductId`,
  "Foil") for foil, or (`tcgplayerAlternativeFoilProductId`, "Foil") when the card has one (its foil is that separate
  TCGplayer product, as MTGJSON maps it); (`tcgplayerEtchedProductId`, "Foil") for etched.
A finish is priced only when the card has it (MTGJSON `finishes`: nonfoil, foil, etched).
Floor (DECISIONS 125): a price is never below the same row's cheapest current listing (Cardmarket `low` / `low-foil`,
TCGplayer `lowPrice`), no exceptions; as for sealed prices (124), a row with a listing and no price stays unpriced.
"""

from __future__ import annotations

FINISH = {"normal": "nonfoil", "foil": "foil", "etched": "etched"}   # card key finish -> MTGJSON `finishes` entry
CM_SUFFIX = {"normal": "", "foil": "-foil", "etched": "-foil"}       # guide field suffix of a finish
TCG_FIELDS = ("marketPrice", "lowPrice")                              # price, cheapest listing (floor, 125)
TCG_IDS = {"normal": ("tcgplayerProductId",), "foil": ("tcgplayerAlternativeFoilProductId", "tcgplayerProductId"),
           "etched": ("tcgplayerEtchedProductId",)}                  # first id the card has
TCG_SUBTYPE = {"normal": "Normal", "foil": "Foil", "etched": "Foil"}


def cm_row(card: dict, finish: str, guide_rows: dict) -> dict | None:
    """The guide row behind this card and finish, or None (no mcmId, no row, or an etched finish next to a foil)."""
    mcm = (card.get("identifiers") or {}).get("mcmId")
    if not mcm or (finish == "etched" and "foil" in (card.get("finishes") or [])):
        return None
    return guide_rows.get(int(mcm))


def tcg_id(card: dict, finish: str) -> str | None:
    """The TCGplayer product of this card and finish (prices, signals and links), or None."""
    ids = card.get("identifiers") or {}
    return next((ids[k] for k in TCG_IDS[finish] if ids.get(k)), None)


def tcg_row(card: dict, finish: str, tcg_rows: dict) -> dict | None:
    """The tcgcsv row behind this card and finish, or None."""
    tid = tcg_id(card, finish)
    return tcg_rows.get((int(tid), TCG_SUBTYPE[finish])) if tid else None


def build(cards: dict, guide_rows: dict, tcg_rows: dict) -> dict:
    """-> {uuid: {market: {finish: price}}}: positive prices only, each from its market's own row."""
    out: dict = {}
    for uuid, c in cards.items():
        row: dict = {}
        for finish, name in FINISH.items():
            if name not in (c.get("finishes") or []):
                continue
            g = cm_row(c, finish, guide_rows)
            t = tcg_row(c, finish, tcg_rows)
            sfx = CM_SUFFIX[finish]
            cm = ("trend" + sfx, "low" + sfx)
            for market, r, (price, low) in (("cardmarket", g, cm), ("tcgplayer", t, TCG_FIELDS)):
                p = (r or {}).get(price)
                if p and p > 0:
                    row.setdefault(market, {})[finish] = float(max(p, r.get(low) or 0))
        if row:
            out[uuid] = row
    return out
