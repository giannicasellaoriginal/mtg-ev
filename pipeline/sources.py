"""Download and parse MTGJSON data into the plain structures used by ev.py."""

from __future__ import annotations

import gzip
import json
import shutil
import ssl
import urllib.request
from pathlib import Path

import certifi
import ijson

from ev import Booster, PackConfig, Sheet

MTGJSON_BASE = "https://mtgjson.com/api/v5"
USER_AGENT = "mtg-ev-pipeline/0.2"
# Mozilla's CA bundle, so HTTPS works the same on every machine (Windows Python lacks some intermediates).
_SSL = ssl.create_default_context(cafile=certifi.where())


def download(url: str, dest: Path, offline: bool = False) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if offline and dest.exists():
        return dest
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(req, timeout=300, context=_SSL) as r, open(tmp, "wb") as f:
        shutil.copyfileobj(r, f)
    tmp.replace(dest)
    return dest


def load_set(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def card_index(set_data: dict) -> dict[str, dict]:
    return {c["uuid"]: c for c in set_data["data"]["cards"]}


def normalize_flip_faces(sheet_cards: dict[str, int], cards: dict[str, dict]) -> tuple[dict[str, int], int]:
    """Make sure every multi-face card (flip, split, ...) appears once, as its side-'a' uuid.

    MTGJSON stores each face of a flip card as a separate card object with its own uuid.
    If a sheet ever listed both faces we would count one physical card twice.
    Returns (normalized sheet, number of fixes made).
    """
    out: dict[str, int] = {}
    fixes = 0
    for uuid, w in sheet_cards.items():
        c = cards.get(uuid)
        if c is None:
            raise KeyError(f"sheet references unknown uuid {uuid}")
        fixed = False
        if c.get("side") not in (None, "a"):
            # Replace a non-'a' face with its 'a' face.
            a_faces = [o for o in c.get("otherFaceIds", []) if cards.get(o, {}).get("side") == "a"]
            if not a_faces:
                raise ValueError(f"cannot find side 'a' for {c['name']} ({uuid})")
            uuid = a_faces[0]
            fixed = True
        if uuid in out:
            fixed = True  # both faces were listed: keep one entry, do not add weight
        else:
            out[uuid] = w
        fixes += fixed
    return out, fixes


def parse_booster(set_data: dict, booster_type: str = "draft") -> tuple[Booster, int]:
    b = set_data["data"].get("booster", {}).get(booster_type)
    if not b:
        raise LookupError(f"MTGJSON has no '{booster_type}' booster definition for this set")
    cards = card_index(set_data)
    sheets, fixes = {}, 0
    for name, s in b["sheets"].items():
        norm, f = normalize_flip_faces(s["cards"], cards)
        fixes += f
        sheets[name] = Sheet(name=name, foil=bool(s.get("foil", False)), cards=norm)
    configs = [PackConfig(weight=int(x["weight"]), contents=dict(x["contents"])) for x in b["boosters"]]
    return Booster(configs=configs, sheets=sheets), fixes


def load_prices(path: Path, uuids: set[str]) -> dict[str, dict]:
    """Stream AllPricesToday.json.gz and keep only the uuids we need."""
    keep: dict[str, dict] = {}
    with gzip.open(path, "rb") as f:
        for uuid, obj in ijson.kvitems(f, "data", use_float=True):
            if uuid in uuids:
                keep[uuid] = obj
    return keep


def latest_retail(price_obj: dict | None, provider: str, finish: str) -> tuple[float | None, str | None]:
    """Most recent paper retail price for provider/finish -> (price, date)."""
    try:
        series = price_obj["paper"][provider]["retail"][finish]
    except (KeyError, TypeError):
        return None, None
    if not series:
        return None, None
    date = max(series)
    return float(series[date]), date


def retail_price(
    price_obj: dict | None, provider: str, finish: str, on_date: str | None = None
) -> tuple[float | None, str | None]:
    """Paper retail price for provider/finish -> (price, date).

    on_date=None: the most recent date in the series. Otherwise exactly that date, or (None, None) if the
    series has no price for it (no carrying forward of older prices).
    """
    if on_date is None:
        return latest_retail(price_obj, provider, finish)
    try:
        series = price_obj["paper"][provider]["retail"][finish]
    except (KeyError, TypeError):
        return None, None
    if not series or on_date not in series:
        return None, None
    return float(series[on_date]), on_date


def price_dates(prices: dict[str, dict], provider: str) -> list[str]:
    """Every date that has at least one paper retail price for this provider, sorted."""
    out: set[str] = set()
    for obj in prices.values():
        for series in (obj.get("paper", {}).get(provider, {}).get("retail") or {}).values():
            out.update(series)
    return sorted(out)


def provider_currency(prices: dict[str, dict], provider: str) -> str | None:
    for obj in prices.values():
        cur = obj.get("paper", {}).get(provider, {}).get("currency")
        if cur:
            return cur
    return None


ECB_DAILY_URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"


def parse_ecb_usd(xml_text: str) -> tuple[float, str]:
    """(USD per 1 EUR, reference date) from the ECB's daily euro reference rates XML."""
    import re

    rate = re.search(r"currency=['\"]USD['\"]\s+rate=['\"]([0-9.]+)['\"]", xml_text)
    day = re.search(r"time=['\"](\d{4}-\d{2}-\d{2})['\"]", xml_text)
    if not rate or not day:
        raise ValueError("USD rate not found in ECB file")
    return float(rate.group(1)), day.group(1)


ECB_HIST_URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip"


def parse_ecb_hist_usd(csv_text: str) -> dict[str, float]:
    """{date: USD per 1 EUR} from the ECB's full reference-rate history CSV (columns Date, USD, JPY, ...)."""
    import csv
    import io

    out = {}
    for row in csv.DictReader(io.StringIO(csv_text)):
        row = {k.strip(): (v or "").strip() for k, v in row.items() if k}
        try:
            out[row["Date"]] = float(row["USD"])
        except (KeyError, ValueError):
            continue  # holidays are "N/A"
    return out


def load_ecb_hist_usd(path: Path) -> dict[str, float]:
    import zipfile

    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.endswith(".csv"))
        return parse_ecb_hist_usd(z.read(name).decode("utf-8"))


def rate_on(rates: dict[str, float], day: str) -> tuple[float, str] | None:
    """The latest rate published on or before `day` (the ECB publishes none on weekends and holidays)."""
    earlier = [d for d in rates if d <= day]
    if not earlier:
        return None
    d = max(earlier)
    return rates[d], d
