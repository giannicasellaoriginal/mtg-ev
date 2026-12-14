"""Rules applied after every product is written (build_products.py): they rewrite product files, index rows and history."""

from __future__ import annotations

import json
from pathlib import Path

import history
from build_output import dump, index_row
from safe_name import safe_stem
from products import price_sanity
from products import product as P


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
        d["to_check"] = d.get("to_check", []) + flags     # after the engine's own (ENGINE_CODES)
        x["to_check"] = [t["code"] for t in d["to_check"]]
        x["product_bytes"] = dump(path, d)
        x["index_row"] = index_row(P.Result(x["id"], d))
    return len(hits)
