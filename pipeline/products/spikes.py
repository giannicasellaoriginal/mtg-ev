"""Cardmarket sale spikes (DECISIONS 109): a card's Cardmarket price trend blown up by one recent sale is replaced.

MTGJSON's Cardmarket card price is the price guide's `trend`. One expensive sale can lift it far above anything on
sale or sold in the month: Belligerent Guest (VOW #144, Cardmarket product 582227) on 2026-12-09 had trend €9.50,
cheapest offer (`low`) €0.02, average sale price of the last 30 days (`avg30`) €1.76, one sale at €80 the day before
(`avg1`); TCGplayer $0.23. It made up half of VOW Theme Booster Red's Cardmarket value.

Rule (user, 2026-12-11: "maybe we should use lowest offering in such a case"; PM: use a near-mint price):
- A **spike** is trend > SPIKE_PER_LOW (3) x low AND trend > SPIKE_PER_AVG30 (2) x avg30 AND the jump is recent: the
  1-day or 7-day average sale (`avg1`, `avg7`) > SPIKE_PER_AVG30 x avg30 (user, 2026-12-11: use the 1/7/30-day
  averages to spot the spike; Belligerent Guest: avg1 €80, avg7 €7.30). Read from the guide row of
  the card's MTGJSON `mcmId` for that finish (`normal` -> the plain fields, `foil` -> the `-foil` fields; `etched` is
  never judged: Cardmarket's etched foils are separate products whose rows we cannot tell apart). Trend > 3x low
  alone is common (a junk or foreign listing; 23,794 of 74,141 card prices >= €0.50 on 2026-12-10), so the second
  condition, a trend far above the month's sales, is what makes it a spike.
- The guide row must belong to the price we use: MTGJSON's price equals the guide's trend (within 1 cent); otherwise
  (another day's guide) no verdict.
- Replacement: the TCGplayer price of the same card and finish (Near Mint Market Price, sale-based), converted at the
  day's ECB rate - the same mechanism as a missing Cardmarket price, so the card is `converted` like those. Only when
  TCGplayer has no price: the guide's `low` (any condition and language, so a floor, not a near-mint price).
- A replacement never raises the price: if it is not below the trend, the trend stays and there is no spike.

`apply(W, guide_rows)` changes W["prices"] in place (removes the Cardmarket price, so model.Pricer converts the
TCGplayer one; or sets it to `low`) and records every replaced price in W["spikes"]["<uuid>:<finish>"].
"""

from __future__ import annotations

SPIKE_PER_LOW = 3.0     # trend above this many times the cheapest current offer ...
SPIKE_PER_AVG30 = 2.0   # ... and above this many times the 30-day average sale price: a sale spike
SAME_PRICE = 0.01       # MTGJSON's price and the guide's trend at most this far apart (EUR): same guide day


def verdict(trend: float | None, low: float | None, avg30: float | None,
            avg1: float | None = None, avg7: float | None = None) -> bool:
    """Is this a recent sale spike? Missing or non-positive fields: no verdict (False)."""
    if not trend or not low or not avg30 or low <= 0 or avg30 <= 0:
        return False
    recent = max(avg1 or 0, avg7 or 0) > SPIKE_PER_AVG30 * avg30
    return trend > SPIKE_PER_LOW * low and trend > SPIKE_PER_AVG30 * avg30 and recent


def tcg_price(W: dict, uuid: str, finish: str) -> float | None:
    """TCGplayer's own price for this card and finish (another face's when the uuid has none, as model.Pricer)."""
    prices = W["prices"]
    p = prices.get(uuid, {}).get("tcgplayer", {}).get(finish)
    if p is None:
        for other in W["cards"].get(uuid, {}).get("otherFaceIds", []) or []:
            p = prices.get(other, {}).get("tcgplayer", {}).get(finish)
            if p is not None:
                break
    return p if p is not None and p > 0 else None


def find(W: dict, guide_rows: dict) -> dict:
    """-> {"<uuid>:<finish>": {"trend", "low", "avg30", "used": "tcgplayer" | "low", "price"}} (nothing changed)."""
    rate = (W.get("snapshot") or {}).get("ecb_usd_per_eur")
    out: dict = {}
    for uuid, row in W["prices"].items():
        cm = row.get("cardmarket")
        if not cm:
            continue
        mcm = ((W["cards"].get(uuid) or {}).get("identifiers") or {}).get("mcmId")
        g = guide_rows.get(int(mcm)) if mcm else None
        if not g:
            continue
        for finish, p in cm.items():
            if finish not in ("normal", "foil"):
                continue
            sfx = "-foil" if finish == "foil" else ""
            trend, low, avg30 = g.get("trend" + sfx), g.get("low" + sfx), g.get("avg30" + sfx)
            avg1, avg7 = g.get("avg1" + sfx), g.get("avg7" + sfx)
            if not trend or abs(p - trend) > SAME_PRICE or not verdict(trend, low, avg30, avg1, avg7):
                continue
            q = tcg_price(W, uuid, finish)
            conv = round(q / rate, 2) if q is not None and rate else None
            used, new = ("tcgplayer", conv) if conv and conv > 0 else ("low", float(low))
            if new >= p:
                continue                      # never raise a price
            out[f"{uuid}:{finish}"] = {"trend": float(trend), "low": float(low), "avg30": float(avg30),
                                       "avg1": avg1, "avg7": avg7,
                                       "used": used, "price": new}
    return out


def apply(W: dict, guide_rows: dict) -> dict:
    """Find the spikes and replace those prices in W (see the module doc). -> W["spikes"]."""
    spikes = find(W, guide_rows)
    for key, s in spikes.items():
        uuid, finish = key.rsplit(":", 1)
        cm = W["prices"][uuid]["cardmarket"]
        if s["used"] == "tcgplayer":
            del cm[finish]                    # Pricer converts TCGplayer's price (source "converted")
        else:
            cm[finish] = s["price"]
    W["spikes"] = spikes
    return spikes
