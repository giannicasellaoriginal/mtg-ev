"""Cardmarket's public price guide (one JSON file per game per day; MTG = price_guide_1.json).

Per product it gives `trend` (the Price Trend), `avg1` / `avg7` / `avg30` (average sale price over the last 1 / 7 /
30 days), `avg`, `low`, and the same with a `-foil` suffix; no sale or listing counts. The engine reads it for card
prices (products/card_prices.py, DECISIONS 120), sealed prices (products/sealed_prices.py) and card price outliers
(products/spikes.py, DECISIONS 113).
"""

from __future__ import annotations

import json
from pathlib import Path

GUIDE_URL = "https://downloads.s3.cardmarket.com/productCatalog/priceGuide/price_guide_1.json"


def load(path: Path) -> tuple[dict, dict[int, dict]]:
    """-> (meta {version, created_at, date}, rows by idProduct)."""
    d = json.loads(path.read_text(encoding="utf-8"))
    created = d.get("createdAt", "")
    meta = {"version": d.get("version"), "created_at": created, "date": created[:10] or None}
    return meta, {int(r["idProduct"]): r for r in d["priceGuides"]}
