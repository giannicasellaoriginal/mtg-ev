"""Card prices that disagree with their own market (DECISIONS 113, generalizing 109) are replaced before any product
is valued.

Next to the card price we use, each market gives two signals of its own for the same card and finish:
- Cardmarket: the price guide row of the card's `mcmId` (`-foil` fields for foil; etched is never judged: its rows
  cannot be told apart). Price = `trend`; `low` = cheapest current offer; `ref` = `avg30`, the 30-day average sale.
- TCGplayer: the tcgcsv row of the card's `tcgplayerProductId` (etched: `tcgplayerEtchedProductId`), subType Normal
  or Foil. Price = `marketPrice`; `low` = `lowPrice`, cheapest listing; `ref` = `midPrice`, the median listing.
The row must be the one behind our price (equal within SAME_PRICE: same day), else no verdict. A Cardmarket price
backed by recent sales (>= SUPPORT_COUNT of trend, avg7, avg within SUPPORT_RATIO x of it) gets no verdict either.

An outlier lies more than AWAY_FROM_LOW x low AND more than AWAY_FROM_REF x ref away from them: `above` (a sale
spike, recent or old) or `below` (a collapse). A price is never raised (DECISIONS 113). An `above` price is replaced,
only downward, by:
- the other market's price for the card and finish, converted at the ECB rate (model.Pricer's `converted`), when it
  has one and it is not itself an outlier; if it is not lower, the price stands;
- else the lower of the two signals (a floor).
A detection whose gap to its replacement (or floor) is under MIN_GAP (market's currency) is ignored.
A `below` price is kept; its `floor` = the lowest of low, ref and the other market's price converted is recorded when
above the price, for a product note and, over LOW_FLAG_SHARE of the value, the "to check" code `card_price_low`.

`apply` changes W["prices"] in place and records W["spikes"][market]["<uuid>:<finish>"] (replaced) and
W["price_low"][market]["<uuid>:<finish>"] (kept low).
"""

from __future__ import annotations

from .pricer import MARKETS, OTHER
from .price_sanity import MEASURE, NAME, money

AWAY_FROM_LOW = 3.0   # an outlier is more than this many times above (or below) the cheapest offer ...
AWAY_FROM_REF = 2.0   # ... and this many times above (or below) the market's reference (avg30 / median listing)
LOW_FLAG_SHARE = 0.10  # kept low prices that would add >= this share of the value at their floor: "to check"
SUPPORT_RATIO = 1.5   # a Cardmarket price with >= SUPPORT_COUNT of trend, avg7, avg within this factor of it is backed
SUPPORT_COUNT = 2     # by recent sales: no verdict (DECISIONS 113)
MIN_GAP = 0.25        # a detection moving the price by less than this (EUR or USD, the market's own) is ignored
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


def supported(price: float, *sales) -> bool:
    """True when >= SUPPORT_COUNT of the sale figures lie within SUPPORT_RATIO x of the price (either side, in cents)."""
    near = [x for x in sales if x and round(x * SUPPORT_RATIO, 2) >= price and x <= round(price * SUPPORT_RATIO, 2)]
    return len(near) >= SUPPORT_COUNT


def cm_signals(W: dict, guide_rows: dict) -> dict:
    """{(uuid, finish): (price, low, ref)} for Cardmarket prices whose guide row is today's."""
    out = {}
    for uuid, row in W["prices"].items():
        mcm = ((W["cards"].get(uuid) or {}).get("identifiers") or {}).get("mcmId")
        g = guide_rows.get(int(mcm)) if mcm else None
        for finish, p in (row.get("cardmarket") or {}).items() if g else ():
            sfx = {"normal": "", "foil": "-foil"}.get(finish)
            if (sfx is not None and g.get("trend" + sfx) and abs(p - g["trend" + sfx]) <= SAME_PRICE
                    and not supported(p, *(g.get(f + sfx) for f in ("trend", "avg7", "avg")))):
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


def find(W: dict, signals: dict) -> tuple[dict, dict]:
    """signals: market -> {(uuid, finish): (price, low, ref)}. -> (replaced, kept low), each market ->
    {"<uuid>:<finish>": ...}: replaced {"was", "low", "ref", "dir", "used": "<other market>" | "low" | "ref", "price"};
    kept low {"price", "low", "ref", "other", "floor"} (nothing changed)."""
    rate = (W.get("snapshot") or {}).get("ecb_usd_per_eur")
    flagged = {m: {k: (s, verdict(*s)) for k, s in signals.get(m, {}).items() if verdict(*s)} for m in MARKETS}
    out: dict = {m: {} for m in MARKETS}
    lows: dict = {m: {} for m in MARKETS}
    for m, hits in flagged.items():
        for (uuid, finish), ((p, low, ref), d) in hits.items():
            q = None if (uuid, finish) in flagged[OTHER[m]] else other_price(W, m, uuid, finish)
            conv = round(q * rate if m == "tcgplayer" else q / rate, 2) if q is not None and rate else None
            if d == "below":
                floor = min(x for x in (low, ref, conv) if x)
                if round(floor - p, 2) >= MIN_GAP:
                    lows[m][f"{uuid}:{finish}"] = {"price": p, "low": low, "ref": ref, "other": conv, "floor": floor}
                continue
            used, new = (OTHER[m], conv) if conv is not None else min((("low", low), ("ref", ref)), key=lambda x: x[1])
            if round(p - new, 2) >= MIN_GAP:
                out[m][f"{uuid}:{finish}"] = {"was": p, "low": low, "ref": ref, "dir": d, "used": used, "price": new}
    return out, lows


def apply(W: dict, signals: dict) -> dict:
    """Find the outliers and replace the `above` prices in W (see the module doc). -> W["spikes"]."""
    found, W["price_low"] = find(W, signals)
    for m, hits in found.items():
        for key, s in hits.items():
            uuid, finish = key.rsplit(":", 1)
            if s["used"] == OTHER[m]:
                del W["prices"][uuid][m][finish]     # Pricer converts the other market's price (source "converted")
            else:
                W["prices"][uuid][m][finish] = float(s["price"])
    W["spikes"] = found
    return found


def notes(W: dict, m: str, keys, ec_key, value: float, share: float) -> tuple[list, list]:
    """(notes, to_check) of one product market: its replaced and kept-low cards worth >= share of the value (at the
    larger of old and new price; kept low: at the floor), largest first; `card_price_low` when the kept-low cards at
    their floor would add >= LOW_FLAG_SHARE of the value."""
    sp, lo = (W.get("spikes") or {}).get(m) or {}, (W.get("price_low") or {}).get(m) or {}
    out, added, named = [], 0.0, []
    for j, k in enumerate(keys):
        key, name = f"{k[0]}:{k[1]}", W["cards"][k[0]].get("name")
        if s := sp.get(key):
            how = (f"{NAME[s['used']]}'s price, converted" if s["used"] in MARKETS
                   else f"its {SIGNAL[m][s['used']]} ({NAME[OTHER[m]]} has no price for it)")
            out.append((ec_key[j] * max(s["was"], s["price"]), {"code": "card_price_replaced", "card": key, "message": (
                f"{name}: {NAME[m]}'s {MEASURE[m]} ({money(m, s['was'])}) is far {s['dir']} its own "
                f"{SIGNAL[m]['low']} ({money(m, s['low'])}) and {SIGNAL[m]['ref']} ({money(m, s['ref'])}), "
                f"so we use {how}: {money(m, s['price'])}")}))
        elif s := lo.get(key):
            added += ec_key[j] * (s["floor"] - s["price"])
            named.append(name)
            other = f", {NAME[OTHER[m]]} {money(m, s['other'])} converted" if s["other"] else ""
            out.append((ec_key[j] * s["floor"], {"code": "card_price_kept_low", "card": key, "message": (
                f"{name}: {NAME[m]}'s {MEASURE[m]} ({money(m, s['price'])}) is far below its own {SIGNAL[m]['low']} "
                f"({money(m, s['low'])}) and {SIGNAL[m]['ref']} ({money(m, s['ref'])}{other}); we keep it, as we "
                f"never raise a price: at {money(m, s['floor'])}, the lowest of these, the value would be higher")}))
    found = [n for w, n in sorted(out, key=lambda x: -x[0]) if value and w >= share * value]
    flag = [{"code": "card_price_low", "market": m, "value": round(value, 2), "added": round(added, 2),
             "message": f"{NAME[m]}: card prices kept far below their own market ({', '.join(dict.fromkeys(named))}) "
                        f"would add {money(m, added)} ({added / value:.0%}) to the value at their lowest other signal"}
            ] if value and added >= LOW_FLAG_SHARE * value else []
    return found, flag
