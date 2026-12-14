"""Card prices that disagree with their own market (DECISIONS 113, generalizing 109) are replaced before any product
is valued.

Next to the card price we use, each market's own row (the one the price comes from, products/card_prices.py) gives
two signals for the same card and finish:
- Cardmarket: the price guide row (`-foil` fields for foil and etched). Price = `trend`; `low` = cheapest current
  offer; `ref` = `avg30`, the 30-day average sale.
- TCGplayer: the tcgcsv row. Price = `marketPrice`; `low` = `lowPrice`, cheapest listing; `ref` = `midPrice`, the
  median listing.
A Cardmarket price backed by recent sales (avg7 AND avg both within SUPPORT_RATIO x of it) gets no verdict.

An outlier lies more than AWAY_FROM_LOW x low AND more than AWAY_FROM_REF x ref above them (a sale spike, recent
or old). Prices are never below low (card_prices.py, DECISIONS 125), so none lies below. An outlier is replaced,
only downward and never below low, by:
- the other market's price for the card and finish, converted at the ECB rate (model.Pricer's `converted`), when it
  has one, it is not itself an outlier and it is at least low; if it is not lower, the price stands;
- else low.
A detection whose gap to its replacement is under MIN_GAP (market's currency) is ignored.

`apply` changes W["prices"] in place and records W["spikes"][market]["<uuid>:<finish>"].
"""

from __future__ import annotations

from . import card_prices
from .pricer import MARKETS, OTHER
from .price_sanity import MEASURE, NAME, money

AWAY_FROM_LOW = 3.0   # an outlier is more than this many times above the cheapest offer ...
AWAY_FROM_REF = 2.0   # ... and this many times above the market's reference (avg30 / median listing)
SUPPORT_RATIO = 1.5   # a Cardmarket price with avg7 and avg both within this factor of it is backed by recent sales:
                      # no verdict (DECISIONS 113)
MIN_GAP = 0.25        # a detection moving the price by less than this (EUR or USD, the market's own) is ignored
SIGNAL = {"cardmarket": {"low": "cheapest offer", "ref": "30-day average sale"},
          "tcgplayer": {"low": "cheapest listing", "ref": "median listing"}}


def verdict(price: float | None, low: float | None, ref: float | None) -> str | None:
    """"above" | None. Missing or non-positive fields: no verdict."""
    if not price or not low or not ref or price <= 0 or low <= 0 or ref <= 0:
        return None
    return "above" if price > AWAY_FROM_LOW * low and price > AWAY_FROM_REF * ref else None


def supported(price: float, *sales) -> bool:
    """True when every sale figure lies within SUPPORT_RATIO x of the price (either side, in cents)."""
    return all(x and round(x * SUPPORT_RATIO, 2) >= price and x <= round(price * SUPPORT_RATIO, 2) for x in sales)


def cm_signals(W: dict, guide_rows: dict) -> dict:
    """{(uuid, finish): (price, low, ref)} for the Cardmarket prices not backed by recent sales."""
    out = {}
    for uuid, row in W["prices"].items():
        for finish, p in (row.get("cardmarket") or {}).items():
            g, sfx = card_prices.cm_row(W["cards"][uuid], finish, guide_rows), card_prices.CM_SUFFIX[finish]
            if g and not supported(p, *(g.get(f + sfx) for f in ("avg7", "avg"))):
                out[(uuid, finish)] = (p, g.get("low" + sfx), g.get("avg30" + sfx))
    return out


def tcg_signals(W: dict, tcg_rows: dict) -> dict:
    """{(uuid, finish): (price, low, ref)} for the TCGplayer prices."""
    out = {}
    for uuid, row in W["prices"].items():
        for finish, p in (row.get("tcgplayer") or {}).items():
            if r := card_prices.tcg_row(W["cards"][uuid], finish, tcg_rows):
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
    "dir": "above", "used": "<other market>" | "low", "price"}}."""
    rate = (W.get("snapshot") or {}).get("ecb_usd_per_eur")
    flagged = {m: {k: s for k, s in signals.get(m, {}).items() if verdict(*s)} for m in MARKETS}
    out: dict = {m: {} for m in MARKETS}
    for m, hits in flagged.items():
        for (uuid, finish), (p, low, ref) in hits.items():
            q = None if (uuid, finish) in flagged[OTHER[m]] else other_price(W, m, uuid, finish)
            conv = round(q * rate if m == "tcgplayer" else q / rate, 2) if q is not None and rate else None
            used, new = (OTHER[m], conv) if conv is not None and conv >= low else ("low", low)   # floor (125)
            if round(p - new, 2) >= MIN_GAP:
                out[m][f"{uuid}:{finish}"] = {"was": p, "low": low, "ref": ref, "dir": "above", "used": used,
                                              "price": new}
    return out


def apply(W: dict, signals: dict) -> dict:
    """Find the outliers and replace the `above` prices in W (see the module doc). -> W["spikes"]."""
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


def notes(W: dict, m: str, keys, ec_key, value: float, share: float) -> list:
    """The `card_price_replaced` notes of one product market: its replaced cards worth >= share of the value (at the
    larger of old and new price), largest first."""
    sp = (W.get("spikes") or {}).get(m) or {}
    out = []
    for j, k in enumerate(keys):
        if s := sp.get(key := f"{k[0]}:{k[1]}"):
            how = f"{NAME[s['used']]}'s price, converted" if s["used"] in MARKETS else f"its {SIGNAL[m]['low']}"
            out.append((ec_key[j] * max(s["was"], s["price"]), {"code": "card_price_replaced", "card": key, "message": (
                f"{W['cards'][k[0]].get('name')}: {NAME[m]}'s {MEASURE[m]} ({money(m, s['was'])}) is far above its "
                f"own {SIGNAL[m]['low']} ({money(m, s['low'])}) and {SIGNAL[m]['ref']} ({money(m, s['ref'])}), so we "
                f"use {how}: {money(m, s['price'])}")}))
    return [n for w, n in sorted(out, key=lambda x: -x[0]) if value and w >= share * value]
