"""The build's inputs: MTGJSON (contents), ECB rate, Cardmarket guide and tcgcsv files (card and sealed prices,
DECISIONS 120), downloaded or from pipeline/cache, loaded into the world `W`, the sealed prices and the guide, card
TCGplayer price outliers replaced (DECISIONS 113). W["snapshot"] holds each market's price date and every source's own time.

The loaded inputs (before the outlier rule, so its constants can still be changed) are saved once as a pickle, keyed
on the size and mtime of every input file and of the loader code; an offline run reuses it while the key matches.
"""

from __future__ import annotations

import os
import pickle
import time
from pathlib import Path

import cm_guide
import sources
from products import card_prices, spikes
from products import world as Wd
from products.sealed_prices import SealedPrices

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "pipeline" / "cache"
SAVED = CACHE / "world.pickle"
MTGJSON = "https://mtgjson.com/api/v5"
FRESH_HOURS = 12      # a cached download younger than this is reused (e.g. the pilot build fetched it minutes earlier)
LOADER_CODE = ("inputs.py", "cm_guide.py", "sources.py", "products/world.py", "products/sealed_prices.py",
               "products/card_prices.py")
TCGCSV_UPDATED = "https://tcgcsv.com/last-updated.txt"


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


def input_key() -> list:
    """Size and mtime of every input file in the cache and of the loader code: the saved world's key."""
    files = sorted(p for p in CACHE.iterdir() if p.is_file() and p.suffix in (".xz", ".gz", ".json", ".xml", ".txt"))
    files += [ROOT / "pipeline" / f for f in LOADER_CODE]
    return [(str(p.relative_to(ROOT)), p.stat().st_size, p.stat().st_mtime_ns) for p in files]


def _markets(W: dict, guide: tuple, updated: str | None, offline: bool):
    """Card prices of each market whose file states its date; -> (sealed prices, tcgcsv rows). DECISIONS 120: an
    undated market is not used (no card or sealed price, none converted into the other market); none dated: fail."""
    cm_date, tcg_date = guide[0].get("date"), (updated or "")[:10]
    if not (cm_date or tcg_date):
        raise RuntimeError("no price file states its date (Cardmarket guide createdAt, tcgcsv last-updated): "
                           "nothing to publish")
    sp = SealedPrices(W, guide if cm_date else None, CACHE, offline, updated if tcg_date else None)
    tcg_rows = sp.card_rows() if tcg_date else {}
    W["prices"] = card_prices.build(W["cards"], guide[1] if cm_date else {}, tcg_rows)
    W["price_floor"] = card_prices.floors(W["cards"], guide[1] if cm_date else {}, tcg_rows)   # DECISIONS 125
    return sp, tcg_rows


def _load_files(offline: bool, quiet: bool):
    ap = fetch(f"{MTGJSON}/AllPrintings.json.xz", "AllPrintings.json.xz", offline)
    W = Wd.make_world(Wd.load_index(ap, CACHE), load_fx(offline, quiet))
    gp = fetch(cm_guide.GUIDE_URL, "cm_price_guide_1.json", offline)    # required: Cardmarket's card prices
    guide = cm_guide.load(gp)
    updated = None
    try:
        updated = fetch(TCGCSV_UPDATED, "tcgcsv_last_updated.txt", offline).read_text().strip()
    except Exception as e:  # noqa: BLE001 - the TCGplayer date is then unknown
        print(f"WARNING: tcgcsv last-updated unavailable ({e})")
    sp, tcg_rows = _markets(W, guide, updated, offline)
    snap = W["snapshot"]
    snap["prices_dates"] = {"cardmarket": guide[0]["date"], "tcgplayer": (updated or "")[:10] or None}
    snap["sources"] = {"cardmarket": {"url": cm_guide.GUIDE_URL, **sources.headers(gp),
                                      "created_at": guide[0]["created_at"]},
                       "tcgplayer": {"url": TCGCSV_UPDATED, "last_updated": updated},
                       "mtgjson": {"version": snap["mtgjson_version"], "date": snap["mtgjson_date"]}}
    return W, sp, guide, tcg_rows


def _saved(key: list):
    try:
        with open(SAVED, "rb") as f:
            got = pickle.load(f)
        return got[1:] if got[0] == key else None
    except Exception:  # noqa: BLE001 - missing or broken: load the files
        return None


def _save(key: list, loaded: tuple) -> None:
    tmp = SAVED.with_suffix(f".{os.getpid()}.part")
    try:
        with open(tmp, "wb") as f:
            pickle.dump((key, *loaded), f, protocol=pickle.HIGHEST_PROTOCOL)
        tmp.replace(SAVED)
    except OSError as e:     # e.g. another process replacing it at the same moment: the next run saves it
        print(f"WARNING: world not saved ({e})")
        tmp.unlink(missing_ok=True)


def load_live(offline: bool, quiet: bool = False):
    """-> (W, sealed prices, seconds). Offline, the saved world is reused while its input files are unchanged."""
    t0 = time.perf_counter()
    loaded = None
    if offline:
        key = input_key()
        loaded = _saved(key)
    if loaded is None:
        loaded = _load_files(offline, quiet)
        _save(input_key(), loaded)       # after any download, so the key names the files just read
    W, sp, guide, tcg_rows = loaded
    sp.offline = offline                 # the saved copy may come from a run that was online
    spikes.apply(W, spikes.signals(W, tcg_rows))      # DECISIONS 113, before valuing
    return W, sp, time.perf_counter() - t0
