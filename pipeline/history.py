"""Daily history files, one JSON object per line (JSON Lines), sorted by date: data/out/history/<id>.jsonl.

Each market's figures go into the line of ITS OWN price date (DECISIONS 120: the Cardmarket guide's date, the tcgcsv
date), not the day the build ran: a build that sees no new prices for a market replaces that market's entry instead of
adding a fake new day, and a line may hold one market only. Writing is idempotent per (market, date). Lines carry
"source": "daily"; CHK booster pack lines before 2026-12-10 carry "backfill" (reconstructed once from MTGJSON's 90-day
price file by the retired CHK pipeline, DECISIONS 110; the site marks them). Lines before DECISIONS 120 hold both
markets at MTGJSON's one price date.
"""

from __future__ import annotations

import json
from pathlib import Path


def read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def merge(rows: list[dict], snap: dict) -> list[dict]:
    """snap: {dates: {market: date}, source, usd_per_eur, markets}. A market with a date and no figures (hidden) is
    removed from that date's line."""
    by_date = {r["date"]: r for r in rows}
    for m, day in snap["dates"].items():
        if not day or (day not in by_date and m not in snap["markets"]):
            continue
        old = by_date.get(day, {})
        mk = {k: v for k, v in (old.get("markets") or {}).items() if k != m}
        if m in snap["markets"]:
            mk[m] = snap["markets"][m]
        by_date[day] = {"date": day, "source": snap["source"], "usd_per_eur": snap.get("usd_per_eur"),
                        "markets": dict(sorted(mk.items()))}
    return [by_date[d] for d in sorted(by_date)]


def write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows), encoding="utf-8", newline="\n")


def upsert(path: Path, snap: dict) -> list[dict]:
    """Add snap to the history file: each market into its own date's line, replacing that market there."""
    rows = merge(read(path), snap)
    write(path, rows)
    return rows
