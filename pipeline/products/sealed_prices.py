"""Market price of a sealed product (DECISIONS 61, generalised from pack_price.py).

- Cardmarket: the daily price guide's Price Trend for the product's `mcmId`.
- TCGplayer: tcgcsv.com Market Price (subType "Normal") for its `tcgplayerProductId`, in the tcgcsv group of the
  product's set (`tcgplayerGroupId`). One request per group, at least 100 ms apart, User-Agent below.

Both optional: None when unavailable. A market never borrows the other market's sealed price.
"""

from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

import sources

TCGCSV_BASE = "https://tcgcsv.com/tcgplayer/1"
USER_AGENT = "mtg-ev-pipeline/0.5"
MIN_GAP_S = 0.1


class SealedPrices:
    """Live sources: the Cardmarket guide (already loaded) and tcgcsv, fetched lazily per group."""

    def __init__(self, world: dict, guide: tuple[dict, dict] | None, cache: Path, offline: bool = False,
                 tcgcsv_updated: str | None = None):
        self.W, self.guide, self.cache, self.offline = world, guide, cache, offline
        self.groups: dict[int, dict | None] = {}
        self.updated = tcgcsv_updated
        self._last = 0.0
        self.requests = 0
        self.errors: list[str] = []

    def _group(self, gid: int) -> dict | None:
        if gid in self.groups:
            return self.groups[gid]
        path = self.cache / f"tcgcsv_{gid}_prices.json"
        rows = None
        try:
            if not (self.offline and path.exists()):
                wait = MIN_GAP_S - (time.monotonic() - self._last)
                if wait > 0:
                    time.sleep(wait)
                req = urllib.request.Request(f"{TCGCSV_BASE}/{gid}/prices", headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=60, context=sources._SSL) as r:
                    data = r.read()
                self._last = time.monotonic()
                self.requests += 1
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            d = json.loads(path.read_text(encoding="utf-8"))
            rows = {}
            for r in d.get("results", []):
                if r.get("subTypeName", "Normal") == "Normal":
                    rows[int(r["productId"])] = r
        except Exception as e:  # noqa: BLE001 - optional input
            self.errors.append(f"tcgcsv group {gid}: {e}")
        self.groups[gid] = rows
        return rows

    def get(self, product: dict, market: str) -> dict | None:
        ids = product.get("identifiers") or {}
        if market == "cardmarket":
            mid = ids.get("mcmId")
            if not mid or not self.guide:
                return None
            row = self.guide[1].get(int(mid))
            if not row or not row.get("trend"):
                return None
            return {"value": row["trend"], "measure": "Price Trend", "low": row.get("low"),
                    "date": self.guide[0].get("date"), "source": "Cardmarket price guide",
                    "source_url": f"https://www.cardmarket.com/en/Magic/Products?idProduct={int(mid)}"}
        tid = ids.get("tcgplayerProductId")
        gid = (self.W["sets"].get(product.get("setCode")) or {}).get("tcgplayerGroupId")
        if not tid or not gid:
            return None
        rows = self._group(int(gid))
        r = (rows or {}).get(int(tid))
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
            return {"value": row["trend"], "measure": "Price Trend", "low": row.get("low"),
                    "date": (self.W["snapshot"].get("cardmarket_guide_created_at") or "")[:10] or None,
                    "source": "Cardmarket price guide", "source_url": None}
        rows = [r for r in sp.get("tcgplayer", []) if r.get("subTypeName") == "Normal"]
        if not rows or not rows[0].get("marketPrice"):
            return None
        return {"value": rows[0]["marketPrice"], "measure": "Market Price", "low": rows[0].get("lowPrice"),
                "date": (self.W["snapshot"].get("tcgcsv_fetched_utc") or "")[:10] or None,
                "source": "TCGplayer via tcgcsv.com", "source_url": None}
