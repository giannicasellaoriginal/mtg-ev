"""Card prices of each market from that market's own file (DECISIONS 120); a card missing from it is unpriced.

- Cardmarket: the price guide row of the card's `mcmId`: normal = `trend`, foil = `trend-foil`, never above the
  30-day average sale `avg30` of that finish (roof, DECISIONS 127; no or zero avg30: no roof). Etched = `trend-foil`
  only when the card has no foil finish (an etched-only printing is its own Cardmarket product); else unpriced, as
  the row cannot tell foil from etched.
- TCGplayer: the tcgcsv row `marketPrice` of (`tcgplayerProductId`, "Normal") for normal; (`tcgplayerProductId`,
  "Foil") for foil, or (`tcgplayerAlternativeFoilProductId`, "Foil") when the card has one (its foil is that separate
  TCGplayer product, as MTGJSON maps it); (`tcgplayerEtchedProductId`, "Foil") for etched.
A finish is priced only when the card has it (MTGJSON `finishes`: nonfoil, foil, etched).
Floor (DECISIONS 125, wins over the roof): a price is never below the same row's cheapest current listing (Cardmarket `low` / `low-foil`,
TCGplayer `lowPrice`), no exceptions: `build` floors own prices, `floors` gives model.Pricer the listings to floor
another face's or a converted price. A listing with no price of any source makes no price.
Placeholder (DECISIONS 126): a Cardmarket listing at least PLACEHOLDER_SALES times both the 7-day and the 30-day
average sale of that finish is ignored by the floor (the trend stands, and a price converted from it is unfloored
there). Missing sale averages: the floor applies. TCGplayer has no sale fields.
"""

from __future__ import annotations

FINISH = {"normal": "nonfoil", "foil": "foil", "etched": "etched"}   # card key finish -> MTGJSON `finishes` entry
CM_SUFFIX = {"normal": "", "foil": "-foil", "etched": "-foil"}       # guide field suffix of a finish
TCG_FIELDS = ("marketPrice", "lowPrice")                              # price, cheapest listing (floor, 125)
ROOF_FIELD = "avg30"   # Cardmarket sale average a card price may not exceed (127)
PLACEHOLDER_SALES = 10.0   # a Cardmarket listing >= this many times both recent sale averages: a placeholder (126)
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


def _fields(cards: dict, guide_rows: dict, tcg_rows: dict):
    """-> (uuid, market, finish, price (roofed) or None, cheapest listing or None) of every finish a card has."""
    for uuid, c in cards.items():
        for finish, name in FINISH.items():
            if name not in (c.get("finishes") or []):
                continue
            sfx = CM_SUFFIX[finish]
            for market, r, (price, low) in (("cardmarket", cm_row(c, finish, guide_rows), ("trend" + sfx, "low" + sfx)),
                                            ("tcgplayer", tcg_row(c, finish, tcg_rows), TCG_FIELDS)):
                p, lo = (r or {}).get(price), (r or {}).get(low)
                if market == "cardmarket":
                    if lo and placeholder(lo, *(r.get(f + sfx) for f in ("avg7", "avg30"))):
                        lo = None
                    if p and (roof := r.get(ROOF_FIELD + sfx)) and roof > 0:
                        p = min(p, roof)
                yield uuid, market, finish, (p if p and p > 0 else None), (lo if lo and lo > 0 else None)


def placeholder(low: float, *sales) -> bool:
    """DECISIONS 126: the listing is >= PLACEHOLDER_SALES x every sale average, and all of them are known."""
    return all(x and x > 0 and low >= PLACEHOLDER_SALES * x for x in sales)


def build(cards: dict, guide_rows: dict, tcg_rows: dict) -> dict:
    """-> {uuid: {market: {finish: price}}}: positive prices only, each from its market's own row: roofed (127), floored (125)."""
    out: dict = {}
    for uuid, market, finish, p, low in _fields(cards, guide_rows, tcg_rows):
        if p:
            out.setdefault(uuid, {}).setdefault(market, {})[finish] = float(max(p, low or 0))
    return out


def floors(cards: dict, guide_rows: dict, tcg_rows: dict) -> dict:
    """-> {uuid: {market: {finish: cheapest current listing}}} (DECISIONS 125)."""
    out: dict = {}
    for uuid, market, finish, _, low in _fields(cards, guide_rows, tcg_rows):
        if low:
            out.setdefault(uuid, {}).setdefault(market, {})[finish] = float(low)
    return out
