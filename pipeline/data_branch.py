"""Stage the full `build_products.py --all` output for the orphan `data` branch, and write the small run summary
that main keeps for the site's /status/ page (DECISIONS 78).

    python pipeline/data_branch.py seed  <all_out>     # before --all: copy the pilots' history from data/out
    python pipeline/data_branch.py slim  <all_out> [<dest>]  # after --all: write data/out/status_all.json (or <dest>)
    python pipeline/data_branch.py sample <base> <out>  # preview-data.yml: print the ids of the sample <base> (written
                                                       # by site/scripts/fetch-data.mjs) and of every upcoming product
                                                       # (cached inputs), and copy their history to <out>

The data branch holds <all_out> as is (index.json, products/, sets/, cards/, history/, status.json): the complete
pipeline output in one tree.
"""

from __future__ import annotations

import contextlib
import json
import shutil
import sys
from pathlib import Path

from safe_name import safe_stem

ROOT = Path(__file__).resolve().parent.parent
MAIN_OUT = ROOT / "data" / "out"
STATUS_ALL = MAIN_OUT / "status_all.json"
KEEP = ("schema", "built", "mtgjson_version", "prices_date", "prices_dates", "sources", "fx", "counts",
        "counts_by_reason", "quarantined", "prices_not_used",
        "to_check",
        "repaired_text_fields", "timings", "peak_memory_mb", "tcgcsv_requests")
# Files of the retired CHK-only pipeline (DECISIONS 110), still in older data-branch trees: never carried forward.
RETIRED = ("chk.json", "history/chk.jsonl", "history/cm_guide_chk.jsonl")


def seed(all_out: Path, main_out: Path = MAIN_OUT) -> None:
    """Main's history files are authoritative for the pilots; the data branch's (already extracted into
    all_out/history) keep every other product's past days."""
    (all_out / "history").mkdir(parents=True, exist_ok=True)
    for f in (main_out / "history").glob("*.jsonl"):
        shutil.copyfile(f, all_out / "history" / f.name)
    for name in RETIRED:
        (all_out / name).unlink(missing_ok=True)


def upcoming_ids() -> list[str]:
    """Product ids of every upcoming product of the world (DECISIONS 121), which main's data may not hold yet."""
    from inputs import CACHE, load_live
    from products import product as P
    from products import upcoming

    with contextlib.redirect_stdout(sys.stderr):   # stdout carries the ids only
        W, _, _ = load_live(offline=CACHE.is_dir(), quiet=True)   # a cold cache (new branch) downloads, as the build will
    today = upcoming.today_utc()
    return [P.product_id(W, u) for u, p in W["sealed"].items() if upcoming.page_stage(W, p, today)]


def sample(base: Path, out: Path, extra: list[str] = ()) -> list[str]:
    """A branch preview values only the sample's products (DECISIONS 96) and `extra`; past days come from `base`."""
    ids = [p["id"] for p in json.loads((base / "index.json").read_text(encoding="utf-8"))["products"]]
    ids = list(dict.fromkeys(ids + list(extra)))
    (out / "history").mkdir(parents=True, exist_ok=True)
    for i in ids:
        f = base / "history" / f"{safe_stem(i)}.jsonl"
        if f.exists():
            shutil.copyfile(f, out / "history" / f.name)
    return ids


def slim(status: dict) -> dict:
    """The --all status without the long lists the site doesn't show (skipped products, hidden markets: counts
    only) and with the 5 slowest products instead of 20."""
    s = {k: status[k] for k in KEEP if k in status}
    s["timings"] = {**status["timings"], "slowest": status["timings"].get("slowest", [])[:5]}
    s["sealed_price_errors"] = len(status.get("sealed_price_errors", []))
    return s


def main(argv: list[str]) -> int:
    n = {"seed": (2,), "slim": (2, 3), "sample": (3,)}.get(argv[0] if argv else "", ())
    if len(argv) not in n:
        raise SystemExit(__doc__)
    all_out = Path(argv[1])
    if argv[0] == "seed":
        seed(all_out)
    elif argv[0] == "sample":
        print("\n".join(sample(all_out, Path(argv[2]), upcoming_ids())))
    else:
        dest = Path(argv[2]) if len(argv) == 3 else STATUS_ALL
        status = json.loads((all_out / "status.json").read_text(encoding="utf-8"))
        text = json.dumps(slim(status), separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        dest.write_text(text, encoding="utf-8", newline="\n")
        print(f"{dest}: {len(text.encode())} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
