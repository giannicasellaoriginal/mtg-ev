"""The global index ("world"): everything the engine reads, in one plain dict.

Same shape as Quinn's offline fixture (pipeline/verify/fixtures/inputs.json), so the engine runs unchanged on
either the full MTGJSON data or the fixture:

    cards   {uuid: {name, number, rarity, finishes, side, otherFaceIds, setCode, identifiers{CARD_IDS},
                    basicLand, token (only when true), foilLabel, frame (only when present)}}
    prices  {uuid: {"cardmarket"|"tcgplayer": {finish: price}}}     latest paper retail price per finish
    boosters {"SET/code": MTGJSON booster definition}
    decks   {"SET/name": deck with its boards}                       deck_dupes: names listed twice in a set
    sealed  {uuid: sealedProduct}
    sets    {code: {name, releaseDate, parentCode, tcgplayerGroupId}}
    snapshot {mtgjson_version, mtgjson_date, prices_today_date, price_dates_seen, ecb_usd_per_eur, ecb_date}

AllPrintings is streamed set by set (ijson) so only one set is ever fully in memory, and the compact index is
cached as a pickle keyed by the MTGJSON version, so later builds load it in seconds.
"""

from __future__ import annotations

import gzip
import json
import lzma
import pickle
import re
import time
from pathlib import Path

import ijson

from . import card_labels
from .model import CURRENCY, MARKETS

CARD_FIELDS = ("name", "number", "rarity", "finishes", "side", "otherFaceIds", "setCode")
SEALED_FIELDS = ("uuid", "name", "setCode", "category", "subtype", "contents", "identifiers", "cardCount",
                 "releaseDate")
DECK_BOARDS = ("commander", "displayCommander", "mainBoard", "sideBoard", "planes", "schemes", "tokens")
CARD_IDS = ("scryfallId", "mcmId", "tcgplayerProductId", "tcgplayerEtchedProductId")
INDEX_FORMAT = 6   # 2: `basicLand` (87); 3: TCGplayer ids (113); 5: `token` (115); 6: `foilLabel`, `frame` (118)


# UTF-8 text decoded as Windows-1252 ("310â€ " for "310†"): byte values of the cp1252 characters above 0x7F
_CP1252 = {ch: b for b in range(0x80, 0xA0) for ch in [bytes([b]).decode("cp1252", errors="ignore")] if ch}
_MOJIBAKE = re.compile("[Â-ô][\u0080-¿Œ-™]")


def fix_mojibake(s):
    """Repair text that was UTF-8 encoded, then decoded as Windows-1252 (once or more). Text that isn't such a
    mis-decoding (it doesn't re-encode to valid UTF-8) is returned unchanged."""
    if not isinstance(s, str):
        return s
    for _ in range(3):
        if not _MOJIBAKE.search(s):
            return s
        out = bytearray()
        for ch in s:
            o = ord(ch)
            if o < 0x100:
                out.append(o)
            elif ch in _CP1252:
                out.append(_CP1252[ch])
            else:
                return s
        try:
            s = out.decode("utf-8")
        except UnicodeDecodeError:
            return s
    return s


def repair_cards(cards: dict) -> int:
    """Repair mis-encoded card names and numbers in place (DECISIONS 77); -> how many fields were repaired."""
    n = 0
    for c in cards.values():
        for k in ("name", "number"):
            v = c.get(k)
            if isinstance(v, str) and _MOJIBAKE.search(v):
                f = fix_mojibake(v)
                if f != v:
                    c[k] = f
                    n += 1
    return n


def is_basic_land(c: dict) -> bool:
    """MTGJSON card data proves a basic land: supertype "Basic" and type "Land" (Snow-Covered and Wastes included)."""
    return "Basic" in (c.get("supertypes") or []) and "Land" in (c.get("types") or [])


def _card(c: dict) -> dict:
    out = {k: c[k] for k in CARD_FIELDS if k in c}
    if is_basic_land(c):
        out["basicLand"] = True
    for field, label in (("foilLabel", card_labels.foil_label(c)), ("frame", card_labels.frame_label(c))):
        if label:
            out[field] = label
    ids = c.get("identifiers") or {}
    out["identifiers"] = {k: ids[k] for k in CARD_IDS if k in ids}
    return out


def _entry(e: dict) -> dict:
    return {k: e[k] for k in ("count", "uuid", "isFoil", "isEtched") if k in e}


def build_index(allprintings: Path) -> dict:
    """Stream AllPrintings.json.xz into the compact index (no prices)."""
    cards, boosters, decks, deck_dupes, sealed, sets = {}, {}, {}, set(), {}, {}
    with lzma.open(allprintings, "rb") as f:
        meta = next(ijson.items(f, "meta"), None)  # MTGJSON writes "meta" first
    if meta is None:
        raise ValueError("AllPrintings has no meta")
    with lzma.open(allprintings, "rb") as f:
        for code, st in ijson.kvitems(f, "data", use_float=True):
            sets[code] = {k: st.get(k) for k in ("name", "releaseDate", "parentCode", "tcgplayerGroupId", "type")}
            for c in st.get("cards", []):
                cards[c["uuid"]] = _card(c)
            for c in st.get("tokens", []):
                cards[c["uuid"]] = {**_card(c), "token": True}
            for bcode, b in (st.get("booster") or {}).items():
                boosters[f"{code}/{bcode}"] = b
            for d in st.get("decks", []) or []:
                k = f"{code}/{d['name']}"
                if k in decks:
                    deck_dupes.add(k)
                decks[k] = {"code": d.get("code"), "name": d["name"], "type": d.get("type"),
                            **{b: [_entry(e) for e in d.get(b) or []] for b in DECK_BOARDS}}
            for p in st.get("sealedProduct", []) or []:
                sealed[p["uuid"]] = {k: p[k] for k in SEALED_FIELDS if k in p}
            del st
    return {"format": INDEX_FORMAT, "meta": meta, "cards": cards, "boosters": boosters, "decks": decks,
            "deck_dupes": sorted(deck_dupes), "sealed": sealed, "sets": sets}


def load_index(allprintings: Path, cache_dir: Path) -> dict:
    """The compact index, from the pickle cache when it matches this AllPrintings file."""
    st = allprintings.stat()
    tag = f"{st.st_size}-{int(st.st_mtime)}"
    pk = cache_dir / "products_index.pickle"
    if pk.exists():
        try:
            with open(pk, "rb") as f:
                idx = pickle.load(f)
            if idx.get("format") == INDEX_FORMAT and idx.get("source_tag") == tag:
                return idx
        except Exception:  # noqa: BLE001 - a broken cache is rebuilt
            pass
    t0 = time.perf_counter()
    idx = build_index(allprintings)
    idx["source_tag"] = tag
    tmp = pk.with_suffix(".part")
    with open(tmp, "wb") as f:
        pickle.dump(idx, f, protocol=pickle.HIGHEST_PROTOCOL)
    tmp.replace(pk)
    print(f"index built from AllPrintings in {time.perf_counter() - t0:.1f}s "
          f"({len(idx['cards'])} cards, {len(idx['sealed'])} sealed products)")
    return idx


def load_prices(path: Path) -> tuple[dict, dict]:
    """AllPricesToday -> ({uuid: {market: {finish: price}}}, meta). Paper retail, latest date per series."""
    with gzip.open(path, "rt", encoding="utf-8") as f:
        d = json.load(f)
    prices, dates = {}, set()
    for u, obj in d["data"].items():
        paper = (obj or {}).get("paper") or {}
        row = {}
        for mk in MARKETS:
            m = paper.get(mk)
            if not m:
                continue
            if m.get("currency") != CURRENCY[mk]:
                raise RuntimeError(f"{mk}: expected {CURRENCY[mk]}, got {m.get('currency')} ({u})")
            fin = {}
            for finish, series in (m.get("retail") or {}).items():
                if series:
                    day = max(series)
                    dates.add(day)
                    fin[finish] = float(series[day])
            if fin:
                row[mk] = fin
        if row:
            prices[u] = row
    return prices, {"date": d["meta"].get("date"), "version": d["meta"].get("version"), "dates": sorted(dates)}


def make_world(index: dict, prices: dict, prices_meta: dict, fx: dict | None) -> dict:
    repaired = repair_cards(index["cards"])
    return {
        "cards": index["cards"], "boosters": index["boosters"], "decks": index["decks"],
        "deck_dupes": set(index.get("deck_dupes", [])), "sealed": index["sealed"], "sets": index["sets"],
        "prices": prices,
        "snapshot": {
            "mtgjson_version": index["meta"].get("version"), "mtgjson_date": index["meta"].get("date"),
            "prices_today_date": prices_meta.get("date"), "price_dates_seen": prices_meta.get("dates", []),
            "ecb_usd_per_eur": (fx or {}).get("usd_per_eur"), "ecb_date": (fx or {}).get("date"),
        },
        "repaired_text": repaired,
    }


def load_fixture(path: Path) -> dict:
    """Quinn's offline fixture as a world (sets get only their code and tcgplayer group)."""
    F = json.loads(Path(path).read_text(encoding="utf-8"))
    F["repaired_text"] = repair_cards(F.get("cards", {}))
    for c in F.get("cards", {}).values():
        if is_basic_land(c):
            c["basicLand"] = True
    F.setdefault("deck_dupes", set())
    F.setdefault("sets", {s: {"name": None, "releaseDate": None, "parentCode": None, "tcgplayerGroupId": g}
                          for s, g in F.get("set_tcgplayer_group", {}).items()})
    return F
