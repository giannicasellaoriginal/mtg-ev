"""Daily price-history snapshots, one JSON object per line (JSON Lines), sorted by date.

Each line is keyed by its PRICE date (the newest price date used), not by the day the build ran, so a day on which
MTGJSON publishes no new prices replaces its line instead of adding a fake new day. Writing is idempotent per date.

Lines carry "source": "daily" (written by the daily build) or "backfill" (reconstructed by backfill.py from
MTGJSON's 90-day price file). A backfilled line never replaces a daily one.
"""

from __future__ import annotations

import json
from pathlib import Path


def _foil(m: dict, sheet: str) -> bool:
    return any(sl["sheet"] == sheet and sl["foil"] for sl in m.get("slots", []))


def market_snapshot(m: dict) -> dict:
    return {
        "currency": m["currency"],
        "ev_full": round(m["ev_full"], 4),
        "ev_ex_bulk": round(m["ev_ex_bulk"], 4),
        # Part of the EV from the foil sheets (sum of the foil slots' contributions), full and excluding bulk.
        "ev_foil": round(sum(sl["contribution"] for sl in m.get("slots", []) if sl["foil"]), 4),
        "ev_foil_ex_bulk": round(sum(sl["contribution_ex_bulk"] for sl in m.get("slots", []) if sl["foil"]), 4),
        # The same two excl.-bulk figures at every threshold the site lets readers pick (keys: threshold as text).
        "ev_ex_bulk_by": {f"{v['threshold']:g}": round(v["ev_ex_bulk"], 4) for v in m.get("bulk_variants", [])},
        "ev_foil_ex_bulk_by": {
            f"{v['threshold']:g}": round(sum(x["contribution_ex_bulk"] for s2, x in v["slots"].items() if _foil(m, s2)), 4)
            for v in m.get("bulk_variants", [])
        },
        "median": round(m["mc"]["median"], 4),
        "p10": round(m["mc"]["p10"], 4),
        "p90": round(m["mc"]["p90"], 4),
        "prices_as_of": m["prices_as_of"],
        "priced": m["price_coverage"]["priced"],
        "converted": m["price_coverage"].get("converted", 0),
        "total": m["price_coverage"]["total"],
        # Market price of the sealed booster (None when unavailable).
        "pack_price": (m.get("pack_price") or {}).get("value"),
    }


def snapshot(data: dict, source: str = "daily", date: str | None = None) -> dict:
    """Compact summary of one build (the output of build_data.build or the backfill's equivalent)."""
    markets = {k: market_snapshot(m) for k, m in data["markets"].items()}
    price_dates = [m["prices_as_of"] for m in markets.values() if m["prices_as_of"]]
    return {
        "date": date or (max(price_dates) if price_dates else data["generated_at"][:10]),
        "source": source,
        "built": data["generated_at"][:10],
        "mtgjson_version": data["sources"]["mtgjson_version"],
        "usd_per_eur": (data["sources"].get("fx") or {}).get("usd_per_eur"),
        "markets": markets,
    }


def normalize(row: dict) -> dict:
    """Bring lines written before the price-date key (v0.2 first days) to the current format."""
    if "source" in row:
        return row
    price_dates = [m.get("prices_as_of") for m in row.get("markets", {}).values() if m.get("prices_as_of")]
    return {
        "date": max(price_dates) if price_dates else row["date"],
        "source": "daily",
        "built": row["date"],
        **{k: v for k, v in row.items() if k != "date"},
    }


def read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [normalize(r) for r in rows]


def merge(rows: list[dict], snap: dict) -> list[dict]:
    by_date = {r["date"]: r for r in rows}
    old = by_date.get(snap["date"])
    if not (old and old.get("source") == "daily" and snap.get("source") == "backfill"):
        by_date[snap["date"]] = snap
    return [by_date[d] for d in sorted(by_date)]


def write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows), encoding="utf-8", newline="\n")


def upsert(path: Path, snap: dict) -> list[dict]:
    """Add snap to the history file. Same date: replaced, except that backfill never replaces daily."""
    rows = merge(read(path), snap)
    write(path, rows)
    return rows
