"""Markets and the price of a card key in one market (see model.py)."""

from __future__ import annotations

MARKETS = ("cardmarket", "tcgplayer")
CURRENCY = {"cardmarket": "EUR", "tcgplayer": "USD"}
OTHER = {"cardmarket": "tcgplayer", "tcgplayer": "cardmarket"}


# --- prices (DECISIONS 52, 70) ------------------------------------------------------------------------------------
class Pricer:
    """Price of a card key in one market.

    1. this market's price for the exact finish; if the uuid has none, another face of the same card (Q-faces);
    2. else the other market's price (same lookup), converted at the ECB rate and rounded to the cent;
    3. else None (counts 0). Zero, negative or NaN prices are missing. A finish is never borrowed from another.
    A price found is never below this market's cheapest listing for the card and finish (W["price_floor"],
    DECISIONS 125); one raised to it is this market's own.
    """

    def __init__(self, world: dict, market: str):
        self.W, self.market = world, market
        self.rate = (world.get("snapshot") or {}).get("ecb_usd_per_eur")
        self._cache: dict = {}
        self.face_fallbacks: set = set()

    def own(self, uuid: str, finish: str, market: str | None = None) -> float | None:
        market = market or self.market
        prices = self.W["prices"]
        p = prices.get(uuid, {}).get(market, {}).get(finish)
        if p is None and f"{uuid}:{finish}" not in (self.W.get("spikes") or {}).get(market, ()):
            # (a replaced outlier, DECISIONS 113, is converted from the other market, never taken from another face)
            for other in self.W["cards"].get(uuid, {}).get("otherFaceIds", []) or []:
                q = prices.get(other, {}).get(market, {}).get(finish)
                if q is not None:
                    if market == self.market:
                        self.face_fallbacks.add((uuid, finish))
                    p = q
                    break
        if p is not None and not p > 0:
            p = None
        return p

    def lookup(self, key: tuple[str, str]) -> tuple[float | None, str]:
        """-> (price or None, "own" | "converted" | "missing" | "token"); "token": a token with no price anywhere
        (DECISIONS 115), valued 0 but not unpriced."""
        hit = self._cache.get(key)
        if hit is not None:
            return hit
        uuid, finish = key
        p = self.own(uuid, finish)
        res = (p, "own")
        if p is None:
            res = (None, "token" if self.W["cards"].get(uuid, {}).get("token") else "missing")
            if self.rate:
                q = self.own(uuid, finish, OTHER[self.market])
                if q is not None:
                    conv = round(q * self.rate if self.market == "tcgplayer" else q / self.rate, 2)
                    if conv > 0:
                        res = (conv, "converted")
        low = (self.W.get("price_floor") or {}).get(uuid, {}).get(self.market, {}).get(finish)
        if res[0] is not None and low and low > res[0]:
            res = (low, "own")
        self._cache[key] = res
        return res
