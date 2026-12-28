"""Build schema 3 product data (docs/product-schema.md) for a list of sealed products.

    .venv\\Scripts\\python pipeline\\build_products.py                 # the 14 pilots of pipeline/verify/golden.json
    .venv\\Scripts\\python pipeline\\build_products.py --offline       # reuse pipeline/cache (and the saved world, inputs.py)
    .venv\\Scripts\\python pipeline\\build_products.py mkm-play-booster-box <sealed uuid> ...
    .venv\\Scripts\\python pipeline\\build_products.py --fixture       # Quinn's offline fixture (no downloads)
    .venv\\Scripts\\python pipeline\\build_products.py --all --quiet # every sealed product, all cores

Writes under data/out/: index.json, products/<id>.json, sets/<set>.json (sheets, decks), cards/<xx>.json (the card
table), history/<id>.jsonl, status.json. File names that Windows reserves (con, aux, ...) get a `_` (safe_name.py).
With --all, products outside the scope (online products, products
with nothing that holds cards) get no file; status.json lists them with their reason (DECISIONS 77).
"""

from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import history
from build_output import SetTables, dump, history_line, index_row
from build_rules import apply_parts_rule, apply_to_check
from build_status import log_sources, peak_memory_mb, print_summary, status_doc
from inputs import CACHE, load_live
from safe_name import safe_stem
from products import montecarlo as mc
from products import official_prices, upcoming
from products import product as P
from products import rules
from products import world as Wd
from products.groups import groups_of
from products.tree_doc import structure
from products.sealed_prices import FixtureSealedPrices

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "out"
GOLDEN = ROOT / "pipeline" / "verify" / "golden.json"
FIXTURE = ROOT / "pipeline" / "verify" / "fixtures" / "inputs.json"


def pilot_uuids() -> list[str]:
    g = json.loads(GOLDEN.read_text(encoding="utf-8"))
    return [row["sealed_uuid"] for row in g["products"].values()]


def resolve(W: dict, wanted: list[str]) -> list[str]:
    """Product ids, sealed uuids or golden pilot keys -> sealed uuids."""
    if not wanted:
        return pilot_uuids()
    g = json.loads(GOLDEN.read_text(encoding="utf-8"))["products"]
    by_id = {}
    for u in W["sealed"]:
        by_id.setdefault(P.product_id(W, u), u)
    out = []
    for w in wanted:
        if w in W["sealed"]:
            out.append(w)
        elif w in g:
            out.append(g[w]["sealed_uuid"])
        elif w in by_id:
            out.append(by_id[w])
        else:
            raise SystemExit(f"unknown product: {w}")
    return out



def product_ids(W: dict, uuids: list[str]) -> dict[str, str]:
    """uuid -> product id. Ids that two products would share get the uuid's first 8 characters appended (none today)."""
    ids = {u: P.product_id(W, u) for u in uuids}
    seen: dict[str, list[str]] = {}
    for u, i in ids.items():
        seen.setdefault(i, []).append(u)
    for i, us in seen.items():
        if len(us) > 1:
            print(f"WARNING: {len(us)} products share the id {i}; a uuid suffix is added")
            for u in us:
                ids[u] = f"{i}-{u[:8]}"
    if len(set(ids.values())) != len(ids):
        raise RuntimeError("duplicate product ids after disambiguation")
    return ids


# --- one product: runs in the main process or in a worker process -------------------------------------------------
_CTX: dict = {}


def _set_context(W, sp, out: Path, n: int, write_history: bool, built: str, official: dict) -> None:
    _CTX.update(W=W, sp=sp, out=out, n=n, write_history=write_history, built=built, official=official)


def _init_worker(source: str, out: Path, n: int, write_history: bool, built: str, official: dict) -> None:
    """Spawned worker (Windows): load the same inputs from the cache the main process has just filled."""
    if source == "fixture":
        W = Wd.load_fixture(FIXTURE)
        sp = FixtureSealedPrices(W)
    else:
        W, sp, _ = load_live(offline=True, quiet=True)
    _set_context(W, sp, out, n, write_history, built, official)


def sealed_parts(W: dict, uuid: str, ids: dict) -> list[dict]:
    """The sealed products this one contains directly (MTGJSON `contents.sealed`): [{"count", "id"}]; id is None for a
    part that is not evaluated (then the parts rule of DECISIONS 97 skips this product)."""
    return [{"count": it.get("count", 1), "id": ids.get(it.get("uuid"))}
            for it in ((W["sealed"].get(uuid) or {}).get("contents") or {}).get("sealed", [])]


def evaluate_one(task: tuple) -> dict:
    """Evaluate one product, write products/<id>.json (and its history line); return what the main process needs."""
    uuid, pid = task[:2]
    parts = task[2] if len(task) > 2 else None
    C = _CTX
    W = C["W"]
    t = time.perf_counter()
    res = P.evaluate(W, uuid, C["sp"], n=C["n"], pid=pid, today=C["built"])
    res.seconds = time.perf_counter() - t
    d = res.doc
    official_prices.apply(d, C["official"].get(uuid, {}))   # DECISIONS 122
    if parts:
        d["parts"] = parts
    size = dump(C["out"] / "products" / f"{safe_stem(pid)}.json", d)
    hist = line = None
    if C["write_history"] and d["status"] == "ok":
        line = history_line(res, W)
        hist = len(json.dumps(line, separators=(",", ":"))) + 1
        history.upsert(C["out"] / "history" / f"{safe_stem(pid)}.jsonl", line)
    part = None
    if res.keys:
        sheets, decks = structure(res.tree)
        part = {"keys": res.keys, "prices": res.prices, "sources": res.sources, "sheets": sheets, "decks": decks,
                "origins": res.origins}
    vals = "  ".join(f"{m[:3]} {x['value']:.2f}{'' if x['shown'] else ' (hidden)'}" for m, x in d["markets"].items())
    return {"uuid": uuid, "id": pid, "name": d["name"], "set": d["set"]["code"], "status": d["status"],
            "kind": d["kind"], "reasons": d["reasons"], "index_row": index_row(res), "to_check": [t["code"] for t in d.get("to_check") or []],
            "hidden": [{"market": m, "reasons": x["reasons"]} for m, x in d["markets"].items() if not x["shown"]],
            "prices_not_used": [{"market": m, "code": x["pack_price_not_used"]["code"],
                                 "value": x["pack_price_not_used"]["value"]}
                                for m, x in d["markets"].items() if x.get("pack_price_not_used")],
            "line": f"{res.seconds:6.2f}s  {pid:52} {d['kind'] or '-':9} {d['status']:11} {vals} "
                    f"{'; '.join(x['message'] for x in d['reasons'])}",
            "parts_check": {"name": d["name"], "parts": [(q["count"], q["id"]) for q in parts or []], "fx": W["snapshot"].get("ecb_usd_per_eur"),
                            "prices": {m: (x.get("pack_price") or {}).get("value") for m, x in d["markets"].items()},
                            "values": {m: x.get("value") for m, x in d["markets"].items()}},
            "history_line": line,
            "seconds": res.seconds, "product_bytes": size, "history_bytes": hist, "part": part,
            "pid": os.getpid(), "peak_mb": peak_memory_mb()}



# --- the build ------------------------------------------------------------------------------------------------------
HEAVY_FIRST = {"booster_case": 0, "bundle_case": 0, "limited_aid_case": 0, "box_set": 1, "booster_box": 1,
               "bundle": 2, "prerelease_kit": 2}


def _pool(workers: int, source: str, W, sp, out: Path, n: int, write_history: bool, built: str, official: dict):
    if sys.platform != "win32" and "fork" in mp.get_all_start_methods():
        _set_context(W, sp, out, n, write_history, built, official)   # forked workers share the loaded inputs
        return mp.get_context("fork").Pool(workers)
    return mp.get_context("spawn").Pool(workers, initializer=_init_worker,
                                        initargs=(source, out, n, write_history, built, official))


def _split_skipped(W: dict, uuids: list[str]) -> tuple[list, list]:
    skipped, todo = [], []
    for u in uuids:
        why = P.skip_reason(W, u)
        if why:
            p = W["sealed"][u]
            skipped.append({"uuid": u, "name": p.get("name"), "set": p.get("setCode"), "category": p.get("category"),
                            "reason": why})
        else:
            todo.append(u)
    return skipped, todo


def _run_tasks(tasks: list, W: dict, sp, out: Path, n: int, write_history: bool, built: str, official: dict,
               workers: int, source: str, verbose: bool, tables: SetTables, t_wall: float) -> tuple[list, dict]:
    rows: list[dict] = []
    peaks: dict[int, float] = {}

    def take(x: dict) -> None:
        part = x.pop("part")
        if part:
            tables.add(x["set"], part)
        if x["peak_mb"] and x["pid"] != os.getpid():
            peaks[x["pid"]] = max(peaks.get(x["pid"], 0.0), x["peak_mb"])
        rows.append(x)
        if verbose:
            print(x["line"], flush=True)
        elif len(rows) % 250 == 0:
            print(f"  {len(rows)}/{len(tasks)} products, {time.perf_counter() - t_wall:.0f}s", flush=True)

    if workers > 1 and len(tasks) > 1:
        tasks.sort(key=lambda tk: HEAVY_FIRST.get(W["sealed"][tk[0]].get("category"), 9))
        with _pool(workers, source, W, sp, out, n, write_history, built, official) as pool:
            for x in pool.imap_unordered(evaluate_one, tasks, chunksize=1):
                take(x)
    else:
        _set_context(W, sp, out, n, write_history, built, official)
        for tk in tasks:
            take(evaluate_one(tk))
    return rows, peaks


def upcoming_listed(W: dict, skipped: list, built: str) -> list[tuple]:
    """(uuid, (release, stage), groups) of the products on the upcoming page with no card contents: list entries only
    (DECISIONS 121)."""
    out = []
    for s in skipped:
        p = W["sealed"][s["uuid"]]
        page = upcoming.page_stage(W, p, built)
        if page and s["reason"]["code"] == "no_card_contents":
            st = W["sets"].get(p["setCode"]) or {}
            out.append((s["uuid"], page, groups_of({**p, "set": {"type": st.get("type")}})))
    return out


def _write_outputs(rows: list, listed: list, tables: SetTables, out: Path, built: str, W: dict) -> dict:
    """Sets, card table, index and rules.json; -> bytes written per file, by kind."""
    sizes: dict[str, dict[str, int]] = {"products": {}, "sets": {}, "cards": {}, "history_line": {}, "index": {}, "status": {}}
    for x in rows:
        sizes["products"][f"products/{safe_stem(x['id'])}.json"] = x["product_bytes"]
        if x["history_bytes"]:
            sizes["history_line"][f"history/{safe_stem(x['id'])}.jsonl"] = x["history_bytes"]
    sizes["sets"], sizes["cards"] = tables.write(out)
    sizes["index"]["index.json"] = dump(out / "index.json", {"schema": P.SCHEMA, "built": built,
                                                             "prices_dates": P.prices_dates(W),   # DECISIONS 120
                                                             "products": [x["index_row"] for x in rows] + listed})
    sizes["index"]["rules.json"] = dump(out / "rules.json", rules.doc())   # thresholds and code labels for the site
    return sizes


def build(uuids: list[str], W: dict, sp, out: Path, n: int, load_s: float, write_history: bool = True,
          workers: int = 1, source: str = "live", verbose: bool = True, log: bool = False) -> dict:
    t_wall = time.perf_counter()
    built = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    skipped, todo = _split_skipped(W, uuids)
    listed = upcoming_listed(W, skipped, built)
    ids = product_ids(W, todo + [u for u, _, _ in listed])
    order = {u: i for i, u in enumerate(todo)}

    t = time.perf_counter()
    groups = sp.prefetch([W["sealed"][u] for u in todo]) if hasattr(sp, "prefetch") else 0
    prefetch_s = time.perf_counter() - t
    if groups:
        print(f"tcgcsv: {groups} groups ready in {prefetch_s:.1f}s ({getattr(sp, 'requests', 0)} requests)")

    official = official_prices.OfficialPrices(W, CACHE, source != "live" or sp.offline, built)
    official.read()                       # DECISIONS 122: before the workers start
    tasks = [(u, ids[u], sealed_parts(W, u, ids)) for u in todo]
    tables = SetTables(W)
    rows, peaks = _run_tasks(tasks, W, sp, out, n, write_history, built, official.entries, workers, source, verbose,
                             tables, t_wall)
    rows.sort(key=lambda x: order[x["uuid"]])
    parts_not_used = apply_parts_rule(rows, out)
    if parts_not_used:
        print(f"price_below_parts (DECISIONS 97): {parts_not_used} sealed prices not used")
    n_check = apply_to_check(rows, out)
    if n_check:
        print(f"to check (DECISIONS 108, 114): {n_check} products with a price-based flag")

    listed_rows = [upcoming.list_row(W, u, ids[u], page, g, official.entries.get(u, {}).get("store"))
                   for u, page, g in listed]
    sizes = _write_outputs(rows, listed_rows, tables, out, built, W)
    status = status_doc(rows, skipped, W, sp, len(uuids), built, load_s, prefetch_s, t_wall, workers, peaks)
    status["counts"]["upcoming"] = {"valued": sum(1 for x in rows if x["index_row"].get("upcoming")),
                                    "listed": len(listed_rows)}
    status["official_price_errors"] = official.errors
    up_with_uuid = [(x["uuid"], x["index_row"]) for x in rows if x["index_row"].get("upcoming")] + list(
        zip((u for u, _, _ in listed), listed_rows))
    status["missing_official_prices"] = sorted(
        [{"id": r["id"], "name": r["name"], "uuid": u, "release": r["upcoming"]["release"],
          "stage": r["upcoming"]["stage"]}
         for u, r in up_with_uuid if "secret_lair" in (r.get("groups") or []) and u not in official.entries],
        key=lambda x: (x["release"], x["name"]),
    )
    sizes["status"]["status.json"] = dump(out / "status.json", status)
    if log:                                # the data branch's build only (--all)
        log_sources(out, status)
    print_summary(status, sizes, load_s, prefetch_s, workers)
    return {"rows": rows, "status": status, "sizes": sizes}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("products", nargs="*", help="product ids, sealed uuids or golden pilot keys (default: pilots)")
    ap.add_argument("--all", action="store_true", help="every MTGJSON sealed product (skipped ones go to status.json)")
    ap.add_argument("--offline", action="store_true", help="reuse pipeline/cache and its saved world, no downloads")
    ap.add_argument("--fixture", action="store_true", help="use pipeline/verify/fixtures/inputs.json")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--n", type=int, default=mc.N)
    ap.add_argument("--workers", type=int, default=None,
                    help="worker processes (default: all cores with --all, else 1)")
    ap.add_argument("--quiet", action="store_true", help="a progress line every 250 products instead of one per product")
    a = ap.parse_args(argv)
    if a.fixture:
        t0 = time.perf_counter()
        W = Wd.load_fixture(FIXTURE)
        sp, load_s = FixtureSealedPrices(W), time.perf_counter() - t0
    else:
        W, sp, load_s = load_live(a.offline)
    if a.all and a.products:
        raise SystemExit("--all takes no product list")
    uuids = list(W["sealed"]) if a.all else resolve(W, a.products)
    workers = a.workers if a.workers is not None else ((os.cpu_count() or 1) if a.all else 1)
    build(uuids, W, sp, a.out, a.n, load_s, write_history=not a.fixture, workers=max(1, workers),
          source="fixture" if a.fixture else "live", verbose=not a.quiet, log=a.all)
    return 0


if __name__ == "__main__":
    sys.exit(main())
