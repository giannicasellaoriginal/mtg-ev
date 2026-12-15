"""Card prices from each market's own file, written from the rulings (DECISIONS 113, 120, 125-127), not the engine.

`load(cache, cards, rate)` reads the raw Cardmarket guide and tcgcsv files and returns a `Prices`:
own[uuid][market][finish], floor[uuid][market][finish] (cheapest listing that counts), borrowed = own TCGplayer
prices that rule 113 replaced by Cardmarket's, dates[market]. `reference.Pricer` does faces, conversion and floors.
"""
import glob
import json
import os
from dataclasses import dataclass, field

FINISH = {"nonfoil": "normal", "foil": "foil", "etched": "etched"}
PLACEHOLDER = 10            # 126: listing >= this many times both avg7 and avg30
FAR_LOW, FAR_MID = 3, 2     # 113: price above both multiples of the cheapest / median listing
MIN_MOVE = 0.25             # 113: USD


@dataclass
class Prices:
    own: dict = field(default_factory=dict)
    floor: dict = field(default_factory=dict)
    borrowed: set = field(default_factory=set)
    rows: dict = field(default_factory=dict)      # (uuid, market, finish) -> raw row fields, to explain a price
    dates: dict = field(default_factory=dict)


def pos(x):
    return x if x is not None and x > 0 else None


def is_placeholder(low, avg7, avg30):
    return bool(low and avg7 and avg30) and low >= PLACEHOLDER * avg7 and low >= PLACEHOLDER * avg30


def cardmarket_price(trend, avg30, avg7, low):
    """(price, floor): max(min(trend, avg30), low); a placeholder listing gives no floor; no trend, no price."""
    trend, avg30, avg7, low = pos(trend), pos(avg30), pos(avg7), pos(low)
    floor = None if is_placeholder(low, avg7, avg30) else low
    if trend is None:
        return None, floor
    return max(min(trend, avg30 or trend), floor or 0), floor


def tcgplayer_price(market, low, mid, cm_usd):
    """(price, borrowed): market price raised to the listing, or rule 113's replacement. cm_usd = Cardmarket's price
    converted, or None."""
    market, low, mid = pos(market), pos(low), pos(mid)
    if market is None:
        return None, False
    if low and mid and market > FAR_LOW * low and market > FAR_MID * mid:
        use_cm = cm_usd is not None and low <= cm_usd       # not lower: both markets agree, the price stands
        new = cm_usd if use_cm else low
        if market - new >= MIN_MOVE - 1e-9:
            return new, use_cm
    return max(market, low or 0), False


def card_prices(cards, guide, tcg, rate):
    """guide: {idProduct: row}; tcg: {(productId, subType): row}; a market without a stated date is passed empty."""
    P = Prices()

    def put(table, uuid, market, finish, value):
        if value is not None:
            table.setdefault(uuid, {}).setdefault(market, {})[finish] = value

    finishes = {u: [FINISH[f] for f in c.get("finishes", []) if f in FINISH] for u, c in cards.items()}
    for u, c in cards.items():
        g = guide.get(int(c["identifiers"].get("mcmId") or 0))
        for fin in finishes[u] if g else ():
            if fin == "etched" and "foil" in finishes[u]:
                continue                          # 120: the guide's one foil price is the foil's
            s = "" if fin == "normal" else "-foil"
            raw = {k: g.get(k + s) for k in ("trend", "avg30", "avg7", "low")}
            price, floor = cardmarket_price(**raw)
            P.rows[u, "cardmarket", fin] = raw
            put(P.own, u, "cardmarket", fin, price)
            put(P.floor, u, "cardmarket", fin, floor)
    for u, c in cards.items():
        ids = c["identifiers"]
        main = ids.get("tcgplayerProductId")
        product = {"normal": (main, "Normal"), "foil": (ids.get("tcgplayerAlternativeFoilProductId") or main, "Foil"),
                   "etched": (ids.get("tcgplayerEtchedProductId"), "Foil")}
        for fin in finishes[u]:
            pid, sub = product[fin]
            r = tcg.get((int(pid or 0), sub))
            if not r:
                continue
            cm = next((p for f in [u] + c.get("otherFaceIds", [])
                       if (p := P.own.get(f, {}).get("cardmarket", {}).get(fin)) is not None), None)
            raw = {"market": r["marketPrice"], "low": r["lowPrice"], "mid": r["midPrice"]}
            price, borrowed = tcgplayer_price(**raw, cm_usd=None if cm is None else round(cm * rate, 2))
            P.rows[u, "tcgplayer", fin] = raw
            put(P.own, u, "tcgplayer", fin, price)
            put(P.floor, u, "tcgplayer", fin, pos(r["lowPrice"]))
            if borrowed:
                P.borrowed.add((u, "tcgplayer", fin))
    return P


def load(cache, cards, rate):
    with open(os.path.join(cache, "cm_price_guide_1.json"), encoding="utf-8") as f:
        g = json.load(f)
    with open(os.path.join(cache, "tcgcsv_last_updated.txt"), encoding="utf-8") as f:
        dates = {"cardmarket": (g.get("createdAt") or "")[:10] or None, "tcgplayer": f.read().strip()[:10] or None}
    guide = {r["idProduct"]: r for r in g["priceGuides"]} if dates["cardmarket"] else {}
    tcg = {}
    for path in glob.glob(os.path.join(cache, "tcgcsv_*_prices.json")) if dates["tcgplayer"] else ():
        with open(path, encoding="utf-8") as f:
            tcg.update({(r["productId"], r["subTypeName"]): r for r in json.load(f)["results"]})
    P = card_prices(cards, guide, tcg, rate)
    P.dates = dates
    return P
