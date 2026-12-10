"""Market price of the sealed booster itself, so the site can say whether opening one pays.

- Cardmarket: the same daily price guide used for the cards (Price Trend of the sealed product, by its mcmId).
- TCGplayer: tcgcsv.com, a free daily mirror of TCGplayer's catalogue prices (Market Price, by tcgplayerProductId).
  Its FAQ asks for a custom User-Agent and at most one sync a day; we make 2 requests a day.

Both are optional: on any failure the market's pack_price is None and the site shows nothing.
"""

from __future__ import annotations

import json
from pathlib import Path

import sources

TCGCSV_BASE = "https://tcgcsv.com/tcgplayer/1"  # category 1 = Magic


def find_pack(set_data: dict, booster_type: str) -> dict | None:
    """The set's sealed booster pack of this booster type (MTGJSON sealedProduct), or None."""
    for p in set_data.get("sealedProduct", []):
        if p.get("category") == "booster_pack" and p.get("subtype") == booster_type:
            return p
    return None


def cardmarket_price(pack: dict, guide_rows: dict[int, dict], guide_date: str | None) -> dict | None:
    mid = (pack.get("identifiers") or {}).get("mcmId")
    row = guide_rows.get(int(mid)) if mid else None
    if not row or not row.get("trend"):
        return None
    return {
        "value": row["trend"], "measure": "Price Trend", "low": row.get("low"), "avg": row.get("avg"),
        "avg30": row.get("avg30"), "date": guide_date, "product": pack["name"], "product_id": int(mid),
        "source": "Cardmarket price guide", "source_url": "https://www.cardmarket.com/en/Magic/Products/Search?searchString="
        + pack["name"].replace(" ", "+"),
    }


def tcgplayer_price(pack: dict, prices_json: dict, updated: str | None) -> dict | None:
    pid = (pack.get("identifiers") or {}).get("tcgplayerProductId")
    if not pid:
        return None
    for r in prices_json.get("results", []):
        if r.get("productId") == int(pid) and r.get("subTypeName", "Normal") == "Normal":
            if not r.get("marketPrice"):
                return None
            return {
                "value": r["marketPrice"], "measure": "Market Price", "low": r.get("lowPrice"), "mid": r.get("midPrice"),
                "date": (updated or "")[:10] or None, "product": pack["name"], "product_id": int(pid),
                "source": "TCGplayer via tcgcsv.com", "source_url": f"https://www.tcgplayer.com/product/{pid}",
            }
    return None


def load(set_data: dict, booster_type: str, guide: tuple[dict, dict[int, dict]] | None, cache: Path, offline: bool) -> dict:
    """-> {"cardmarket": {...} | None, "tcgplayer": {...} | None}."""
    out: dict = {"cardmarket": None, "tcgplayer": None}
    set_data = set_data.get("data", set_data)  # MTGJSON set files wrap the set in "data"
    pack = find_pack(set_data, booster_type)
    if not pack:
        return out
    if guide:
        out["cardmarket"] = cardmarket_price(pack, guide[1], guide[0].get("date"))
    gid = set_data.get("tcgplayerGroupId")
    if gid:
        try:
            p = sources.download(f"{TCGCSV_BASE}/{gid}/prices", cache / f"tcgcsv_{gid}_prices.json", offline)
            u = sources.download("https://tcgcsv.com/last-updated.txt", cache / "tcgcsv_last_updated.txt", offline)
            out["tcgplayer"] = tcgplayer_price(pack, json.loads(p.read_text(encoding="utf-8")), u.read_text().strip())
        except Exception as e:  # noqa: BLE001 - optional input
            print(f"WARNING: TCGplayer sealed price unavailable ({e})")
    return out
