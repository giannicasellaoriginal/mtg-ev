"""TCGplayer card prices far from their own signals (DECISIONS 113) are replaced before any product is valued.
Cardmarket has no such rule: its card price is roofed at the 30-day average sale (card_prices.py, DECISIONS 127).

The TCGplayer row the price comes from (products/card_prices.py) gives, for the same card and finish: price =
`marketPrice`; `low` = `lowPrice`, the cheapest listing; `ref` = `midPrice`, the median listing.

An outlier lies more than AWAY_FROM_LOW x low AND more than AWAY_FROM_REF x ref above them. Prices are never below
low (card_prices.py, DECISIONS 125), so none lies below. An outlier is replaced, only downward and never below low, by:
- Cardmarket's price for the card and finish, converted at the ECB rate (model.Pricer's `converted`), when it has
  one and it is at least low; if it is not lower, the price stands;
- else low.
A detection whose gap to its replacement is under MIN_GAP (USD) is ignored.

`apply` changes W["prices"] in place and records W["spikes"]["tcgplayer"]["<uuid>:<finish>"].
"""

from __future__ import annotations

from . import card_prices
from .pricer import OTHER
from .price_sanity import MEASURE, NAME, money

AWAY_FROM_LOW = 3.0   # an outlier is more than this many times above the cheapest listing ...
AWAY_FROM_REF = 2.0   # ... and this many times above the market's reference (median listing)
MIN_GAP = 0.25        # a detection moving the price by less than this (USD) is ignored
MARKET = "tcgplayer"  # the only market with the rule


def verdict(price: float | None, low: float | None, ref: float | None) -> str | None:
    """"above" | None. Missing or non-positive fields: no verdict."""
    if not price or not low or not ref or price <= 0 or low <= 0 or ref <= 0:
        return None
    return "above" if price > AWAY_FROM_LOW * low and price > AWAY_FROM_REF * ref else None


def signals(W: dict, tcg_rows: dict) -> dict:
    """{(uuid, finish): (price, low, ref)} for the TCGplayer prices."""
    out = {}
    for uuid, row in W["prices"].items():
        for finish, p in (row.get("tcgplayer") or {}).items():
            if r := card_prices.tcg_row(W["cards"][uuid], finish, tcg_rows):
                out[(uuid, finish)] = (p, r.get("lowPrice"), r.get("midPrice"))
    return out


def other_price(W: dict, uuid: str, finish: str) -> float | None:
    """Cardmarket's own price for this card and finish (another face's when the uuid has none, as model.Pricer)."""
    prices = W["prices"]
    for u in [uuid] + list(W["cards"].get(uuid, {}).get("otherFaceIds") or []):
        p = prices.get(u, {}).get(OTHER[MARKET], {}).get(finish)
        if p is not None:
            return p if p > 0 else None
    return None


def find(W: dict, signals: dict) -> dict:
    """signals: {(uuid, finish): (price, low, ref)}. -> {"<uuid>:<finish>": {"was", "low", "ref", "dir": "above",
    "used": "cardmarket" | "low", "price"}}."""
    rate = (W.get("snapshot") or {}).get("ecb_usd_per_eur")
    out: dict = {}
    for (uuid, finish), (p, low, ref) in signals.items():
        if not verdict(p, low, ref):
            continue
        q = other_price(W, uuid, finish)
        conv = round(q * rate, 2) if q is not None and rate else None
        used, new = (OTHER[MARKET], conv) if conv is not None and conv >= low else ("low", low)   # floor (125)
        if round(p - new, 2) >= MIN_GAP:
            out[f"{uuid}:{finish}"] = {"was": p, "low": low, "ref": ref, "dir": "above", "used": used, "price": new}
    return out


def apply(W: dict, signals: dict) -> dict:
    """Find the outliers and replace the `above` prices in W (see the module doc). -> W["spikes"]."""
    found = find(W, signals)
    for key, s in found.items():
        uuid, finish = key.rsplit(":", 1)
        if s["used"] == OTHER[MARKET]:
            del W["prices"][uuid][MARKET][finish]     # Pricer converts Cardmarket's price (source "converted")
        else:
            W["prices"][uuid][MARKET][finish] = float(s["price"])
    W["spikes"] = {MARKET: found}
    return W["spikes"]


def notes(W: dict, m: str, keys, ec_key, value: float, share: float) -> list:
    """The `card_price_replaced` notes of one product market: its replaced cards worth >= share of the value (at the
    larger of old and new price), largest first. Only TCGplayer has any."""
    sp = (W.get("spikes") or {}).get(m) or {}
    out = []
    for j, k in enumerate(keys):
        if s := sp.get(key := f"{k[0]}:{k[1]}"):
            how = f"{NAME[s['used']]}'s price, converted" if s["used"] != "low" else "its cheapest listing"
            out.append((ec_key[j] * max(s["was"], s["price"]), {"code": "card_price_replaced", "card": key, "message": (
                f"{W['cards'][k[0]].get('name')}: {NAME[m]}'s {MEASURE[m]} ({money(m, s['was'])}) is far above its "
                f"own cheapest listing ({money(m, s['low'])}) and median listing ({money(m, s['ref'])}), so we "
                f"use {how}: {money(m, s['price'])}")}))
    return [n for w, n in sorted(out, key=lambda x: -x[0]) if value and w >= share * value]
