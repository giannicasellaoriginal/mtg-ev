"""Daily price-history snapshots, one JSON object per line (JSON Lines), sorted by date.

Writing is idempotent per date: running the build twice on the same day replaces that
day's line instead of adding a second one.
"""

from __future__ import annotations

import json
from pathlib import Path

SNAPSHOT_FIELDS = ("ev_full", "ev_ex_bulk", "median", "p10", "p90", "prices_as_of")


def snapshot(data: dict) -> dict:
    """Compact summary of one build (the full output of build_data.build)."""
    return {
        "date": data["generated_at"][:10],
        "mtgjson_version": data["sources"]["mtgjson_version"],
        "markets": {
            k: {
                "currency": m["currency"],
                "ev_full": round(m["ev_full"], 4),
                "ev_ex_bulk": round(m["ev_ex_bulk"], 4),
                "median": round(m["mc"]["median"], 4),
                "p10": round(m["mc"]["p10"], 4),
                "p90": round(m["mc"]["p90"], 4),
                "prices_as_of": m["prices_as_of"],
            }
            for k, m in data["markets"].items()
        },
    }


def read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def upsert(path: Path, snap: dict) -> list[dict]:
    """Add snap to the history file, replacing any existing entry with the same date."""
    rows = {r["date"]: r for r in read(path)}
    rows[snap["date"]] = snap
    ordered = [rows[d] for d in sorted(rows)]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in ordered), encoding="utf-8", newline="\n")
    return ordered
