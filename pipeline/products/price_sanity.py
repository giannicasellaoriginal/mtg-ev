"""Sealed-price sanity gate (DECISIONS 87, 97, 104): a market's sealed price that is clearly not a real price is not used.

A price that fails a rule is kept for transparency (`markets.<m>.pack_price_not_used`, with a reason code and a
plain-English message) but `pack_price` is null, so no return and no "chance worth more" is computed from it. The
card value is unaffected. Rules, in order (thresholds from the full output of 2026-12-11, DECISIONS 87, 97 and 104):

- `price_under_1`: the price is under 1 unit of currency (EUR on Cardmarket, USD on TCGplayer). Every hit today is a
  Cardmarket trend of exactly 0.02 (Cardmarket's lowest possible price); the next lowest sealed price is 1.47.
- `price_far_below_value`: the cards inside are worth at least 10 times the price. Such a product would be bought
  and opened, so the price is stale or mislisted. 10x is 4.7 robust standard deviations above the median
  value/price ratio on Cardmarket (5.1 on TCGplayer, where the largest ratio is 3.8). The opposite direction (price
  far above the cards' value) is the normal collector premium of old sealed product and is not a rule.
- `illiquid` (DECISIONS 104, user 2026-12-11: "a rule for a liquid market, when the cheapest listing is comparable
  with the price trend"): the market gives no cheapest current offer (`low`) for the product, or that offer is more
  than MAX_LOW_PER_PRICE (3) times the price. Either way nobody sells it at about that price today, so it is not a price you can buy at.
  Cheapest offer / price has median 0.87 on Cardmarket (robust SD 0.10 in log10; 3x is 5.1 of them above the
  median) and 0.97 on TCGplayer (SD 0.05). Generalises `no_offers` (DECISIONS 97: no `low` and no `avg`). A cheapest
  offer far BELOW the price is not a rule: the product can be bought at or under the price (those listings are
  mostly another language, a damaged item or a part of the product).
- `markets_disagree`: both markets' prices passed the rules above, but after converting with the day's ECB rate one
  is more than 10 times the other. We can't tell which is right, so neither is used. The ratio's median is 0.83 and
  99.8% of products lie within 0.2-2.6; the only product over 10x today is at 28x, the next at 6.5x.

One rule needs the other products and runs after all of them (`check_parts`, DECISIONS 97):

- `price_below_parts`: the product contains other sealed products (MTGJSON `contents.sealed`, e.g. a display of 6
  Duel Decks), every one has a price on that market that passed the rules above, and the product's price is under
  half of what those parts cost together AND under what its cards are worth. Anyone could buy it and sell the parts
  (or open it) for at least twice the money, so the price is most likely that of one part, or stale. The parts are a
  lower bound on what a container is worth (it may hold more). Container / parts has median 1.01 on Cardmarket and
  0.99 on TCGplayer (1,128 and 1,030 containers with every part priced).
"""

from __future__ import annotations

MIN_PRICE = 1.0            # in the market's currency
MAX_VALUE_PER_PRICE = 10.0  # value / price at or above this: the price is not used
MAX_MARKET_RATIO = 10.0    # the two markets' prices (in one currency) further apart than this: neither is used
MAX_LOW_PER_PRICE = 3.0   # the cheapest current offer above this many times the price: no liquid market
MIN_PARTS_SHARE = 0.5      # a container priced under this share of its parts' prices (and under its value): not used

PER_PRODUCT = ("price_under_1", "price_far_below_value", "illiquid", "markets_disagree")
CROSS_PRODUCT = ("price_below_parts",)

SYMBOL = {"cardmarket": "€", "tcgplayer": "$"}
NAME = {"cardmarket": "Cardmarket", "tcgplayer": "TCGplayer"}
MEASURE = {"cardmarket": "price trend", "tcgplayer": "market price"}


def money(m: str, x: float) -> str:
    return f"{SYMBOL[m]}{x:,.2f}"


def check(prices: dict, values: dict, usd_per_eur: float | None, facts: dict | None = None) -> dict:
    """prices: market -> sealed price or None; values: market -> the cards' value on that market; facts: market ->
    the price's own fields (`low`, the cheapest current offer; on Cardmarket also `avg`); a missing key means
    unknown, so no rule uses it.
    -> market -> {"code", "message"} for every price that is not used (markets that pass are absent)."""
    out: dict = {}
    facts = facts or {}
    for m, p in prices.items():
        if p is None:
            continue
        v = values.get(m) or 0.0
        f = facts.get(m) or {}
        if p < MIN_PRICE:
            out[m] = {"code": "price_under_1",
                      "message": f"not used: the sealed price {money(m, p)} is under {money(m, 1)}, below any real "
                                 f"price for a sealed product (most likely a placeholder listing)"}
        elif v >= MAX_VALUE_PER_PRICE * p:
            out[m] = {"code": "price_far_below_value",
                      "message": f"not used: the sealed price {money(m, p)} is under a tenth of what the cards inside "
                                 f"are worth ({money(m, v)}); a product that cheap would be bought and opened, so "
                                 f"the price is most likely stale or mislisted"}
        elif "low" in f and not f["low"]:
            out[m] = {"code": "illiquid",
                      "message": f"not used: nobody offers it on {NAME[m]} today, so its {MEASURE[m]} "
                                 f"({money(m, p)}) is not a price you can buy at: there is no liquid market for it"}
        elif "low" in f and f["low"] > MAX_LOW_PER_PRICE * p:
            k = f["low"] / p
            out[m] = {"code": "illiquid",
                      "message": f"not used: the cheapest offer on {NAME[m]} today is {money(m, f['low'])}, "
                                 f"more than {MAX_LOW_PER_PRICE:g}× its {MEASURE[m]} of {money(m, p)} ({k:.1f}×); nobody "
                                 f"sells it at about that price, so there is no liquid market at that price"}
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


def check_parts(items: dict) -> dict:
    """items: product id -> {"parts": [(count, part id)], "prices": market -> price that passed `check` or None,
    "values": market -> the cards' value}. -> product id -> market -> {"code", "message"} (`price_below_parts`).
    Uses only prices that passed the per-product rules; one pass (a container's verdict never feeds another's)."""
    out: dict = {}
    for pid, it in items.items():
        parts = it.get("parts") or []
        if not parts:
            continue
        for m, p in (it.get("prices") or {}).items():
            if p is None:
                continue
            got = [(c, ((items.get(q) or {}).get("prices") or {}).get(m)) for c, q in parts]
            if any(x is None for _, x in got):
                continue                       # a part without a usable price: no comparison
            s = sum(c * x for c, x in got)
            v = (it.get("values") or {}).get(m) or 0.0
            if p < MIN_PARTS_SHARE * s and p < v:
                n = sum(c for c, _ in parts)
                out.setdefault(pid, {})[m] = {
                    "code": "price_below_parts",
                    "message": f"not used: the sealed price {money(m, p)} is under half of what the {n} sealed "
                               f"product{'s' if n != 1 else ''} inside sell{'' if n != 1 else 's'} for on "
                               f"{NAME[m]} ({money(m, s)} together) and under what its cards are worth "
                               f"({money(m, v)}); most likely it is the price of one part, or stale"}
    return out


def raw_fields(pp: dict) -> dict:
    """A used `pack_price` without what was derived from it (return, share worth more): the not-used shape."""
    return {k: v for k, v in pp.items() if k not in ("return", "share_worth_more", "share_worth_more_by")}


def _raw(x: dict) -> dict:
    return x.get("pack_price") or x.get("pack_price_not_used") or {}


def check_doc(doc: dict) -> dict:
    """The per-product rules re-applied to a written product document (its raw prices are `pack_price` or
    `pack_price_not_used`); used by the invariant tests and the sample checks."""
    prices, values, facts = {}, {}, {}
    for m, x in (doc.get("markets") or {}).items():
        pp = _raw(x)
        prices[m] = pp.get("value")
        values[m] = x.get("value")
        facts[m] = {k: pp[k] for k in ("low", "avg") if k in pp}
    return check(prices, values, ((doc.get("sources") or {}).get("fx") or {}).get("usd_per_eur"), facts)


def parts_item(doc: dict, per_product: dict) -> dict:
    """A written document as a `check_parts` item: its parts (`parts` field) and its prices that passed `check`."""
    prices, values = {}, {}
    for m, x in (doc.get("markets") or {}).items():
        prices[m] = None if m in per_product else _raw(x).get("value")
        values[m] = x.get("value")
    return {"parts": [(p["count"], p["id"]) for p in doc.get("parts") or []], "prices": prices, "values": values}


def check_docs(docs: list[dict]) -> dict:
    """Every rule re-applied to a set of written documents -> product id -> market -> {"code", "message"}."""
    per = {d["id"]: check_doc(d) for d in docs}
    out = {i: dict(x) for i, x in per.items() if x}
    for i, x in check_parts({d["id"]: parts_item(d, per[d["id"]]) for d in docs}).items():
        out.setdefault(i, {}).update(x)
    return out
