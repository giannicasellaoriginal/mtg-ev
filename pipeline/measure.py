"""Measure a candidate rule: what it changes against the rules in force, on every product, without writing output.

    .venv/Scripts/python.exe pipeline/measure.py --set price_sanity.MAX_PRICE_PER_VALUE=4
    .venv/Scripts/python.exe pipeline/measure.py --set spikes.AWAY_FROM_LOW=4 --set product.HIDE_SHARE=0.2
    .venv/Scripts/python.exe pipeline/measure.py --set product.HIDE_SHARE=0.2 mkm-play-booster-box ...

`--set` names a constant of a `products/` module (any Python literal). Only `price_sanity` constants: the sealed-price
rules are re-applied to written product documents (`--docs <out folder>`, default the `data` branch). Any other
constant, or `--engine`: every product is revalued twice from the saved world (inputs.py), exact values only (no
simulation, so no z_check), on at most 3 workers. Prints the counts per change (status, shown market, not-used /
warning / to-check code), the product markets whose value moves by more than 1%, and 3 examples per change.
"""

from __future__ import annotations

import argparse
import ast
import importlib
import io
import json
import multiprocessing as mp
import subprocess
import sys
import tarfile
import time
from collections import Counter
from pathlib import Path

import build_products as B
from inputs import ROOT, load_live
from products import product as P
from products import price_sanity as S

WORKERS = 3            # the PC's limit for whole-data runs (root CLAUDE.md)
VALUE_MOVE = 0.01      # a product market's value moving by more than this share is counted
EXAMPLES = 3


def overrides(pairs: list[str]) -> dict:
    """["module.NAME=literal"] -> {"module.NAME": value}; the constant must exist."""
    out = {}
    for s in pairs:
        name, _, lit = s.partition("=")
        mod, _, const = name.strip().partition(".")
        if not hasattr(importlib.import_module(f"products.{mod}"), const):
            raise SystemExit(f"unknown constant: products.{name}")
        out[name.strip()] = ast.literal_eval(lit.strip())
    return out


def apply(settings: dict) -> None:
    for name, v in settings.items():
        mod, _, const = name.partition(".")
        setattr(importlib.import_module(f"products.{mod}"), const, v)


def current(settings: dict) -> dict:
    return {n: getattr(importlib.import_module(f"products.{n.partition('.')[0]}"), n.partition(".")[2]) for n in settings}


# --- a product as what the rules read: status, and per market shown, value and raw sealed price ---------------------
def summary(doc: dict) -> dict:
    mk = {}
    for m, x in (doc.get("markets") or {}).items():
        pp = x.get("pack_price") or x.get("pack_price_not_used") or {}
        mk[m] = {"shown": x["shown"], "value": x["value"],
                 "raw": {k: pp[k] for k in ("value", "low", "avg") if k in pp} or None}
    return {"id": doc["id"], "name": doc.get("name"), "status": doc["status"],
            "reason": (doc.get("reasons") or [{}])[0].get("code"), "parts": doc.get("parts") or [],
            "fx": ((doc.get("sources") or {}).get("fx") or {}).get("usd_per_eur"), "markets": mk,
            "to_check": [t for t in doc.get("to_check") or [] if t["code"] in S.ENGINE_CODES]}


def judge(sums: list[dict]) -> dict:
    """The sealed-price rules in force (price_sanity's own document checks) -> id -> outcome."""
    docs = [{"id": s["id"], "name": s["name"], "parts": s["parts"], "to_check": s["to_check"],
             "sources": {"fx": {"usd_per_eur": s["fx"]}},
             "markets": {m: {"value": x["value"], "pack_price": x["raw"]} for m, x in s["markets"].items()}}
            for s in sums]
    verdict = S.check_docs(docs)
    for d in docs:
        not_used = S.split(verdict.get(d["id"], {}))[0]
        for m in not_used:
            d["markets"][m]["pack_price"] = None
    flags = S.to_check_docs(docs)
    out = {}
    for s in sums:
        v = verdict.get(s["id"], {})
        out[s["id"]] = {"status": s["status"], "reason": s["reason"],
                        "to_check": sorted({t["code"] for t in flags.get(s["id"], [])}),
                        "markets": {m: {"shown": x["shown"], "value": x["value"], "price": (x["raw"] or {}).get("value"),
                                        "not_used": v[m]["code"] if m in v and v[m]["code"] not in S.WARNING_CODES else None,
                                        "warning": v[m]["code"] if m in v and v[m]["code"] in S.WARNING_CODES else None}
                                    for m, x in s["markets"].items()}}
    return out


# --- the two ways to get summaries --------------------------------------------------------------------------------
def read_docs(folder: Path | None) -> list[dict]:
    if folder:
        return [json.loads(f.read_text(encoding="utf-8")) for f in sorted((folder / "products").glob("*.json"))]
    tar = subprocess.run(["git", "archive", "origin/data", "products"], cwd=ROOT, capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        return [json.load(t.extractfile(f)) for f in t.getmembers() if f.name.endswith(".json")]


_CTX: dict = {}


def _init(settings: dict) -> None:
    _CTX.clear()
    apply(settings)
    _CTX["W"], _CTX["sp"] = load_live(offline=True, quiet=True)[:2]


def _one(task: tuple) -> dict:
    uuid, pid, parts = task
    d = P.evaluate(_CTX["W"], uuid, _CTX["sp"], simulate=False, pid=pid).doc
    d["parts"] = parts
    return summary(d)


def engine_pass(settings: dict, tasks: list, workers: int) -> list[dict]:
    if workers == 1:
        _init(settings)
        return [_one(t) for t in tasks]
    with mp.get_context("spawn").Pool(workers, initializer=_init, initargs=(settings,)) as pool:
        return list(pool.imap_unordered(_one, tasks, chunksize=4))


def engine_tasks(wanted: list[str]) -> list[tuple]:
    W = load_live(offline=True, quiet=True)[0]
    uuids = B.resolve(W, wanted) if wanted else list(W["sealed"])
    todo = [u for u in uuids if not P.skip_reason(W, u)]
    ids = B.product_ids(W, todo)
    return [(u, ids[u], B.sealed_parts(W, u, ids)) for u in todo]


# --- the report ---------------------------------------------------------------------------------------------------
def changes(b: dict, a: dict) -> list[tuple[str, str]]:
    """One product before/after -> [(change, before -> after)]."""
    out = []
    if (b["status"], b["reason"]) != (a["status"], a["reason"]):
        out.append((f"status {b['status']} -> {a['status']}", f"{b['reason'] or '-'} -> {a['reason'] or '-'}"))
    for m in sorted(set(b["markets"]) | set(a["markets"])):
        x, y = b["markets"].get(m, {}), a["markets"].get(m, {})
        price = lambda z: S.money(m, z["price"]) if z.get("price") is not None else "-"   # noqa: E731
        val = lambda z: S.money(m, z["value"]) if z.get("value") is not None else "-"     # noqa: E731
        what = f"price {price(x)}, value {val(x)} -> {val(y)}"
        if x.get("shown") != y.get("shown"):
            out.append((f"{m} shown {x.get('shown')} -> {y.get('shown')}", what))
        for k in ("not_used", "warning"):
            if x.get(k) != y.get(k):
                out.append((f"{m} {k} {x.get(k) or '-'} -> {y.get(k) or '-'}", what))
        if x.get("value") and y.get("value") is not None and abs(y["value"] / x["value"] - 1) > VALUE_MOVE:
            out.append((f"{m} value moves > {VALUE_MOVE:.0%}", what))
    for c in sorted(set(b["to_check"]) ^ set(a["to_check"])):
        sign = "+" if c in a["to_check"] else "-"
        mk = "; ".join(f"{m} price {S.money(m, x['price']) if x['price'] is not None else '-'} value "
                       f"{S.money(m, x['value'])}" for m, x in a["markets"].items())
        out.append((f"to_check {sign}{c}", mk))
    return out


def totals(res: dict) -> Counter:
    c = Counter()
    for r in res.values():
        c[f"status {r['status']}" + (f" ({r['reason']})" if r["reason"] else "")] += 1
        c.update(f"to_check {t}" for t in r["to_check"])
        for m, x in r["markets"].items():
            c[f"{m} shown {x['shown']}"] += 1
            c.update(f"{m} {k} {x[k]}" for k in ("not_used", "warning") if x[k])
    return c


def report(before: dict, after: dict) -> None:
    tb, ta = totals(before), totals(after)
    print(f"\n{len(before)} products. Totals before -> after (changed only):")
    for k in sorted(set(tb) | set(ta)):
        if tb[k] != ta[k]:
            print(f"  {k:60} {tb[k]:6} -> {ta[k]:6}")
    seen: dict[str, list] = {}
    for pid in sorted(before):
        for key, what in changes(before[pid], after.get(pid, before[pid])):
            seen.setdefault(key, []).append(f"{pid}: {what}")
    print(f"\nChanges ({sum(len(v) for v in seen.values())} in {len(seen)} kinds):" if seen else "\nNo change.")
    for key, ex in sorted(seen.items(), key=lambda kv: -len(kv[1])):
        print(f"  {len(ex):6}  {key}")
        for e in ex[:EXAMPLES]:
            print(f"            {e}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("products", nargs="*", help="product ids (default: every product)")
    ap.add_argument("--set", action="append", default=[], metavar="MODULE.NAME=VALUE", help="a candidate constant")
    ap.add_argument("--docs", type=Path, help="output folder with products/ (default: the data branch)")
    ap.add_argument("--engine", action="store_true", help="revalue every product even for price_sanity constants")
    ap.add_argument("--workers", type=int, default=WORKERS, help=f"at most {WORKERS}")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    cand = overrides(a.set)
    if not cand:
        raise SystemExit("nothing to measure: give at least one --set")
    t0 = time.perf_counter()
    now = current(cand)
    if a.engine or any(not n.startswith("price_sanity.") for n in cand):
        tasks = engine_tasks(a.products)
        workers = max(1, min(a.workers, WORKERS, len(tasks)))
        print(f"revaluing {len(tasks)} products twice on {workers} worker(s)", flush=True)
        sums = {"before": engine_pass(now, tasks, workers), "after": engine_pass(cand, tasks, workers)}
    else:
        docs = read_docs(a.docs)
        sums = {"before": [summary(d) for d in docs if not a.products or d["id"] in a.products]}
        sums["after"] = sums["before"]
    apply(now)
    before = judge(sums["before"])
    apply(cand)
    after = judge(sums["after"])
    print("candidate: " + ", ".join(f"{n} {now[n]!r} -> {v!r}" for n, v in cand.items()))
    report(before, after)
    print(f"\n{time.perf_counter() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
