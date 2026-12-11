"""Build schema 3 product data (docs/product-schema.md) for a list of sealed products.

    .venv\\Scripts\\python pipeline\\build_products.py                 # the 14 pilots of pipeline/verify/golden.json
    .venv\\Scripts\\python pipeline\\build_products.py --offline       # reuse pipeline/cache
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
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

import cm_guide
import history
import sources
from safe_name import safe_stem
from products import montecarlo as mc
from products import price_sanity
from products import product as P
from products import spikes
from products import world as Wd
from products.sealed_prices import FixtureSealedPrices, SealedPrices

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "pipeline" / "cache"
OUT = ROOT / "data" / "out"
GOLDEN = ROOT / "pipeline" / "verify" / "golden.json"
FIXTURE = ROOT / "pipeline" / "verify" / "fixtures" / "inputs.json"
MTGJSON = "https://mtgjson.com/api/v5"
FRESH_HOURS = 12      # a cached download younger than this is reused (e.g. the pilot build fetched it minutes earlier)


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


def load_fx(offline: bool, quiet: bool = False) -> dict | None:
    try:
        path = fetch(sources.ECB_DAILY_URL, "ecb_eurofxref_daily.xml", offline)
        rate, day = sources.parse_ecb_usd(path.read_text(encoding="utf-8"))
        return {"usd_per_eur": rate, "date": day}
    except Exception as e:  # noqa: BLE001
        if not quiet:
            print(f"WARNING: ECB rate unavailable ({e}); missing prices are not converted")
        return None


def load_live(offline: bool, quiet: bool = False):
    t0 = time.perf_counter()
    ap = fetch(f"{MTGJSON}/AllPrintings.json.xz", "AllPrintings.json.xz", offline)
    pt = fetch(f"{MTGJSON}/AllPricesToday.json.gz", "AllPricesToday.json.gz", offline)
    index = Wd.load_index(ap, CACHE)
    prices, pmeta = Wd.load_prices(pt)
    W = Wd.make_world(index, prices, pmeta, load_fx(offline, quiet))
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
    spikes.apply(W, {"cardmarket": spikes.cm_signals(W, guide[1] if guide else {}),   # DECISIONS 113, before valuing
                     "tcgplayer": spikes.tcg_signals(W, sp.card_rows())})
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
                 # DECISIONS 99: every bulk threshold, so lists can follow the reader's setting (0 = "value")
                 **{f"sellable_{t}": r(x["sellable_by"].get(t)) if x["shown"] else None for t in ("1", "2", "5")},
                 "median": r((x.get("mc") or {}).get("median")) if x["shown"] else None,
                 "pack_price": pp.get("value"), "return": r(pp.get("return")) if x["shown"] else None,
                 "share_worth_more": r(pp.get("share_worth_more")) if x["shown"] else None}
        if x.get("pack_price_not_used"):   # DECISIONS 87: the sealed price exists but fails a sanity rule
            mk[m]["price_not_used"] = x["pack_price_not_used"]["code"]
        if pp.get("warning"):              # DECISIONS 107: the price is used, with a warning
            mk[m]["price_warning"] = pp["warning"]["code"]
    row = {"id": d["id"], "name": d["name"], "set": d["set"]["code"], "category": d["category"], "kind": d["kind"],
           "status": d["status"], "markets": mk}
    if d.get("to_check"):                  # DECISIONS 108: codes only, each once
        row["to_check"] = list(dict.fromkeys(t["code"] for t in d["to_check"]))
    return row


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


def _set_context(W, sp, guide, out: Path, n: int, write_history: bool, built: str) -> None:
    _CTX.update(W=W, sp=sp, guide=guide, out=out, n=n, write_history=write_history, built=built)


def _init_worker(source: str, out: Path, n: int, write_history: bool, built: str) -> None:
    """Spawned worker (Windows): load the same inputs from the cache the main process has just filled."""
    if source == "fixture":
        W = Wd.load_fixture(FIXTURE)
        sp, guide = FixtureSealedPrices(W), None
    else:
        W, sp, guide, _ = load_live(offline=True, quiet=True)
    _set_context(W, sp, guide, out, n, write_history, built)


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
    W, guide = C["W"], C["guide"]
    t = time.perf_counter()
    res = P.evaluate(W, uuid, C["sp"], n=C["n"], pid=pid)
    res.doc["sources"]["guide_date"] = guide[0].get("date") if guide else None
    res.seconds = time.perf_counter() - t
    d = res.doc
    if parts:
        d["parts"] = parts
    size = dump(C["out"] / "products" / f"{safe_stem(pid)}.json", d)
    hist = line = None
    if C["write_history"] and d["status"] == "ok":
        line = history_line(res, W, C["built"])
        hist = len(json.dumps(line, separators=(",", ":"))) + 1
        history.upsert(C["out"] / "history" / f"{safe_stem(pid)}.jsonl", line)
    part = None
    if res.keys:
        sheets, decks = P.structure(res.tree)
        part = {"keys": res.keys, "prices": res.prices, "sources": res.sources, "sheets": sheets, "decks": decks}
    vals = "  ".join(f"{m[:3]} {x['value']:.2f}{'' if x['shown'] else ' (hidden)'}" for m, x in d["markets"].items())
    return {"uuid": uuid, "id": pid, "name": d["name"], "set": d["set"]["code"], "status": d["status"],
            "kind": d["kind"], "reasons": d["reasons"], "index_row": index_row(res), "to_check": [t["code"] for t in d.get("to_check") or []],
            "hidden": [{"market": m, "reasons": x["reasons"]} for m, x in d["markets"].items() if not x["shown"]],
            "prices_not_used": [{"market": m, "code": x["pack_price_not_used"]["code"],
                                 "value": x["pack_price_not_used"]["value"]}
                                for m, x in d["markets"].items() if x.get("pack_price_not_used")],
            "price_warnings": [{"market": m, "code": x["pack_price"]["warning"]["code"], "value": x["pack_price"]["value"]}
                               for m, x in d["markets"].items() if (x.get("pack_price") or {}).get("warning")],
            "line": f"{res.seconds:6.2f}s  {pid:52} {d['kind'] or '-':9} {d['status']:11} {vals} "
                    f"{'; '.join(x['message'] for x in d['reasons'])}",
            "parts_check": {"name": d["name"], "parts": [(q["count"], q["id"]) for q in parts or []], "fx": W["snapshot"].get("ecb_usd_per_eur"),
                            "prices": {m: (x.get("pack_price") or {}).get("value") for m, x in d["markets"].items()},
                            "values": {m: x.get("value") for m, x in d["markets"].items()}},
            "history_line": line,
            "seconds": res.seconds, "product_bytes": size, "history_bytes": hist, "part": part,
            "pid": os.getpid(), "peak_mb": peak_memory_mb()}


def apply_parts_rule(rows: list[dict], out: Path) -> int:
    """DECISIONS 97: after every product is written, a container priced under half of its sealed parts (and under its
    cards' value) loses that price: its product file, index row, history line and not-used list are updated."""
    hits = price_sanity.check_parts({x["id"]: x["parts_check"] for x in rows if x.get("parts_check")})
    n = 0
    for x in rows:
        verdict = hits.get(x["id"])
        if not verdict:
            continue
        path = out / "products" / f"{safe_stem(x['id'])}.json"
        d = json.loads(path.read_text(encoding="utf-8"))
        for m, v in verdict.items():
            mk = d["markets"][m]
            mk["pack_price_not_used"] = {**price_sanity.raw_fields(mk["pack_price"]), **v}
            mk["pack_price"] = None
            x["parts_check"]["prices"][m] = None       # for the "to check" flag (108): no longer a used price
            x["price_warnings"] = [w for w in x.get("price_warnings", []) if w["market"] != m]
            x["prices_not_used"].append({"market": m, "code": v["code"], "value": mk["pack_price_not_used"]["value"]})
            if x.get("history_line") and m in x["history_line"]["markets"]:
                x["history_line"]["markets"][m]["pack_price"] = None
            n += 1
        x["product_bytes"] = dump(path, d)
        x["index_row"] = index_row(P.Result(x["id"], d))
        if x.get("history_line"):
            history.upsert(out / "history" / f"{safe_stem(x['id'])}.jsonl", x["history_line"])
    return n


def apply_to_check(rows: list[dict], out: Path) -> int:
    """DECISIONS 108, 114: after the parts rule, the price-based "to check" entries are added to the product's top-level
    `to_check` list (product file and index row); no price changes. -> number of products with a price-based flag."""
    hits = price_sanity.price_flags({x["id"]: x["parts_check"] for x in rows if x.get("parts_check")})
    for x in rows:
        flags = hits.get(x["id"])
        if not flags:
            continue
        path = out / "products" / f"{safe_stem(x['id'])}.json"
        d = json.loads(path.read_text(encoding="utf-8"))
        d["to_check"] = d.get("to_check", []) + flags     # after the engine's own (foreign_language)
        x["to_check"] = [t["code"] for t in d["to_check"]]
        x["product_bytes"] = dump(path, d)
        x["index_row"] = index_row(P.Result(x["id"], d))
    return len(hits)


# --- card table and set structure -----------------------------------------------------------------------------------
SHARD = 2   # leading characters of the card key (a lowercase uuid) that name its shard


def shard_of(key: str) -> str:
    return key[:SHARD]


def shop_ids(card: dict, finish: str) -> dict:
    """The card's shop ids for links (DECISIONS 111): `mcm` (Cardmarket) and `tcg` (TCGplayer; its etched product for
    an etched finish). Missing ids are left out."""
    ids = card.get("identifiers") or {}
    tcg = (ids.get("tcgplayerEtchedProductId") if finish == "etched" else None) or ids.get("tcgplayerProductId")
    return {f: v for f, v in (("mcm", ids.get("mcmId")), ("tcg", tcg)) if v}


class SetTables:
    """cards/<xx>.json: ONE card table for every card any product can contain, split into 256 files by the first two
    characters of the card key (`<uuid>:<finish>`) so each file stays small enough to publish (DECISIONS 79).
    sets/<set>.json: the sheets and decks of that set's products, whose entries are card keys into the table.
    Lean rows: the finish is in the key, `converted` appears only when there is something to say, nulls are left out.
    Dropped in v0.7 prep because nothing reads them: `scryfall_id` (card links use the Cardmarket id `mcm`) and `cm_guide` (a
    per-card price-agreement check of the retired CHK pipeline, DECISIONS 110)."""

    def __init__(self, W: dict, guide=None):
        self.W = W
        self.cards: dict[str, dict] = {}
        self.sets: dict[str, dict] = {}

    def add(self, set_code: str, part: dict) -> None:
        code = set_code.lower()
        t = self.sets.setdefault(code, {"schema": P.SCHEMA, "set": code.upper(), "sheets": {}, "decks": {}})
        t["sheets"].update(part["sheets"])
        t["decks"].update(part["decks"])
        cards = self.cards
        pr = part["prices"]
        for j, k in enumerate(part["keys"]):
            key = f"{k[0]}:{k[1]}"
            if key in cards:
                continue
            c = self.W["cards"][k[0]]
            row = {"name": c.get("name"), "number": c.get("number"), "set": c.get("setCode"),
                   "rarity": c.get("rarity"), **shop_ids(c, k[1])}
            row = {f: v for f, v in row.items() if v is not None}
            row["price"] = {m: (None if np.isnan(pr[m][j]) else float(pr[m][j])) for m in pr}
            conv = [m for m in part["sources"] if part["sources"][m][j] == "converted"]
            if conv:
                row["converted"] = conv
            sp = {m: x[key] for m, x in (self.W.get("spikes") or {}).items() if key in x}
            if sp:                            # DECISIONS 113: the market's price disagreed with its own signals
                row["spike"] = sp
            cards[key] = row

    def write(self, out: Path) -> tuple[dict[str, int], dict[str, int]]:
        sizes = {f"sets/{safe_stem(c)}.json": dump(out / "sets" / f"{safe_stem(c)}.json", t)
                 for c, t in sorted(self.sets.items())}
        shards: dict[str, dict] = {}
        for key in sorted(self.cards):
            shards.setdefault(shard_of(key), {})[key] = self.cards[key]
        card_sizes = {f"cards/{sh}.json": dump(out / "cards" / f"{sh}.json", {"schema": P.SCHEMA, "cards": rows})
                      for sh, rows in sorted(shards.items())}
        return sizes, card_sizes


def read_card_table(out: Path) -> dict[str, dict]:
    """All card rows of an output folder as one dict (the shards put back together)."""
    rows: dict[str, dict] = {}
    for f in sorted((out / "cards").glob("*.json")):
        rows.update(json.loads(f.read_text(encoding="utf-8"))["cards"])
    return rows


# --- the build ------------------------------------------------------------------------------------------------------
HEAVY_FIRST = {"booster_case": 0, "bundle_case": 0, "limited_aid_case": 0, "box_set": 1, "booster_box": 1,
               "bundle": 2, "prerelease_kit": 2}


def _pool(workers: int, source: str, W, sp, guide, out: Path, n: int, write_history: bool, built: str):
    if sys.platform != "win32" and "fork" in mp.get_all_start_methods():
        _set_context(W, sp, guide, out, n, write_history, built)   # forked workers share the loaded inputs
        return mp.get_context("fork").Pool(workers)
    return mp.get_context("spawn").Pool(workers, initializer=_init_worker,
                                        initargs=(source, out, n, write_history, built))


def build(uuids: list[str], W: dict, sp, guide, out: Path, n: int, load_s: float, write_history: bool = True,
          workers: int = 1, source: str = "live", verbose: bool = True) -> dict:
    t_wall = time.perf_counter()
    built = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    skipped, todo = [], []
    for u in uuids:
        why = P.skip_reason(W, u)
        if why:
            p = W["sealed"][u]
            skipped.append({"uuid": u, "name": p.get("name"), "set": p.get("setCode"), "category": p.get("category"),
                            "reason": why})
        else:
            todo.append(u)
    ids = product_ids(W, todo)
    order = {u: i for i, u in enumerate(todo)}

    t = time.perf_counter()
    groups = sp.prefetch([W["sealed"][u] for u in todo]) if hasattr(sp, "prefetch") else 0
    prefetch_s = time.perf_counter() - t
    if groups:
        print(f"tcgcsv: {groups} groups ready in {prefetch_s:.1f}s ({getattr(sp, 'requests', 0)} requests)")

    tasks = [(u, ids[u], sealed_parts(W, u, ids)) for u in todo]
    tables = SetTables(W, guide)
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
        with _pool(workers, source, W, sp, guide, out, n, write_history, built) as pool:
            for x in pool.imap_unordered(evaluate_one, tasks, chunksize=1):
                take(x)
    else:
        _set_context(W, sp, guide, out, n, write_history, built)
        for tk in tasks:
            take(evaluate_one(tk))
    rows.sort(key=lambda x: order[x["uuid"]])
    parts_not_used = apply_parts_rule(rows, out)
    if parts_not_used:
        print(f"price_below_parts (DECISIONS 97): {parts_not_used} sealed prices not used")
    n_check = apply_to_check(rows, out)
    if n_check:
        print(f"to check (DECISIONS 108, 114): {n_check} products with a price-based flag")

    sizes: dict[str, dict[str, int]] = {"products": {}, "sets": {}, "cards": {}, "history_line": {}, "index": {}, "status": {}}
    for x in rows:
        sizes["products"][f"products/{safe_stem(x['id'])}.json"] = x["product_bytes"]
        if x["history_bytes"]:
            sizes["history_line"][f"history/{safe_stem(x['id'])}.jsonl"] = x["history_bytes"]
    sizes["sets"], sizes["cards"] = tables.write(out)
    sizes["index"]["index.json"] = dump(out / "index.json", {"schema": P.SCHEMA, "built": built,
                                                             "products": [x["index_row"] for x in rows]})

    def by_code(items):
        c = Counter(items)
        return dict(sorted(c.items(), key=lambda kv: (-kv[1], kv[0])))

    quarantined = [x for x in rows if x["status"] != "ok"]
    hidden = [{"id": x["id"], **h} for x in rows for h in x["hidden"]]
    not_used = [{"id": x["id"], **u} for x in rows for u in x.get("prices_not_used", [])]
    warnings = [{"id": x["id"], **u} for x in rows for u in x.get("price_warnings", [])]
    to_check = [{"id": x["id"], "name": x["name"], "set": x["set"], "codes": list(dict.fromkeys(x["to_check"]))}
                for x in rows if x.get("to_check")]
    ev_s = [x["seconds"] for x in rows] or [0.0]
    main_peak = peak_memory_mb()
    status = {
        "schema": P.SCHEMA, "built": built,
        "mtgjson_version": W["snapshot"].get("mtgjson_version"), "prices_date": W["snapshot"].get("prices_today_date"),
        "fx": {"usd_per_eur": W["snapshot"].get("ecb_usd_per_eur"), "date": W["snapshot"].get("ecb_date")},
        "counts": {"requested": len(uuids), "skipped": len(skipped), "evaluated": len(rows),
                   "ok": len(rows) - len(quarantined), "quarantined": len(quarantined), "hidden_markets": len(hidden),
                   "prices_not_used": len(not_used), "price_warnings": len(warnings), "to_check": len(to_check),
                   "card_price_spikes": sum(len(x) for x in (W.get("spikes") or {}).values())},
        "counts_by_reason": {
            "quarantined": by_code(x["reasons"][0]["code"] for x in quarantined),
            "skipped": by_code(s["reason"]["code"] for s in skipped),
            "hidden_markets": by_code(h["reasons"][0]["code"] for h in hidden if h["reasons"]),
            "prices_not_used": by_code(u["code"] for u in not_used),
            "price_warnings": by_code(u["code"] for u in warnings),
            "card_price_spikes": by_code(f"{m}_{s['dir']}" for m, x in (W.get("spikes") or {}).items() for s in x.values()),
        },
        "quarantined": [{"id": x["id"], "name": x["name"], "set": x["set"], "reasons": x["reasons"]}
                        for x in quarantined],
        "hidden_markets": hidden,
        "prices_not_used": not_used,
        "price_warnings": warnings,
        "to_check": to_check,
        "skipped": skipped,
        "repaired_text_fields": W.get("repaired_text", 0),
        "timings": {"load_s": round(load_s, 2), "tcgcsv_s": round(prefetch_s, 2),
                    "products_wall_s": round(time.perf_counter() - t_wall, 1), "products_cpu_s": round(sum(ev_s), 1),
                    "median_s": round(float(np.median(ev_s)), 3), "p95_s": round(float(np.percentile(ev_s, 95)), 3), "max_s": round(max(ev_s), 3), "workers": workers,
                    "slowest": [{"id": x["id"], "s": round(x["seconds"], 2)}
                                for x in sorted(rows, key=lambda x: -x["seconds"])[:20]]},
        "peak_memory_mb": {"main": r(main_peak, 0), "worker_max": r(max(peaks.values()), 0) if peaks else None,
                           "all_processes": r((main_peak or 0) + sum(peaks.values()), 0)},
        "sealed_price_errors": getattr(sp, "errors", []), "tcgcsv_requests": getattr(sp, "requests", 0),
    }
    sizes["status"]["status.json"] = dump(out / "status.json", status)
    tm, pm = status["timings"], status["peak_memory_mb"]
    print(f"load {load_s:.1f}s; tcgcsv {prefetch_s:.1f}s; products {tm['products_wall_s']}s wall, {tm['products_cpu_s']}s "
          f"in evaluation (median {tm['median_s']}s, p95 {tm['p95_s']}s, max {tm['max_s']}s), {workers} worker(s); peak memory "
          f"{pm['main']} MB main, {pm['worker_max']} MB per worker, {pm['all_processes']} MB all")
    print(f"evaluated {len(rows)}: ok {status['counts']['ok']}, quarantined {len(quarantined)} "
          f"{status['counts_by_reason']['quarantined']}; skipped {len(skipped)} {status['counts_by_reason']['skipped']}; "
          f"hidden markets {len(hidden)} {status['counts_by_reason']['hidden_markets']}")
    total = 0
    for k, v in sizes.items():
        if v:
            total += sum(v.values())
            print(f"  {k:13} n={len(v):5}  max {max(v.values()) / 1024:8.1f} KB  total {sum(v.values()) / 2**20:8.2f} MB")
    print(f"  total written {total / 2**20:.1f} MB (history: one line per product)")
    flat = [(b, f) for v in sizes.values() for f, b in v.items()]
    print("  biggest: " + ", ".join(f"{f} {b / 1024:.0f} KB" for b, f in sorted(flat, reverse=True)[:10]))
    return {"rows": rows, "status": status, "sizes": sizes}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("products", nargs="*", help="product ids, sealed uuids or golden pilot keys (default: pilots)")
    ap.add_argument("--all", action="store_true", help="every MTGJSON sealed product (skipped ones go to status.json)")
    ap.add_argument("--offline", action="store_true", help="reuse pipeline/cache, no downloads")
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
        sp, guide, load_s = FixtureSealedPrices(W), None, time.perf_counter() - t0
    else:
        W, sp, guide, load_s = load_live(a.offline)
    if a.all and a.products:
        raise SystemExit("--all takes no product list")
    uuids = list(W["sealed"]) if a.all else resolve(W, a.products)
    workers = a.workers if a.workers is not None else ((os.cpu_count() or 1) if a.all else 1)
    build(uuids, W, sp, guide, a.out, a.n, load_s, write_history=not a.fixture, workers=max(1, workers),
          source="fixture" if a.fixture else "live", verbose=not a.quiet)
    return 0


if __name__ == "__main__":
    sys.exit(main())
