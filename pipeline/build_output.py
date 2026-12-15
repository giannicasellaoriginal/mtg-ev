"""Writers of the build (build_products.py): product, history and index rows, the card table and set files."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from safe_name import safe_stem
from products import card_prices
from products import product as P
from products.groups import groups_of


def dump(path: Path, obj) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    path.write_text(text, encoding="utf-8", newline="\n")
    return len(text.encode("utf-8"))


def r(x, nd=4):
    return None if x is None else round(float(x), nd)


def history_line(res: P.Result, W: dict) -> dict:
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
        if x.get("official_price"):        # DECISIONS 122: an upcoming product's official price, as read
            mk[m]["official_price"] = x["official_price"]["value"]
        if st == {}:
            for k in ("median", "p10", "p90"):
                del mk[m][k]
    # DECISIONS 120: each market's own date, none for an undated market (history.merge writes no entry for it)
    line = {"dates": P.prices_dates(W), "source": "daily", "usd_per_eur": W["snapshot"].get("ecb_usd_per_eur"), "markets": mk}
    if d.get("upcoming"):                  # DECISIONS 121: valued from reprints, before release
        line["upcoming"] = True
    return line


def index_row(res: P.Result) -> dict:
    d = res.doc
    mk = {}
    for m, x in d["markets"].items():
        pp = x.get("pack_price") or {}
        mk[m] = {"shown": x["shown"], "value": r(x["value"]) if x["shown"] else None,
                 # DECISIONS 99: every bulk threshold, so lists can follow the reader's setting (0 = "value")
                 **{f"sellable_{t}": r(x["sellable_by"].get(t)) if x["shown"] else None for t in ("1", "2", "5")},
                 "median": r((x.get("mc") or {}).get("median")) if x["shown"] else None,
                 **{f"median_{t}": r(((x.get("mc") or {}).get("sellable_by", {}).get(t) or {}).get("median"))
                    if x["shown"] else None for t in ("1", "2", "5")},                               # DECISIONS 128
                 "pack_price": pp.get("value"), "return": r(pp.get("return")) if x["shown"] else None,
                 "share_worth_more": r(pp.get("share_worth_more")) if x["shown"] else None,
                 **{f"share_worth_more_{t}": r((pp.get("share_worth_more_by") or {}).get(t)) if x["shown"] else None
                    for t in ("1", "2", "5")}}   # DECISIONS 119
        if x.get("pack_price_not_used"):   # DECISIONS 87: the sealed price exists but fails a sanity rule
            nu = x["pack_price_not_used"]
            mk[m]["price_not_used"] = nu["code"]
            if nu.get("value"):            # DECISIONS 117: the struck-through price and the return it would give
                mk[m]["unused_price"] = nu["value"]
                mk[m]["unused_return"] = r((x["value"] - nu["value"]) / nu["value"]) if x["shown"] else None
        if x.get("official_price"):        # DECISIONS 122
            mk[m]["official_price"] = x["official_price"]["value"]
            mk[m]["official_return"] = r(x["official_price"]["return"])
    row = {"id": d["id"], "name": d["name"], "set": d["set"]["code"], "category": d["category"], "kind": d["kind"],
           "status": d["status"], "groups": groups_of(d), "markets": mk}
    if d.get("upcoming"):                  # DECISIONS 121
        row["upcoming"] = {**d["upcoming"], "priced": d["status"] == "ok"}   # release, stage, store
    if d.get("to_check"):                  # DECISIONS 108: codes only, each once
        row["to_check"] = list(dict.fromkeys(t["code"] for t in d["to_check"]))
    return row



# --- card table and set structure -----------------------------------------------------------------------------------
SHARD = 2   # leading characters of the card key (a lowercase uuid) that name its shard


def shard_of(key: str) -> str:
    return key[:SHARD]


def shop_ids(card: dict, finish: str) -> dict:
    """The card's shop ids for links (DECISIONS 111): `mcm` (Cardmarket) and `tcg` (TCGplayer: the product its price
    comes from, card_prices.tcg_id, else its main product). Missing ids are left out."""
    ids = card.get("identifiers") or {}
    tcg = card_prices.tcg_id(card, finish) or ids.get("tcgplayerProductId")
    return {f: v for f, v in (("mcm", ids.get("mcmId")), ("tcg", tcg)) if v}


class SetTables:
    """cards/<xx>.json: ONE card table for every card any product can contain, split into 256 files by the first two
    characters of the card key (`<uuid>:<finish>`) so each file stays small enough to publish (DECISIONS 79).
    sets/<set>.json: the sheets and decks of that set's products, whose entries are card keys into the table.
    Lean rows: the finish is in the key, `converted` appears only when there is something to say, nulls are left out.
    Dropped in v0.7 prep because nothing reads them: `scryfall_id` (card links use the Cardmarket id `mcm`) and `cm_guide` (a
    per-card price-agreement check of the retired CHK pipeline, DECISIONS 110)."""

    def __init__(self, W: dict):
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
        origins = part.get("origins")
        for j, k in enumerate(part["keys"]):
            key = f"{k[0]}:{k[1]}"
            if key in cards and (origins or "priced_from" not in cards[key]):
                continue                  # a released product's row replaces an upcoming product's (DECISIONS 121)
            c = self.W["cards"][k[0]]
            row = {"name": c.get("name"), "number": c.get("number"), "set": c.get("setCode"),
                   "rarity": c.get("rarity"), **shop_ids(c, k[1])}
            row = {f: v for f, v in row.items() if v is not None}
            if k[1] != "normal" and c.get("foilLabel"):   # DECISIONS 118: special foils only, never the normal finish
                row["finish_label"] = c["foilLabel"]
            if c.get("frame"):
                row["frame"] = c["frame"]
            row["price"] = {m: (None if np.isnan(pr[m][j]) else float(pr[m][j])) for m in pr}
            conv = [m for m in part["sources"] if part["sources"][m][j] == "converted"]
            if conv:
                row["converted"] = conv
            sp = {m: x[key] for m, x in (self.W.get("spikes") or {}).items() if key in x}
            if sp and not origins:            # DECISIONS 113: the market's price disagreed with its own signals
                row["spike"] = sp
            if origins:                       # DECISIONS 121: the printing each market's price comes from
                row.update(origins[j])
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
