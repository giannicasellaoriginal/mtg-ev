"""Official sealed prices of upcoming products (DECISIONS 122) from the store pages named in
pipeline/official_prices.csv (data: one row per MTGJSON sealed uuid, US and EU store page URL, who added it and when).

For each row whose product is upcoming, each page is read with one plain GET per UTC day (the project's User-Agent,
MIN_GAP_S apart, cached in pipeline/cache): the schema.org Offer `price` and `priceCurrency` of its JSON-LD. The US
page gives TCGplayer's official price (USD), the EU page Cardmarket's (EUR); a page that fails, has no price or the
wrong currency gives none that day, never a guess. Return = (value - official price) / official price, at every bulk
threshold. Every row's store pages are published as the product's store links (U4), read or not.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import time
import urllib.request
from pathlib import Path

import sources

from . import upcoming
from .pricer import CURRENCY

MAPPING = Path(__file__).resolve().parent.parent / "official_prices.csv"
COLUMNS = ("uuid", "us_url", "eu_url", "added_by", "added_on")
URL_MARKET = {"us_url": "tcgplayer", "eu_url": "cardmarket"}
MIN_GAP_S = 1.0
_LD = re.compile(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', re.S | re.I)


def load_rows(path: Path = MAPPING) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if rows and tuple(rows[0]) != COLUMNS:
        raise ValueError(f"{path.name}: columns must be {COLUMNS}")
    return rows


def _offers(node):
    """Every dict with a `price` under a schema.org Offer (`offers` may be one offer or a list)."""
    if isinstance(node, list):
        for x in node:
            yield from _offers(x)
    elif isinstance(node, dict):
        if "price" in node and "priceCurrency" in node:
            yield node
        for v in node.values():
            yield from _offers(v)


def parse_price(html: str) -> tuple[float, str] | None:
    """(price, currency) of the page's JSON-LD offer; None when there is none or offers disagree."""
    found = set()
    for block in _LD.findall(html):
        try:
            data = json.loads(block, strict=False)
        except ValueError:
            continue
        for o in _offers(data):
            try:
                price = float(o["price"])
            except (TypeError, ValueError):
                continue
            if price > 0:
                found.add((price, str(o["priceCurrency"]).upper()))
    return found.pop() if len(found) == 1 else None


class OfficialPrices:
    """Reads the pages of the mapping file's upcoming products; `entries` = {uuid: {"store": {market: url},
    "prices": {market: official price}}} for every row."""

    def __init__(self, W: dict, cache: Path, offline: bool, today: str, path: Path = MAPPING):
        self.W, self.cache, self.offline, self.today = W, cache, offline, today
        self.rows = load_rows(path) if path.exists() else []
        self.entries = {r["uuid"]: {"store": {m: (r.get(c) or "").strip() for c, m in URL_MARKET.items()
                                              if (r.get(c) or "").strip()}, "prices": {}} for r in self.rows}
        self.errors: list[str] = []
        self.requests = 0
        self._last = 0.0

    def _page(self, url: str) -> tuple[str, str]:
        """(html, UTC day read): today's cached copy, else one GET; offline: the cached copy of any day."""
        path = self.cache / f"official_{hashlib.sha1(url.encode()).hexdigest()[:16]}.html"
        day = time.strftime("%Y-%m-%d", time.gmtime(path.stat().st_mtime)) if path.exists() else None
        if day != self.today and not (self.offline and day):
            if self.offline:
                raise FileNotFoundError("not cached (offline)")
            wait = MIN_GAP_S - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            req = urllib.request.Request(url, headers={"User-Agent": sources.USER_AGENT})
            try:
                with urllib.request.urlopen(req, timeout=60, context=sources._SSL) as r:
                    data = r.read()
            finally:
                self._last = time.monotonic()
                self.requests += 1
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            day = self.today
        return path.read_bytes().decode("utf-8", errors="replace"), day

    def read(self) -> None:
        for row in self.rows:
            p = self.W["sealed"].get(row["uuid"])
            if not p or not upcoming.release_if_upcoming(self.W, p, self.today):
                continue                    # past its release date (or unknown): not read
            for col, m in URL_MARKET.items():
                url = (row.get(col) or "").strip()
                if not url:
                    continue
                try:
                    html, day = self._page(url)
                    got = parse_price(html)
                    if got is None:
                        raise ValueError("no schema.org price on the page")
                    if got[1] != CURRENCY[m]:
                        raise ValueError(f"currency {got[1]}, expected {CURRENCY[m]}")
                    self.entries[row["uuid"]]["prices"][m] = {"value": got[0], "currency": got[1],
                                                              "source_url": url, "date": day}
                except Exception as e:  # noqa: BLE001 - no official price that day
                    self.errors.append(f"official price {row['uuid']} {col}: {e}")

    def get(self, uuid: str) -> dict:
        return self.entries.get(uuid, {}).get("prices", {})


def apply(doc: dict, entry: dict) -> None:
    """Put the store links and each market's official price, with its return on the market's value at every bulk
    threshold, into an upcoming product document."""
    if not doc.get("upcoming"):
        return
    if entry.get("store"):
        doc["upcoming"]["store"] = entry["store"]
    for m, op in entry.get("prices", {}).items():
        mk = doc["markets"].get(m) if doc["status"] == "ok" else None
        if mk:
            by = {t: (v - op["value"]) / op["value"] for t, v in mk["sellable_by"].items()}
            mk["official_price"] = {**op, "return": by["0"], "return_by": by}
