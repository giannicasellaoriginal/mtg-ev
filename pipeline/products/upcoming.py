"""Upcoming products (DECISIONS 121): release date (the product's own, else its set's) after the build date.

Their cards are valued at the cheapest released printing of the same card (MTGJSON `scryfallOracleId`; a card
without one is its own group) on each market, any set and finish, from that market's own prices; a card with no
priced released printing counts 0. A printing is released when its set is released and, if decks list it, at least
one of them is released (a deck's own date, else its set's): a new printing in an old set (Secret Lair) is not.
No sealed market price is used for them (pre-order prices); official prices: official_prices.py.
"""

from __future__ import annotations

from datetime import datetime, timezone

from .pricer import MARKETS

STAGES = ("upcoming", "just_released")   # index `upcoming.stage` (U4): before / after the release date
JUST_RELEASED_SINCE = "2026-12-15"        # only products released on or after it can be just released (DECISIONS 121)


def today_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def release_date(W: dict, p: dict) -> str | None:
    return p.get("releaseDate") or (W["sets"].get(p.get("setCode")) or {}).get("releaseDate")


def page_stage(W: dict, p: dict | None, today: str) -> tuple[str, str] | None:
    """(release, stage) of a product on the upcoming page: "upcoming" when released after `today`, "just_released"
    when released from JUST_RELEASED_SINCE to `today` (it leaves the page once it has a usable sealed price,
    product.evaluate); None otherwise (a normal product)."""
    d = release_date(W, p) if p else None
    if d and d > today:
        return d, STAGES[0]
    return (d, STAGES[1]) if d and d >= JUST_RELEASED_SINCE else None


def has_usable_price(doc: dict) -> bool:
    """Product passes checks and at least one shown market has a usable sealed price (DECISIONS 121)."""
    return doc.get("status") == "ok" and any(
        mk.get("shown") and (mk.get("pack_price") or {}).get("value") is not None
        for mk in doc["markets"].values()
    )


def _out(d: str | None, today: str) -> bool:
    return not d or d <= today


def released_printings(W: dict, today: str) -> set[str]:
    """Card uuids of released printings (module docstring)."""
    deck_out: dict[str, bool] = {}
    for key, dk in W["decks"].items():
        out = _out(dk.get("releaseDate") or (W["sets"].get(key.split("/", 1)[0]) or {}).get("releaseDate"), today)
        for board, entries in dk.items():
            if isinstance(entries, list):
                for e in entries:
                    deck_out[e["uuid"]] = deck_out.get(e["uuid"], False) or out
    return {u for u, c in W["cards"].items()
            if _out((W["sets"].get(c.get("setCode")) or {}).get("releaseDate"), today) and deck_out.get(u, True)}


def group(card: dict, uuid: str) -> str:
    return (card.get("identifiers") or {}).get("scryfallOracleId") or uuid


def cheapest(W: dict, today: str) -> dict:
    """{group: {market: (price, uuid, finish)}}: the cheapest released printing priced on each market, for every
    group with a released printing (cached on W)."""
    cache = W.setdefault("_cheapest", {})
    if today not in cache:
        table: dict = {}
        for u in released_printings(W, today):
            row = table.setdefault(group(W["cards"][u], u), {})
            for m, by_finish in (W["prices"].get(u) or {}).items():
                for finish, p in by_finish.items():
                    if p and p > 0:
                        if m not in row or (p, u, finish) < row[m]:
                            row[m] = (p, u, finish)
        cache.clear()
        cache[today] = table
    return cache[today]


class Pricer:
    """products.pricer.Pricer's interface for an upcoming product's card keys: -> (price, "own") from the cheapest
    released printing on this market, else (None, "new"); never converted from the other market."""

    def __init__(self, W: dict, market: str, today: str):
        self.W, self.market = W, market
        self.table = cheapest(W, today)

    def hit(self, key: tuple[str, str]):
        return self.table.get(group(self.W["cards"][key[0]], key[0]), {}).get(self.market)

    def lookup(self, key: tuple[str, str]) -> tuple[float | None, str]:
        h = self.hit(key)
        return (h[0], "own") if h else (None, "new")

    def origin(self, key: tuple[str, str]) -> dict | None:
        """{set, finish} of the printing the price comes from, or None."""
        h = self.hit(key)
        return {"set": self.W["cards"][h[1]].get("setCode"), "finish": h[2]} if h else None


def card_origins(W: dict, keys: list, today: str) -> list[dict]:
    """Per key, the published `priced_from` {market: {set, finish} | None}, and `new` when the card has no released
    printing at all."""
    prs = [Pricer(W, m, today) for m in MARKETS]
    out = []
    for k in keys:
        out.append({"priced_from": {pr.market: pr.origin(k) for pr in prs},
                    **({} if group(W["cards"][k[0]], k[0]) in prs[0].table else {"new": True})})
    return out


def list_row(W: dict, uuid: str, pid: str, page: tuple, groups: list, store: dict | None = None) -> dict:
    """The index row of an upcoming product that cannot be valued (no card contents yet): a list entry only."""
    p = W["sealed"][uuid]
    st = W["sets"].get(p.get("setCode")) or {}
    return {"id": pid, "name": p.get("name"), "set": p.get("setCode"), "set_name": st.get("name"),
            "category": p.get("category"), "kind": None,
            "status": "upcoming", "groups": groups, "markets": {},
            "upcoming": {"release": page[0], "stage": page[1], "priced": False,
                         **({"store": store} if store else {})}}
