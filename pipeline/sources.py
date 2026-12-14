"""Downloads (MTGJSON, ECB, Cardmarket, tcgcsv) with one User-Agent and CA bundle, and the ECB daily USD rate."""

from __future__ import annotations

import json
import shutil
import ssl
import urllib.request
from pathlib import Path

import certifi

USER_AGENT = "mtg-ev-pipeline/0.6"   # the project's one User-Agent (also read by .github/workflows/probe.yml)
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
        kept = {"last_modified": r.headers.get("Last-Modified"), "etag": r.headers.get("ETag")}
    tmp.replace(dest)
    meta_path(dest).write_text(json.dumps(kept), encoding="utf-8")
    return dest


def meta_path(dest: Path) -> Path:
    return dest.with_name(dest.name + ".meta.json")


def headers(dest: Path) -> dict:
    """{last_modified, etag} the server sent with the cached file (DECISIONS 120); {} if unknown."""
    try:
        return json.loads(meta_path(dest).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


ECB_DAILY_URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"


def parse_ecb_usd(xml_text: str) -> tuple[float, str]:
    """(USD per 1 EUR, reference date) from the ECB's daily euro reference rates XML."""
    import re

    rate = re.search(r"currency=['\"]USD['\"]\s+rate=['\"]([0-9.]+)['\"]", xml_text)
    day = re.search(r"time=['\"](\d{4}-\d{2}-\d{2})['\"]", xml_text)
    if not rate or not day:
        raise ValueError("USD rate not found in ECB file")
    return float(rate.group(1)), day.group(1)
