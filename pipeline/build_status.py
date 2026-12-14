"""status.json of a build and the run summary printed at its end (build_products.py)."""

from __future__ import annotations

import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from build_output import r
from products import product as P

SOURCES_LOG = "sources_log.jsonl"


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


def by_code(items) -> dict:
    c = Counter(items)
    return dict(sorted(c.items(), key=lambda kv: (-kv[1], kv[0])))


def status_doc(rows: list, skipped: list, W: dict, sp, n_requested: int, built: str, load_s: float, prefetch_s: float,
               t_wall: float, workers: int, peaks: dict) -> dict:
    quarantined = [x for x in rows if x["status"] != "ok"]
    hidden = [{"id": x["id"], **h} for x in rows for h in x["hidden"]]
    not_used = [{"id": x["id"], **u} for x in rows for u in x.get("prices_not_used", [])]
    warnings = [{"id": x["id"], **u} for x in rows for u in x.get("price_warnings", [])]
    to_check = [{"id": x["id"], "name": x["name"], "set": x["set"], "codes": list(dict.fromkeys(x["to_check"]))}
                for x in rows if x.get("to_check")]
    ev_s = [x["seconds"] for x in rows] or [0.0]
    main_peak = peak_memory_mb()
    return {
        "schema": P.SCHEMA, "built": built,
        "mtgjson_version": W["snapshot"].get("mtgjson_version"), "prices_date": P.prices_date(W),
        "prices_dates": P.prices_dates(W), "sources": W["snapshot"].get("sources"),   # DECISIONS 120
        "fx": {"usd_per_eur": W["snapshot"].get("ecb_usd_per_eur"), "date": W["snapshot"].get("ecb_date")},
        "counts": {"requested": n_requested, "skipped": len(skipped), "evaluated": len(rows),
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


def log_sources(out: Path, status: dict) -> None:
    """Append this build's source times to sources_log.jsonl (DECISIONS 120; kept on the data branch like history/)."""
    line = {"at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "prices_dates": status["prices_dates"],
            "sources": status["sources"]}
    with open(out / SOURCES_LOG, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(line, separators=(",", ":")) + "\n")


def print_summary(status: dict, sizes: dict, load_s: float, prefetch_s: float, workers: int) -> None:
    c = status["counts"]
    tm, pm = status["timings"], status["peak_memory_mb"]
    print(f"load {load_s:.1f}s; tcgcsv {prefetch_s:.1f}s; products {tm['products_wall_s']}s wall, {tm['products_cpu_s']}s "
          f"in evaluation (median {tm['median_s']}s, p95 {tm['p95_s']}s, max {tm['max_s']}s), {workers} worker(s); peak memory "
          f"{pm['main']} MB main, {pm['worker_max']} MB per worker, {pm['all_processes']} MB all")
    by = status["counts_by_reason"]
    print(f"evaluated {c['evaluated']}: ok {c['ok']}, quarantined {c['quarantined']} {by['quarantined']}; "
          f"skipped {c['skipped']} {by['skipped']}; hidden markets {c['hidden_markets']} {by['hidden_markets']}")
    total = 0
    for k, v in sizes.items():
        if v:
            total += sum(v.values())
            print(f"  {k:13} n={len(v):5}  max {max(v.values()) / 1024:8.1f} KB  total {sum(v.values()) / 2**20:8.2f} MB")
    print(f"  total written {total / 2**20:.1f} MB (history: one line per product)")
    flat = [(b, f) for v in sizes.values() for f, b in v.items()]
    print("  biggest: " + ", ".join(f"{f} {b / 1024:.0f} KB" for b, f in sorted(flat, reverse=True)[:10]))
