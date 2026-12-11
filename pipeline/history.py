"""Daily history files, one JSON object per line (JSON Lines), sorted by date: data/out/history/<id>.jsonl.

Each line is keyed by its PRICE date, not by the day the build ran, so a day on which MTGJSON publishes no new prices
replaces its line instead of adding a fake new day. Writing is idempotent per date. Lines carry "source": "daily";
CHK booster pack lines before 2026-12-10 carry "backfill" (reconstructed once from MTGJSON's 90-day price file by the
retired CHK pipeline, DECISIONS 110; the site marks them).
"""

from __future__ import annotations

import json
from pathlib import Path


def read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def merge(rows: list[dict], snap: dict) -> list[dict]:
    by_date = {r["date"]: r for r in rows}
    by_date[snap["date"]] = snap
    return [by_date[d] for d in sorted(by_date)]


def write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows), encoding="utf-8", newline="\n")


def upsert(path: Path, snap: dict) -> list[dict]:
    """Add snap to the history file. Same date: replaced."""
    rows = merge(read(path), snap)
    write(path, rows)
    return rows
