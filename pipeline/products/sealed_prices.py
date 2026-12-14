"""Market price of a sealed product (DECISIONS 61).

- Cardmarket: the daily price guide's Price Trend for the product's `mcmId`, with its `low` (lowest current offer)
  and `avg` (the guide's average price), which the sanity gate reads (DECISIONS 97).
- TCGplayer: tcgcsv.com Market Price (subType "Normal") for its `tcgplayerProductId`, in the tcgcsv group of the
  product's set (`tcgplayerGroupId`). One request per group and UTC day, at least 100 ms apart, User-Agent below.

Both optional: None when unavailable. A market never borrows the other market's sealed price.
"""

from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

import sources

TCGCSV_BASE = "https://tcgcsv.com/tcgplayer/1"
USER_AGENT = "mtg-ev-pipeline/0.6"
MIN_GAP_S = 0.1


class SealedPrices:
    """Live sources: the Cardmarket guide (already loaded) and tcgcsv, fetched lazily per group.

    A group's prices file is downloaded at most once per UTC day (the cached copy is reused after that), and never
    when offline. `prefetch` fetches every group a build needs up front, one request at a time.
    """

    def __init__(self, world: dict, guide: tuple[dict, dict] | None, cache: Path, offline: bool = False,
                 tcgcsv_updated: str | None = None):
        self.W, self.guide, self.cache, self.offline = world, guide, cache, offline
        self.groups: dict[int, dict | None] = {}
        self.updated = tcgcsv_updated
        self._last = 0.0
        self.requests = 0
        self.errors: list[str] = []

    def _fresh(self, path: Path) -> bool:
        if not path.exists():
            return False
        if self.offline:
            return True
        day = time.strftime("%Y-%m-%d", time.gmtime(path.stat().st_mtime))
        return day == time.strftime("%Y-%m-%d", time.gmtime())

    def _group(self, gid: int) -> dict | None:
        if gid in self.groups:
            return self.groups[gid]
        path = self.cache / f"tcgcsv_{gid}_prices.json"
        rows = None
        try:
            if not self._fresh(path):
                if self.offline:
                    raise FileNotFoundError(f"{path.name} not cached (offline)")
                wait = MIN_GAP_S - (time.monotonic() - self._last)
                if wait > 0:
                    time.sleep(wait)
                req = urllib.request.Request(f"{TCGCSV_BASE}/{gid}/prices", headers={"User-Agent": USER_AGENT})
                try:
                    with urllib.request.urlopen(req, timeout=60, context=sources._SSL) as r:
                        data = r.read()
                finally:
                    self._last = time.monotonic()
                    self.requests += 1
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_suffix(".part")
                tmp.write_bytes(data)
                tmp.replace(path)
            d = json.loads(path.read_text(encoding="utf-8"))
            rows = {(int(r["productId"]), r.get("subTypeName", "Normal")): r for r in d.get("results", [])}
        except Exception as e:  # noqa: BLE001 - optional input
            self.errors.append(f"tcgcsv group {gid}: {e}")
        self.groups[gid] = rows
        return rows

    def group_of(self, product: dict) -> int | None:
        ids = product.get("identifiers") or {}
        gid = (self.W["sets"].get(product.get("setCode")) or {}).get("tcgplayerGroupId")
        return int(gid) if ids.get("tcgplayerProductId") and gid else None

    def prefetch(self, products: list[dict]) -> int:
        """Load (download if needed) every tcgcsv group these products need; -> number of groups."""
        gids = sorted({g for g in (self.group_of(p) for p in products) if g is not None})
        for g in gids:
            self._group(g)
        return len(gids)

    def card_rows(self) -> dict:
        """Every tcgcsv row, by (productId, subType), of the groups of the sets whose cards have a TCGplayer price
        (the card signals of DECISIONS 113)."""
        sets = {(self.W["cards"].get(u) or {}).get("setCode") for u, r in self.W["prices"].items() if r.get("tcgplayer")}
        gids = sorted({int(g) for s in sets if (g := (self.W["sets"].get(s) or {}).get("tcgplayerGroupId"))})
        return {k: r for g in gids for k, r in (self._group(g) or {}).items()}

    def get(self, product: dict, market: str) -> dict | None:
        ids = product.get("identifiers") or {}
        if market == "cardmarket":
            mid = ids.get("mcmId")
            if not mid or not self.guide:
                return None
            row = self.guide[1].get(int(mid))
            if not row or not row.get("trend"):
                return None
            return {"value": row["trend"], "measure": "Price Trend", "low": row.get("low"), "avg": row.get("avg"),
                    "date": self.guide[0].get("date"), "source": "Cardmarket price guide",
                    "source_url": f"https://www.cardmarket.com/en/Magic/Products?idProduct={int(mid)}"}
        tid = ids.get("tcgplayerProductId")
        gid = self.group_of(product)
        if gid is None:
            return None
        rows = self._group(gid)
        r = (rows or {}).get((int(tid), "Normal"))
        if not r or not r.get("marketPrice"):
            return None
        return {"value": r["marketPrice"], "measure": "Market Price", "low": r.get("lowPrice"),
                "date": (self.updated or "")[:10] or None, "source": "TCGplayer via tcgcsv.com",
                "source_url": f"https://www.tcgplayer.com/product/{int(tid)}"}


class FixtureSealedPrices:
    """Sealed prices from Quinn's fixture (same selection rules as the live sources)."""

    def __init__(self, world: dict):
        self.W = world

    def get(self, product: dict, market: str) -> dict | None:
        sp = self.W.get("sealed_prices", {}).get(product["uuid"], {})
        if market == "cardmarket":
            row = sp.get("cardmarket") or {}
            if not row.get("trend"):
                return None
            return {"value": row["trend"], "measure": "Price Trend", "low": row.get("low"), "avg": row.get("avg"),
                    "date": (self.W["snapshot"].get("cardmarket_guide_created_at") or "")[:10] or None,
                    "source": "Cardmarket price guide", "source_url": None}
        rows = [r for r in sp.get("tcgplayer", []) if r.get("subTypeName") == "Normal"]
        if not rows or not rows[0].get("marketPrice"):
            return None
        return {"value": rows[0]["marketPrice"], "measure": "Market Price", "low": rows[0].get("lowPrice"),
                "date": (self.W["snapshot"].get("tcgcsv_fetched_utc") or "")[:10] or None,
                "source": "TCGplayer via tcgcsv.com", "source_url": None}
