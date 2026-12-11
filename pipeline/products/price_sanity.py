"""Sealed-price sanity gate (DECISIONS 87): a market's sealed price that is clearly not a real price is not used.

A price that fails a rule is kept for transparency (`markets.<m>.pack_price_not_used`, with a reason code and a
plain-English message) but `pack_price` is null, so no return and no "chance worth more" is computed from it. The
card value is unaffected. Rules, in order (thresholds from the full offline output of 2026-12-11, DECISIONS 87):

- `price_under_1`: the price is under 1 unit of currency (EUR on Cardmarket, USD on TCGplayer). Every hit today is a
  Cardmarket trend of exactly 0.02 (Cardmarket's lowest possible price); the next lowest sealed price is 1.47.
- `price_far_below_value`: the cards inside are worth at least 10 times the price. Such a product would be bought
  and opened, so the price is stale or mislisted. 10x is 4.7 robust standard deviations above the median
  value/price ratio on Cardmarket (5.1 on TCGplayer, where the largest ratio is 3.8). The opposite direction (price
  far above the cards' value) is the normal collector premium of old sealed product and is not a rule.
- `markets_disagree`: both markets' prices passed the rules above, but after converting with the day's ECB rate one
  is more than 10 times the other. We can't tell which is right, so neither is used. The ratio's median is 0.83 and
  99.8% of products lie within 0.2-2.6; the only product over 10x today is at 28x, the next at 6.5x.
"""

from __future__ import annotations

MIN_PRICE = 1.0            # in the market's currency
MAX_VALUE_PER_PRICE = 10.0  # value / price at or above this: the price is not used
MAX_MARKET_RATIO = 10.0    # the two markets' prices (in one currency) further apart than this: neither is used

SYMBOL = {"cardmarket": "€", "tcgplayer": "$"}
NAME = {"cardmarket": "Cardmarket", "tcgplayer": "TCGplayer"}


def money(m: str, x: float) -> str:
    return f"{SYMBOL[m]}{x:,.2f}"


def check(prices: dict, values: dict, usd_per_eur: float | None) -> dict:
    """prices: market -> sealed price or None; values: market -> the cards' value on that market.
    -> market -> {"code", "message"} for every price that is not used (markets that pass are absent)."""
    out: dict = {}
    for m, p in prices.items():
        if p is None:
            continue
        v = values.get(m) or 0.0
        if p < MIN_PRICE:
            out[m] = {"code": "price_under_1",
                      "message": f"not used: the sealed price {money(m, p)} is under {money(m, 1)}, below any real "
                                 f"price for a sealed product (most likely a placeholder listing)"}
        elif v >= MAX_VALUE_PER_PRICE * p:
            out[m] = {"code": "price_far_below_value",
                      "message": f"not used: the sealed price {money(m, p)} is under a tenth of what the cards inside "
                                 f"are worth ({money(m, v)}); a product that cheap would be bought and opened, so "
                                 f"the price is most likely stale or mislisted"}
    cm, tc = prices.get("cardmarket"), prices.get("tcgplayer")
    if cm is not None and tc is not None and usd_per_eur and not ({"cardmarket", "tcgplayer"} & set(out)):
        ratio = cm * usd_per_eur / tc
        if not (1 / MAX_MARKET_RATIO <= ratio <= MAX_MARKET_RATIO):
            k = max(ratio, 1 / ratio)
            msg = (f"not used: Cardmarket's {money('cardmarket', cm)} ({money('tcgplayer', cm * usd_per_eur)} at the "
                   f"day's ECB rate) and TCGplayer's {money('tcgplayer', tc)} differ {k:.0f}-fold; we can't tell "
                   f"which is right, so neither is used")
            for m in ("cardmarket", "tcgplayer"):
                out[m] = {"code": "markets_disagree", "message": msg}
    return out


def check_doc(doc: dict) -> dict:
    """The rules re-applied to a written product document (its raw prices are `pack_price` or
    `pack_price_not_used`); used by the invariant tests and the sample checks."""
    prices, values = {}, {}
    for m, x in (doc.get("markets") or {}).items():
        pp = x.get("pack_price") or x.get("pack_price_not_used") or {}
        prices[m] = pp.get("value")
        values[m] = x.get("value")
    return check(prices, values, ((doc.get("sources") or {}).get("fx") or {}).get("usd_per_eur"))
