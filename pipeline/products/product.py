"""One sealed product -> its schema 3 document (docs/product-schema.md), or a quarantine with reasons."""

from __future__ import annotations

import json
import re
from collections import defaultdict

import numpy as np

from . import montecarlo as mc
from . import price_sanity, spikes, upcoming
from .composition import MAX_SIZE, composition
from .model import (CURRENCY, MARKETS, MAX_DEPTH, ONLINE_SUBTYPES, UNPRICED, Fixed, Group, Pack, Pricer, Quarantine, Variable, compile_product, has_random,
                    linear_rows, list_in_token_slot, tree_value)

SCHEMA = 3
PRICE_BASIS = {"cardmarket": "Cardmarket Price Trend", "tcgplayer": "TCGplayer Market Price (Near Mint)"}
THRESHOLDS = (0.0, 1.0, 2.0, 5.0)         # sellable value: a card strictly below counts 0; 0 = nothing is bulk (DECISIONS 21, 57, 76)
STRIDE = 1 + len(THRESHOLDS)               # rows of V per market: full value, then one per threshold
HIDE_SHARE = 0.10                          # DECISIONS 70
Z_MAX = 4.0                                # DECISIONS 9
REFS = (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000)
TOP_N = 10
MAX_SLOTS = 30


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def product_id(W: dict, uuid: str) -> str:
    """<set code lowercase>-<slug of the name without the set name> (the parent set's name is tried first)."""
    p = W["sealed"][uuid]
    code = p["setCode"]
    st = W["sets"].get(code) or {}
    name = p["name"]
    names = []
    if st.get("parentCode"):
        names.append((W["sets"].get(st["parentCode"]) or {}).get("name"))
    names.append(st.get("name"))
    for n in names:
        if n and n in name:
            name = name.replace(n, " ", 1)
            break
    return f"{code.lower()}-{slug(name) or slug(p['name'])}"


def _has_cards(W: dict, contents: dict, depth: int = 0) -> bool:
    """True if a contents tree mentions anything that can hold cards (an unresolved reference counts: the product is
    then evaluated and quarantined with the reason, not skipped)."""
    if depth >= MAX_DEPTH:
        return True
    for kind, lst in (contents or {}).items():
        if kind in ("pack", "deck", "card"):
            return True
        if kind == "sealed":
            for it in lst:
                p = W["sealed"].get(it.get("uuid"))
                if p is None or _has_cards(W, p.get("contents") or {}, depth + 1):
                    return True
        elif kind == "variable":
            for it in lst:
                for cf in it.get("configs") or []:
                    if _has_cards(W, {k: x for k, x in cf.items() if k != "variable_config"}, depth + 1):
                        return True
        elif kind != "other":
            return True   # unknown kind: evaluated, then quarantined as unsupported
    return False


def skip_reason(W: dict, uuid: str) -> dict | None:
    """Products outside the scope of a full build (DECISIONS 77): they get no page, only a line in status.json."""
    p = W["sealed"][uuid]
    if p.get("subtype") in ONLINE_SUBTYPES:
        return {"code": "online_product", "message": "an online (MTGO redemption) product, not a paper one"}
    if not _has_cards(W, p.get("contents") or {}):
        what = "accessories only" if p.get("contents") else "no contents in MTGJSON"
        return {"code": "no_card_contents", "message": f"nothing inside that holds cards ({what})"}
    return None


def kind_of(tree: Group) -> str:
    if len(tree.items) == 1 and tree.items[0][0] == 1 and isinstance(tree.items[0][2], Pack):
        return "pack"
    return "composite" if has_random(tree) else "fixed"


def _key(k) -> str:
    return f"{k[0]}:{k[1]}"


def contents_doc(W: dict, node, ids: dict) -> dict | list:
    if isinstance(node, Group):
        return [{"count": c, "label": lab, "item": contents_doc(W, n, ids)} for c, lab, n in node.items]
    if isinstance(node, Variable):
        return {"one_of": [{"probability": round(p, 9), "contents": contents_doc(W, n, ids)} for p, n in node.options]}
    if isinstance(node, Pack):
        return {"pack": node.key, "name": node.name, "configs": len(node.config_probs),
                "sheet_columns": ["sheet", "foil", "cards", "expected_draws", "fixed", "allowDuplicates",
                                  "balanceColors"],
                "sheets": [[s.name, s.foil, len(s.keys), round(node.expected_draws(s), 9), s.fixed, s.allow_dup,
                            s.balance] for s in node.sheets]}
    if len(node.entries) == 1 and node.entries[0][0] == "card":
        return {"card": _key(node.entries[0][1])}
    return {"deck": node.label, "cards": sum(c for _, _, c in node.entries),
            "boards": sorted({slot for slot, _, _ in node.entries})}   # card list: sets/<set>.json "decks"


def structure(node, sheets: dict | None = None, decks: dict | None = None) -> tuple[dict, dict]:
    """Sheet and deck membership of a compiled tree: {"SET/code:sheet": [[key, weight]]}, {deck: [[slot, key, n]]}."""
    sheets = {} if sheets is None else sheets
    decks = {} if decks is None else decks
    if isinstance(node, Group):
        for _, label, n in node.items:
            if isinstance(n, Fixed) and label.startswith("deck "):
                decks[label[5:]] = [[slot, _key(k), c] for slot, k, c in n.entries]
            else:
                structure(n, sheets, decks)
    elif isinstance(node, Variable):
        for _, n in node.options:
            structure(n, sheets, decks)
    elif isinstance(node, Pack):
        for sh in node.sheets:
            sheets[f"{node.key}:{sh.name}"] = [[_key(k), int(w)] for k, w in zip(sh.keys, sh.weights)]
    return sheets, decks


def prices_dates(W: dict) -> dict:
    """{market: the date of the file its card prices come from} (DECISIONS 120); Quinn's fixture has MTGJSON's one."""
    snap = W["snapshot"]
    return {m: (snap.get("prices_dates") or {}).get(m, snap.get("prices_today_date")) for m in MARKETS}


def prices_date(W: dict) -> str | None:
    """The older market's price date: the one date of readers written before DECISIONS 120."""
    return min((d for d in prices_dates(W).values() if d), default=None)


def r6(x):
    return None if x is None else round(float(x), 6)


def visibility(src: list, ec_key, contrib_key, value: float) -> dict:
    """A market's `shown`, `reasons` and `coverage`. Hidden when over HIDE_SHARE of its value is estimated from the
    other market (DECISIONS 70) or of its expected cards have no price in either market, or its value is 0 (112)."""
    unpriced = np.isin(src, UNPRICED)
    missing = np.array([s == "missing" for s in src])
    share = float(contrib_key[unpriced].sum()) / value if value > 0 else 0.0
    cards = float(ec_key.sum())
    missing_share = float(ec_key[missing].sum()) / cards if cards > 0 else 0.0
    if share > HIDE_SHARE:
        why = f"{share:.1%} of the value is estimated from the other market"
    elif missing_share > HIDE_SHARE:
        why = f"{missing_share:.1%} of the expected cards have no price in either market"
    elif not value > 0:
        why = "no card in it has a price"
    else:
        why = None
    return {"shown": why is None,
            "reasons": [{"code": "too_many_unpriced", "message": f"not available: too many cards without a price "
                                                                 f"({why})"}] if why else [],
            "coverage": {"priced": int((np.array(src) == "own").sum()),
                         "converted": int((np.array(src) == "converted").sum()), "missing": int(missing.sum()),
                         "unpriced_tokens": int((np.array(src) == "token").sum()), "total": len(src),
                         "expected_unpriced_copies": float(ec_key[unpriced].sum()),
                         "value_share_unpriced": share, "missing_card_share": missing_share,
                         "face_fallbacks": None}}


class Result:
    """Everything produced for one product: the document plus what index/sets/history need."""

    def __init__(self, pid, doc, keys=None, prices=None, sources=None, tree=None):
        self.id, self.doc, self.tree = pid, doc, tree
        self.keys = keys or []
        self.prices = prices or {}      # market -> np.ndarray aligned with keys (None = missing -> nan)
        self.sources = sources or {}    # market -> list of "own" | "converted" | "missing" | "token" | "new"
        self.origins = None             # upcoming products: per key {priced_from, new?} (DECISIONS 121)
        self.seconds = 0.0


def evaluate(W: dict, uuid: str, sealed_prices, n: int = mc.N, seed: int = mc.SEED, simulate: bool = True,
             pid: str | None = None, today: str | None = None) -> Result:
    p = W["sealed"].get(uuid)
    today = today or upcoming.today_utc()
    coming = upcoming.release_if_upcoming(W, p, today) if p else None   # DECISIONS 121
    pid = pid or (product_id(W, uuid) if p else uuid)
    st = (W["sets"].get(p["setCode"]) if p else None) or {}
    doc = {
        "schema": SCHEMA, "id": pid, "name": p["name"] if p else None, "uuid": uuid,
        "set": {"code": p["setCode"] if p else None, "name": st.get("name"), "released": st.get("releaseDate"),
                "type": st.get("type")},
        "category": p.get("category") if p else None, "subtype": p.get("subtype") if p else None,
        "kind": None, "status": "ok", "reasons": [], "notes": [],
        "sources": {"mtgjson_version": W["snapshot"].get("mtgjson_version"),
                    "prices_dates": prices_dates(W), "prices_date": prices_date(W),
                    "guide_date": prices_dates(W)["cardmarket"],
                    "fx": {"usd_per_eur": W["snapshot"].get("ecb_usd_per_eur"), "date": W["snapshot"].get("ecb_date"),
                           "source": "European Central Bank euro reference rate"}},
        "markets": {},
    }
    if coming:
        doc["upcoming"] = {"release": coming, "stage": upcoming.STAGES[0]}
    try:
        tree, notes = compile_product(W, uuid)
        doc["notes"] = [{"code": c, "message": m} for c, m in notes]
        doc["kind"] = kind_of(tree)
        ids = {}
        doc["contents"] = contents_doc(W, tree, ids)
        rows = linear_rows(tree)
        if not rows:
            raise Quarantine("nothing_to_value", "the product contains no cards or packs that can be valued")
        keys = list(dict.fromkeys(r[2] for r in rows))
        kidx = {k: i for i, k in enumerate(keys)}
        ec_row = np.array([r[3] for r in rows])
        col_row = np.array([kidx[r[2]] for r in rows])
        ec_key = np.bincount(col_row, weights=ec_row, minlength=len(keys))

        # invariant: expected cards per pack = MTGJSON cardCount
        exp_cards = float(ec_key.sum())
        doc["expected_cards"] = r6(exp_cards)
        if doc["kind"] == "pack" and p.get("cardCount") and abs(exp_cards - p["cardCount"]) > 1e-9:
            extra = list_in_token_slot(tree.items[0][2])
            if extra > 0 and abs(exp_cards - extra - p["cardCount"]) <= 1e-9:
                doc["notes"].append({"code": "list_in_token_slot",
                                     "message": f"a card from The List takes the token/ad slot in {extra:.0%} of "
                                                f"packs; it is valued, though MTGJSON's card count "
                                                f"({p['cardCount']}) leaves it out"})
            else:
                raise Quarantine("cardcount_mismatch",
                                 f"MTGJSON's booster data gives {exp_cards:.6g} cards per pack on average, but the "
                                 f"pack holds {p['cardCount']}"
                                 + (": some packs miss a card in the data" if exp_cards < p["cardCount"] else ""))

        try:   # DECISIONS 85: built from the tree only; if it can't be built or is too big, the field is left out
            comp = composition(W, tree, doc["kind"], exp_cards,
                               [(W["sets"].get((st or {}).get("parentCode")) or {}).get("name"), st.get("name")])
            if comp is not None and len(json.dumps(comp, separators=(",", ":")).encode()) <= MAX_SIZE:
                doc["composition"] = comp
        except Exception:  # noqa: BLE001
            pass

        res = Result(pid, doc, keys, tree=tree)
        price_vec, tables = {}, []
        for m in MARKETS:
            pr = upcoming.Pricer(W, m, today) if coming else Pricer(W, m)
            looked = [pr.lookup(k) for k in keys]
            v = np.array([x[0] if x[0] is not None else 0.0 for x in looked])
            res.prices[m] = np.array([x[0] if x[0] is not None else np.nan for x in looked])
            res.sources[m] = [x[1] for x in looked]
            price_vec[m] = v
            tables.append(v)
            for t in THRESHOLDS:
                tables.append(np.where(v >= t, v, 0.0))
        V = np.vstack(tables)                       # (2 x STRIDE, K): per market full, then sellable at each threshold
        exact = V @ ec_key

        # invariant: the flat rows (contributions) and an independent recursion give the same value
        for i, m in enumerate(MARKETS):
            pmap = dict(zip(keys, price_vec[m]))
            tv = tree_value(tree, lambda k: pmap[k])
            if abs(tv - exact[STRIDE * i]) > 1e-9 * max(1.0, abs(tv)):
                raise Quarantine("invariant", f"{m}: contributions sum {exact[STRIDE * i]:.9f} != value {tv:.9f}")

        sim = sim_se = None
        if simulate and has_random(tree):
            sim, sim_se = mc.simulate(tree, V, kidx, n, seed)

        # DECISIONS 87/97: a sealed price that fails the sanity rules is not used (kept, with the reason);
        # DECISIONS 107: one that fails only `illiquid` is used, with a warning
        raw_pp = {m: (sealed_prices.get(p, m) if sealed_prices and not coming else None) for m in MARKETS}
        not_used, warned = price_sanity.split(price_sanity.check({m: (x or {}).get("value") for m, x in raw_pp.items()},
                                      {m: float(exact[STRIDE * i]) for i, m in enumerate(MARKETS)},
                                      W["snapshot"].get("ecb_usd_per_eur"),
                                      {m: {k: x[k] for k in ("low", "avg") if k in x} for m, x in raw_pp.items() if x}))

        for i, m in enumerate(MARKETS):
            v = price_vec[m]
            src = res.sources[m]
            value = float(exact[STRIDE * i])
            unpriced = np.isin(src, UNPRICED)
            conv = np.array([s == "converted" for s in src])
            contrib_key = ec_key * v
            mk = {"currency": CURRENCY[m], "price_basis": PRICE_BASIS[m], **visibility(src, ec_key, contrib_key, value),
                  "value": value, **({"shown": True, "reasons": []} if coming else {}),   # never held back (121)
                  "sellable_by": {f"{t:g}": float(exact[STRIDE * i + 1 + j]) for j, t in enumerate(THRESHOLDS)}}
            # pack price and share of products worth more
            pp = raw_pp[m]
            if pp and m in not_used:
                mk["pack_price_not_used"] = {**pp, **not_used[m]}
                pp = None
            if pp:
                pp = dict(pp)
                if m in warned:
                    pp["warning"] = warned[m]
                if sim is not None:
                    pp["share_worth_more"] = float((sim[STRIDE * i] >= pp["value"]).mean())
                    pp["share_worth_more_by"] = {f"{t:g}": float((sim[STRIDE * i + 1 + j] >= pp["value"]).mean())
                                                 for j, t in enumerate(THRESHOLDS)}
                else:
                    pp["share_worth_more"] = 1.0 if value >= pp["value"] else 0.0
                    pp["share_worth_more_by"] = {f"{t:g}": 1.0 if mk["sellable_by"][f"{t:g}"] >= pp["value"] else 0.0
                                                 for t in THRESHOLDS}
                pp["return"] = (value - pp["value"]) / pp["value"]
            mk["pack_price"] = pp
            if sim is not None:
                mrows = slice(STRIDE * i, STRIDE * (i + 1))
                mk["mc"] = mc_stats(m, sim[mrows], sim_se[mrows], exact[mrows], seed)
            # where the value is
            slots = defaultdict(lambda: [0.0, 0.0] + [0.0] * len(THRESHOLDS))
            for (part, slot, k, e), c in zip(rows, col_row):
                s = slots[(part, slot)]
                s[0] += e
                s[1] += e * v[c]
                for j in range(len(THRESHOLDS)):   # same rule as the product's sellable_by (row STRIDE*i+1+j of V)
                    s[2 + j] += e * V[STRIDE * i + 1 + j, c]
            sl = [{"part": part, "slot": slot, "expected_cards": r6(a), "avg_value": r6(b / a if a else 0),
                   "contribution": r6(b), "sellable_by": {f"{t:g}": r6(x[j]) for j, t in enumerate(THRESHOLDS)}}
                  for (part, slot), (a, b, *x) in slots.items()]
            if len(sl) > MAX_SLOTS:   # e.g. Jumpstart: 121 decks. Keep the largest, sum the rest in one row
                sl.sort(key=lambda x: -x["contribution"])
                rest = sl[MAX_SLOTS - 1:]
                a, b = sum(x["expected_cards"] for x in rest), sum(x["contribution"] for x in rest)
                sb = {k2: r6(sum(x["sellable_by"][k2] for x in rest)) for k2 in rest[0]["sellable_by"]}
                sl = sl[:MAX_SLOTS - 1] + [{"part": None, "slot": f"{len(rest)} other slots", "expected_cards": r6(a),
                                            "avg_value": r6(b / a if a else 0), "contribution": r6(b),
                                            "sellable_by": sb}]
            mk["slots"] = sl
            order = np.argsort(-contrib_key, kind="stable")
            mk["top"] = [{"key": _key(keys[j]), "name": W["cards"][keys[j][0]].get("name"),
                          "price": r6(v[j]), "converted": bool(conv[j]),
                          "contribution": r6(contrib_key[j]), "share": r6(contrib_key[j] / value if value else 0),
                          "expected_copies": r6(ec_key[j])} for j in order[:TOP_N] if contrib_key[j] > 0]
            fin = np.array([k[1] != "normal" for k in keys])
            mk["foil_value"] = r6(contrib_key[fin].sum())
            mk["top10_share"] = r6(contrib_key[order[:TOP_N]].sum() / value if value else 0)
            # the largest unpriced entries by estimated value (the full list: sets/<set>.json, price null/converted)
            est = ec_key * v
            up = sorted(np.flatnonzero(unpriced), key=lambda j: (-est[j], -ec_key[j]))
            mk["unpriced_top"] = [{"key": _key(keys[j]), "name": W["cards"][keys[j][0]].get("name"),
                                   "number": W["cards"][keys[j][0]].get("number"), "expected_copies": r6(ec_key[j]),
                                   "converted_price": r6(v[j]) if conv[j] else None} for j in up[:TOP_N]]
            found, flag = ([], []) if coming else spikes.notes(W, m, keys, ec_key, value, SPIKE_NOTE_SHARE)   # 113
            doc["notes"] += found
            if flag and mk["shown"]:
                doc.setdefault("to_check", []).extend(flag)
            doc["markets"][m] = mk
        if coming:
            res.origins = upcoming.card_origins(W, keys, today)
        if not any(doc["markets"][m]["shown"] for m in MARKETS):
            doc["status"] = "quarantined"
            doc["reasons"].append({"code": "too_many_unpriced", "message": "not available yet: too many cards "
                                                                           "without a price in both markets"})
        return res
    except Quarantine as q:
        doc["status"] = "quarantined"
        doc["reasons"].append({"code": q.code, "message": f"not available yet: {q.message}"})
        doc["markets"] = {}
        return Result(pid, doc)
    except Exception as e:  # noqa: BLE001 - an engine error never becomes a number; it is reported in status.json
        doc["status"] = "quarantined"
        doc["reasons"].append({"code": "engine_error", "message": f"not available yet: engine error "
                                                                  f"({type(e).__name__}: {e})"})
        doc["markets"] = {}
        return Result(pid, doc)


def mc_stats(m: str, sim: np.ndarray, se: np.ndarray, exact: np.ndarray, seed: int) -> dict:
    """One market's `mc` from its STRIDE simulated rows (full value, then sellable at each threshold, same draws);
    a simulated mean > Z_MAX standard errors from the exact value quarantines the product (DECISIONS 9)."""
    value = float(exact[0])
    refs = [r for r in REFS if r <= max(50.0, 20 * value)]
    st = mc.summarize(sim[0], value, refs, se=se[0])
    st["seed"] = seed
    st["sellable_by"] = {}
    st["zero_share_by"] = {}
    for j, t in enumerate(THRESHOLDS):
        sj = mc.summarize(sim[1 + j], float(exact[1 + j]), refs, hist=False, se=se[1 + j])
        st["sellable_by"][f"{t:g}"] = {k: sj[k] for k in ("mean", "stderr", "z", "median", "p10", "p90")}
        st["zero_share_by"][f"{t:g}"] = float((sim[1 + j] == 0).mean())
    above = [j for j, t in enumerate(THRESHOLDS) if t > 0]   # DECISIONS 119: "0" is the top-level hist and tails
    st["sellable_hist_range"], hists = mc.sellable_hists([sim[1 + j] for j in above], refs)
    for j, h in zip(above, hists):
        st["sellable_by"][f"{THRESHOLDS[j]:g}"].update(h)
    bad = [(lab, z) for lab, z in [("full", st["z"])] + [(f"sellable@{t}", x["z"]) for t, x in st["sellable_by"].items()]
           if not abs(z) <= Z_MAX]
    if bad:
        raise Quarantine("z_check", f"{m}: simulated mean disagrees with the exact value "
                                    f"({', '.join(f'{lab} z={z:.2f}' for lab, z in bad)})")
    return st


SPIKE_NOTE_SHARE = 0.01   # a replaced or kept-low card price is named when worth >= 1% of the market's value
