"""Build schema 3 product data (docs/product-schema.md) for a list of sealed products.

    .venv\\Scripts\\python pipeline\\build_products.py                 # the 14 pilots of pipeline/verify/golden.json
    .venv\\Scripts\\python pipeline\\build_products.py --offline       # reuse pipeline/cache
    .venv\\Scripts\\python pipeline\\build_products.py mkm-play-booster-box <sealed uuid> ...
    .venv\\Scripts\\python pipeline\\build_products.py --fixture       # Quinn's offline fixture (no downloads)

Writes under data/out/: index.json, products/<id>.json, sets/<set>.json, history/<id>.jsonl, status.json.
Does not touch chk.json or history/chk.jsonl.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

import cm_guide
import history
import sources
from products import montecarlo as mc
from products import product as P
from products import world as Wd
from products.sealed_prices import FixtureSealedPrices, SealedPrices

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "pipeline" / "cache"
OUT = ROOT / "data" / "out"
GOLDEN = ROOT / "pipeline" / "verify" / "golden.json"
FIXTURE = ROOT / "pipeline" / "verify" / "fixtures" / "inputs.json"
MTGJSON = "https://mtgjson.com/api/v5"
FRESH_HOURS = 12      # a cached download younger than this is reused (the CHK build fetched it minutes earlier)


def peak_memory_mb() -> float | None:
    try:
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes

            class PMC(ctypes.Structure):
                _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                    (n, ctypes.c_size_t) for n in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                                                   "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                                                   "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]
            c = PMC()
            c.cb = ctypes.sizeof(PMC)
            k32 = ctypes.WinDLL("kernel32")
            k32.GetCurrentProcess.restype = wintypes.HANDLE
            fn = ctypes.WinDLL("psapi").GetProcessMemoryInfo
            fn.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
            if not fn(k32.GetCurrentProcess(), ctypes.byref(c), c.cb):
                return None
            return c.PeakWorkingSetSize / 2**20
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    except Exception:  # noqa: BLE001
        return None


def fetch(url: str, name: str, offline: bool) -> Path:
    path = CACHE / name
    fresh = path.exists() and time.time() - path.stat().st_mtime < FRESH_HOURS * 3600
    return sources.download(url, path, offline or fresh)


def load_fx(offline: bool) -> dict | None:
    try:
        path = fetch(sources.ECB_DAILY_URL, "ecb_eurofxref_daily.xml", offline)
        rate, day = sources.parse_ecb_usd(path.read_text(encoding="utf-8"))
        return {"usd_per_eur": rate, "date": day}
    except Exception as e:  # noqa: BLE001
        print(f"WARNING: ECB rate unavailable ({e}); missing prices are not converted")
        return None


def load_live(offline: bool):
    t0 = time.perf_counter()
    ap = fetch(f"{MTGJSON}/AllPrintings.json.xz", "AllPrintings.json.xz", offline)
    pt = fetch(f"{MTGJSON}/AllPricesToday.json.gz", "AllPricesToday.json.gz", offline)
    index = Wd.load_index(ap, CACHE)
    prices, pmeta = Wd.load_prices(pt)
    W = Wd.make_world(index, prices, pmeta, load_fx(offline))
    guide = None
    try:
        guide = cm_guide.load(fetch(cm_guide.GUIDE_URL, "cm_price_guide_1.json", offline))
    except Exception as e:  # noqa: BLE001 - optional (DECISIONS 50)
        print(f"WARNING: Cardmarket price guide unavailable ({e})")
    updated = None
    try:
        updated = fetch("https://tcgcsv.com/last-updated.txt", "tcgcsv_last_updated.txt", offline).read_text().strip()
    except Exception as e:  # noqa: BLE001
        print(f"WARNING: tcgcsv last-updated unavailable ({e})")
    sp = SealedPrices(W, guide, CACHE, offline, updated)
    return W, sp, guide, time.perf_counter() - t0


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


def dump(path: Path, obj) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    path.write_text(text, encoding="utf-8", newline="\n")
    return len(text.encode("utf-8"))


def r(x, nd=4):
    return None if x is None else round(float(x), nd)


def history_line(res: P.Result, W: dict, built: str) -> dict:
    d = res.doc
    mk = {}
    for m, x in d["markets"].items():
        if not x["shown"]:
            continue
        st = x.get("mc") or {}
        mk[m] = {"value": r(x["value"], 3), "sellable_by": {k: r(v, 3) for k, v in x["sellable_by"].items()},
                 "foil": r(x["foil_value"], 3), "median": r(st.get("median"), 2), "p10": r(st.get("p10"), 2),
                 "p90": r(st.get("p90"), 2), "pack_price": (x.get("pack_price") or {}).get("value"),
                 "priced": x["coverage"]["priced"], "converted": x["coverage"]["converted"],
                 "total": x["coverage"]["total"]}
        if st == {}:
            for k in ("median", "p10", "p90"):
                del mk[m][k]
    return {"date": W["snapshot"].get("prices_today_date") or built, "source": "daily",
            "usd_per_eur": W["snapshot"].get("ecb_usd_per_eur"), "markets": mk}


def index_row(res: P.Result) -> dict:
    d = res.doc
    mk = {}
    for m, x in d["markets"].items():
        pp = x.get("pack_price") or {}
        mk[m] = {"shown": x["shown"], "value": r(x["value"]) if x["shown"] else None,
                 "sellable_2": r(x["sellable_by"]["2"]) if x["shown"] else None,
                 "median": r((x.get("mc") or {}).get("median")) if x["shown"] else None,
                 "pack_price": pp.get("value"), "return": r(pp.get("return")) if x["shown"] else None,
                 "share_worth_more": r(pp.get("share_worth_more")) if x["shown"] else None}
    return {"id": d["id"], "name": d["name"], "set": d["set"]["code"], "category": d["category"], "kind": d["kind"],
            "status": d["status"], "markets": mk}


def set_tables(results: list[P.Result], W: dict, guide) -> dict:
    """sets/<set>.json: the card table of every key products of that set can contain (cross-set cards included)."""
    tables: dict[str, dict] = {}
    for res in results:
        if not res.keys:
            continue
        code = res.doc["set"]["code"].lower()
        t = tables.setdefault(code, {"schema": P.SCHEMA, "set": code.upper(), "cards": {}, "sheets": {}, "decks": {}})
        sheets, decks = P.structure(res.tree)
        t["sheets"].update(sheets)
        t["decks"].update(decks)
        for j, k in enumerate(res.keys):
            key = f"{k[0]}:{k[1]}"
            if key in t["cards"]:
                continue
            c = W["cards"][k[0]]
            row = {"name": c.get("name"), "number": c.get("number"), "set": c.get("setCode"),
                   "rarity": c.get("rarity"), "finish": k[1],
                   "scryfall_id": (c.get("identifiers") or {}).get("scryfallId"),
                   "price": {m: (None if np.isnan(res.prices[m][j]) else float(res.prices[m][j])) for m in res.prices},
                   "converted": {m: res.sources[m][j] == "converted" for m in res.sources}}
            mid = (c.get("identifiers") or {}).get("mcmId")
            if guide and mid and k[1] != "etched":
                g = cm_guide.card_entry(guide[1].get(int(mid)), k[1] == "foil")
                if g:
                    row["cm_guide"] = g
            t["cards"][key] = row
    return tables


def build(uuids: list[str], W: dict, sp, guide, out: Path, n: int, load_s: float, write_history: bool = True) -> dict:
    built = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    results, timings = [], {}
    for u in uuids:
        t = time.perf_counter()
        res = P.evaluate(W, u, sp, n=n)
        res.doc["sources"]["guide_date"] = guide[0].get("date") if guide else None
        res.seconds = time.perf_counter() - t
        timings[res.id] = round(res.seconds, 3)
        results.append(res)
        d = res.doc
        vals = "  ".join(f"{m[:3]} {x['value']:.2f}{'' if x['shown'] else ' (hidden)'}" for m, x in d["markets"].items())
        why = "; ".join(x["message"] for x in d["reasons"])
        print(f"{res.seconds:6.2f}s  {d['id']:52} {d['kind'] or '-':9} {d['status']:11} {vals} {why}")
    ids = [r_.id for r_ in results]
    if len(set(ids)) != len(ids):
        raise RuntimeError(f"duplicate product ids: {sorted({i for i in ids if ids.count(i) > 1})}")
    sizes: dict[str, list[int]] = {"products": [], "sets": [], "history_line": [], "index": [], "status": []}
    for res in results:
        sizes["products"].append(dump(out / "products" / f"{res.id}.json", res.doc))
        if write_history and res.doc["status"] == "ok":
            line = history_line(res, W, built)
            sizes["history_line"].append(len(json.dumps(line, separators=(",", ":"))) + 1)
            history.upsert(out / "history" / f"{res.id}.jsonl", line)
    for code, t in set_tables(results, W, guide).items():
        sizes["sets"].append(dump(out / "sets" / f"{code}.json", t))
    rows = [index_row(r_) for r_ in results]
    sizes["index"].append(dump(out / "index.json", {"schema": P.SCHEMA, "built": built, "products": rows}))
    status = {
        "schema": P.SCHEMA, "built": built,
        "mtgjson_version": W["snapshot"].get("mtgjson_version"), "prices_date": W["snapshot"].get("prices_today_date"),
        "fx": {"usd_per_eur": W["snapshot"].get("ecb_usd_per_eur"), "date": W["snapshot"].get("ecb_date")},
        "counts": {"products": len(results), "ok": sum(r_.doc["status"] == "ok" for r_ in results),
                   "quarantined": sum(r_.doc["status"] != "ok" for r_ in results),
                   "hidden_markets": sum(not x["shown"] for r_ in results for x in r_.doc["markets"].values())},
        "quarantined": [{"id": r_.id, "reasons": r_.doc["reasons"]} for r_ in results if r_.doc["status"] != "ok"],
        "hidden_markets": [{"id": r_.id, "market": m, "reasons": x["reasons"]}
                           for r_ in results for m, x in r_.doc["markets"].items() if not x["shown"]],
        "timings": {"load_s": round(load_s, 2), "products_s": timings},
        "peak_memory_mb": None, "sealed_price_errors": getattr(sp, "errors", []),
    }
    status["peak_memory_mb"] = r(peak_memory_mb(), 0)
    sizes["status"].append(dump(out / "status.json", status))
    ev_s = [r_.seconds for r_ in results]
    print(f"load {load_s:.1f}s; products {sum(ev_s):.1f}s (max {max(ev_s):.2f}s, median {float(np.median(ev_s)):.2f}s); "
          f"peak memory {status['peak_memory_mb']} MB; tcgcsv requests {getattr(sp, 'requests', 0)}")
    for k, v in sizes.items():
        if v:
            print(f"  {k:13} n={len(v):3}  max {max(v) / 1024:7.1f} KB  total {sum(v) / 1024:8.1f} KB")
    return {"results": results, "status": status, "sizes": sizes}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("products", nargs="*", help="product ids, sealed uuids or golden pilot keys (default: pilots)")
    ap.add_argument("--offline", action="store_true", help="reuse pipeline/cache, no downloads")
    ap.add_argument("--fixture", action="store_true", help="use pipeline/verify/fixtures/inputs.json")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--n", type=int, default=mc.N)
    a = ap.parse_args(argv)
    if a.fixture:
        t0 = time.perf_counter()
        W = Wd.load_fixture(FIXTURE)
        sp, guide, load_s = FixtureSealedPrices(W), None, time.perf_counter() - t0
    else:
        W, sp, guide, load_s = load_live(a.offline)
    build(resolve(W, a.products), W, sp, guide, a.out, a.n, load_s, write_history=not a.fixture)
    return 0


if __name__ == "__main__":
    sys.exit(main())
