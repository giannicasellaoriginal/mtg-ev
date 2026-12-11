"""Card prices that disagree with their own market (DECISIONS 113, generalizing 109) are replaced before any product
is valued.

Next to the card price we use, each market gives two signals of its own for the same card and finish:
- Cardmarket: the price guide row of the card's `mcmId` (`-foil` fields for foil; etched is never judged: its rows
  cannot be told apart). Price = `trend`; `low` = cheapest current offer; `ref` = `avg30`, the 30-day average sale.
- TCGplayer: the tcgcsv row of the card's `tcgplayerProductId` (etched: `tcgplayerEtchedProductId`), subType Normal
  or Foil. Price = `marketPrice`; `low` = `lowPrice`, cheapest listing; `ref` = `midPrice`, the median listing.
The row must be the one behind our price (equal within SAME_PRICE: same day), else no verdict.

An outlier lies more than AWAY_FROM_LOW x low AND more than AWAY_FROM_REF x ref away from them: `above` (a sale
spike, recent or old) or `below` (a collapse). Replacement, which must move the price toward its signals:
- the other market's price for the card and finish, converted at the ECB rate (model.Pricer's `converted`), when it
  has one and it is not itself an outlier; if it sides with our price (not lower for `above`, not higher for
  `below`), the price stands;
- else, for `above` only, the lower of the two signals (a floor). A collapse is raised only on the other market's word.

`apply` changes W["prices"] in place and records W["spikes"][market]["<uuid>:<finish>"].
"""

from __future__ import annotations

from .model import MARKETS, OTHER

AWAY_FROM_LOW = 3.0   # an outlier is more than this many times above (or below) the cheapest offer ...
AWAY_FROM_REF = 2.0   # ... and this many times above (or below) the market's reference (avg30 / median listing)
SAME_PRICE = 0.01     # our price and the signal row's price at most this far apart: the same day's row
TCG_SUBTYPE = {"normal": "Normal", "foil": "Foil", "etched": "Foil"}
SIGNAL = {"cardmarket": {"low": "cheapest offer", "ref": "30-day average sale"},
          "tcgplayer": {"low": "cheapest listing", "ref": "median listing"}}


def verdict(price: float | None, low: float | None, ref: float | None) -> str | None:
    """"above" | "below" | None. Missing or non-positive fields: no verdict."""
    if not price or not low or not ref or price <= 0 or low <= 0 or ref <= 0:
        return None
    if price > AWAY_FROM_LOW * low and price > AWAY_FROM_REF * ref:
        return "above"
    if price * AWAY_FROM_LOW < low and price * AWAY_FROM_REF < ref:
        return "below"
    return None


def cm_signals(W: dict, guide_rows: dict) -> dict:
    """{(uuid, finish): (price, low, ref)} for Cardmarket prices whose guide row is today's."""
    out = {}
    for uuid, row in W["prices"].items():
        mcm = ((W["cards"].get(uuid) or {}).get("identifiers") or {}).get("mcmId")
        g = guide_rows.get(int(mcm)) if mcm else None
        for finish, p in (row.get("cardmarket") or {}).items() if g else ():
            sfx = {"normal": "", "foil": "-foil"}.get(finish)
            if sfx is not None and g.get("trend" + sfx) and abs(p - g["trend" + sfx]) <= SAME_PRICE:
                out[(uuid, finish)] = (p, g.get("low" + sfx), g.get("avg30" + sfx))
    return out


def tcg_signals(W: dict, tcg_rows: dict) -> dict:
    """{(uuid, finish): (price, low, ref)} for TCGplayer prices whose tcgcsv row (by (productId, subType)) is today's."""
    out = {}
    for uuid, row in W["prices"].items():
        ids = (W["cards"].get(uuid) or {}).get("identifiers") or {}
        for finish, p in (row.get("tcgplayer") or {}).items():
            tid = (ids.get("tcgplayerEtchedProductId") if finish == "etched" else None) or ids.get("tcgplayerProductId")
            r = tcg_rows.get((int(tid), TCG_SUBTYPE[finish])) if tid and finish in TCG_SUBTYPE else None
            if r and r.get("marketPrice") and abs(p - r["marketPrice"]) <= SAME_PRICE:
                out[(uuid, finish)] = (p, r.get("lowPrice"), r.get("midPrice"))
    return out


def other_price(W: dict, m: str, uuid: str, finish: str) -> float | None:
    """The other market's own price for this card and finish (another face's when the uuid has none, as model.Pricer)."""
    prices = W["prices"]
    for u in [uuid] + list(W["cards"].get(uuid, {}).get("otherFaceIds") or []):
        p = prices.get(u, {}).get(OTHER[m], {}).get(finish)
        if p is not None:
            return p if p > 0 else None
    return None


def find(W: dict, signals: dict) -> dict:
    """signals: market -> {(uuid, finish): (price, low, ref)}. -> market -> {"<uuid>:<finish>": {"was", "low", "ref",
    "dir", "used": "<other market>" | "low" | "ref", "price"}} (nothing changed)."""
    rate = (W.get("snapshot") or {}).get("ecb_usd_per_eur")
    flagged = {m: {k: (s, verdict(*s)) for k, s in signals.get(m, {}).items() if verdict(*s)} for m in MARKETS}
    out: dict = {m: {} for m in MARKETS}
    for m, hits in flagged.items():
        for (uuid, finish), ((p, low, ref), d) in hits.items():
            q = None if (uuid, finish) in flagged[OTHER[m]] else other_price(W, m, uuid, finish)
            if q is not None and rate:
                used, new = OTHER[m], round(q * rate if m == "tcgplayer" else q / rate, 2)
            elif d == "above":
                used, new = min((("low", low), ("ref", ref)), key=lambda x: x[1])
            else:
                continue                      # a collapse is raised only on the other market's word
            if (new < p) if d == "above" else (new > p):
                out[m][f"{uuid}:{finish}"] = {"was": p, "low": low, "ref": ref, "dir": d, "used": used, "price": new}
    return out


def apply(W: dict, signals: dict) -> dict:
    """Find the outliers and replace those prices in W (see the module doc). -> W["spikes"]."""
    found = find(W, signals)
    for m, hits in found.items():
        for key, s in hits.items():
            uuid, finish = key.rsplit(":", 1)
            if s["used"] == OTHER[m]:
                del W["prices"][uuid][m][finish]     # Pricer converts the other market's price (source "converted")
            else:
                W["prices"][uuid][m][finish] = float(s["price"])
    W["spikes"] = found
    return found
