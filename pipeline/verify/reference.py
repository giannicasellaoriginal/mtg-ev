"""Independent reference implementation of mtg-ev's expected value (EV), for verification only.

Plain Python, no numpy. Reads only fixtures/inputs.json (see build_fixtures.py). Does not import or read the
production engine. Every modelling choice is a named rule here and is discussed in QUESTIONS.md.

EV at full price: every card at its MTGJSON retail price, a missing price counts as 0.

    python pipeline/verify/reference.py            # prints the table
    python pipeline/verify/reference.py --write    # also rewrites golden.json
"""
import json
import os
import sys
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, "fixtures", "inputs.json")
GOLDEN = os.path.join(HERE, "golden.json")
MARKETS = ("cardmarket", "tcgplayer")
CURRENCY = {"cardmarket": "EUR", "tcgplayer": "USD"}

# --- rules (see QUESTIONS.md) -------------------------------------------------------------------
FACE_FALLBACK = True       # Q-faces: a face with no price takes the price of another face of the same card
ETCHED_FALLBACK = False    # Q-finish: an etched card with no etched price is NOT given its foil price
INCLUDE_DISPLAY_COMMANDER = True   # Q-deck: displayCommander is a physical card in the box
INCLUDE_DECK_TOKENS = False        # Q-deck: deck token lists are not counted (none in the pilot)


def load(path=FIXTURE):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class Pricer:
    """Card price lookup with the face rule; records which (uuid, finish) were unpriced."""

    def __init__(self, F, market):
        self.F, self.market = F, market
        self.face_fallbacks = set()

    def raw(self, uuid, finish):
        return self.F["prices"].get(uuid, {}).get(self.market, {}).get(finish)

    def price(self, uuid, finish):
        """Return (price or None)."""
        p = self.raw(uuid, finish)
        if p is None and ETCHED_FALLBACK and finish == "etched":
            p = self.raw(uuid, "foil")
        if p is None and FACE_FALLBACK:
            for other in self.F["cards"].get(uuid, {}).get("otherFaceIds", []):
                q = self.raw(other, finish)
                if q is not None:
                    self.face_fallbacks.add((uuid, finish))
                    p = q
                    break
        if p is not None and not p > 0:      # NaN, 0 or negative -> missing
            p = None
        return p


def sheet_finish(sheet_name, sheet, card):
    """Which price finish a card drawn from this sheet has.

    Non-foil sheet -> normal. Foil sheet: 'etched' in the sheet name -> etched (if the card has it);
    otherwise foil if the card has a foil finish, else etched if that is its only foil-like finish.
    """
    fins = card.get("finishes", [])
    if not sheet.get("foil"):
        return "normal"
    if "etched" in sheet_name.lower() and "etched" in fins:
        return "etched"
    if "foil" in fins:
        return "foil"
    if "etched" in fins:
        return "etched"
    return "foil"


def deck_entry_finish(e):
    if e.get("isEtched"):
        return "etched"
    if e.get("isFoil"):
        return "foil"
    return "normal"


def card_item_finish(it):
    fins = it.get("finishes") or []
    if it.get("etched") or fins == ["etched"]:
        return "etched"
    if it.get("foil"):
        return "foil"
    return "normal"


class Result:
    """EV plus bookkeeping. `unpriced` is the set of reachable (uuid, finish) with no price."""

    def __init__(self):
        self.ev = 0.0
        self.unpriced = set()
        self.reachable = set()
        self.exp_unpriced_copies = 0.0
        self.flags = []

    def add(self, other, k):
        self.ev += k * other.ev
        self.exp_unpriced_copies += k * other.exp_unpriced_copies
        self.unpriced |= other.unpriced
        self.reachable |= other.reachable
        self.flags += [f for f in other.flags if f not in self.flags]


def expected_copies(booster):
    """{(sheet, uuid): expected copies per pack}, exact Fractions.

    E[copies] = sum_config P(config) * n(config, sheet) * w(card) / W(sheet)   (draws treated as independent;
    the mean is the same with or without replacement only when all weights in a sheet are equal - see Q-dupes).
    A `fixed` sheet yields exactly w(card) copies when n == W.
    """
    W = sum(c["weight"] for c in booster["boosters"])
    assert W == booster["boostersTotalWeight"], "config weights do not sum to boostersTotalWeight"
    n_exp = {}
    for cf in booster["boosters"]:
        for s, n in cf["contents"].items():
            n_exp[s] = n_exp.get(s, 0) + Fraction(cf["weight"], W) * n
    out = {}
    for s, en in n_exp.items():
        sh = booster["sheets"][s]
        sw = sum(sh["cards"].values())
        assert sw == sh["totalWeight"], f"sheet {s}: card weights {sw} != totalWeight {sh['totalWeight']}"
        for u, w in sh["cards"].items():
            if sh.get("fixed"):
                # every config that uses a fixed sheet must draw exactly its totalWeight
                for cf in booster["boosters"]:
                    if s in cf["contents"]:
                        assert cf["contents"][s] == sw, f"fixed sheet {s} drawn {cf['contents'][s]} != {sw}"
                out[(s, u)] = en * Fraction(w, sw)   # = P(sheet used) * w
            else:
                out[(s, u)] = en * Fraction(w, sw)
    return out


def pack_ev(F, key, market, pricer=None):
    booster = F["boosters"][key]
    pricer = pricer or Pricer(F, market)
    r = Result()
    for (s, u), ec in expected_copies(booster).items():
        sh = booster["sheets"][s]
        fin = sheet_finish(s, sh, F["cards"][u])
        r.reachable.add((u, fin))
        p = pricer.price(u, fin)
        if p is None:
            r.unpriced.add((u, fin))
            r.exp_unpriced_copies += float(ec)
        else:
            r.ev += float(ec) * p
    if any(sh.get("balanceColors") for sh in booster["sheets"].values()):
        r.flags.append("balanceColors ignored (mean unaffected)")
    if any(sh.get("allowDuplicates") for sh in booster["sheets"].values()):
        r.flags.append("allowDuplicates sheet")
    if any(len(set(sh["cards"].values())) > 1 and any(cf["contents"].get(s, 0) > 1 for cf in booster["boosters"])
           for s, sh in booster["sheets"].items() if not sh.get("fixed") and not sh.get("allowDuplicates")):
        r.flags.append("unequal weights drawn >1 without allowDuplicates (Q-dupes)")
    return r


def deck_ev(F, key, market, pricer):
    dk = F["decks"][key]
    boards = ["commander", "mainBoard", "sideBoard", "planes", "schemes"]
    if INCLUDE_DISPLAY_COMMANDER:
        boards.append("displayCommander")
    if INCLUDE_DECK_TOKENS:
        boards.append("tokens")
    r = Result()
    for b in boards:
        for e in dk.get(b, []):
            fin = deck_entry_finish(e)
            r.reachable.add((e["uuid"], fin))
            p = pricer.price(e["uuid"], fin)
            if p is None:
                r.unpriced.add((e["uuid"], fin))
                r.exp_unpriced_copies += e["count"]
            else:
                r.ev += e["count"] * p
    if dk.get("displayCommander"):
        r.flags.append("deck has displayCommander (%s)" % ("counted" if INCLUDE_DISPLAY_COMMANDER else "not counted"))
    return r


def contents_ev(F, contents, market, pricer, depth=0):
    assert depth < 20, "contents recursion too deep"
    r = Result()
    for kind, items in contents.items():
        for it in items:
            if kind == "pack":
                r.add(pack_ev(F, f"{it['set'].upper()}/{it['code']}", market, pricer), it.get("count", 1))
            elif kind == "sealed":
                r.add(sealed_ev(F, it["uuid"], market, pricer, depth + 1), it.get("count", 1))
            elif kind == "deck":
                r.add(deck_ev(F, f"{it['set'].upper()}/{it['name']}", market, pricer), it.get("count", 1))
            elif kind == "card":
                fin = card_item_finish(it)
                sub = Result()
                sub.reachable.add((it["uuid"], fin))
                p = pricer.price(it["uuid"], fin)
                if p is None:
                    sub.unpriced.add((it["uuid"], fin))
                    sub.exp_unpriced_copies = 1
                else:
                    sub.ev = p
                r.add(sub, it.get("count", 1))
            elif kind == "variable":
                cfgs = it["configs"]
                ps = []
                for cf in cfgs:
                    vc = cf.get("variable_config")
                    ps.append(Fraction(vc[0]["chance"], vc[0]["weight"]) if vc else None)
                if None in ps:
                    ps = [Fraction(1, len(cfgs))] * len(cfgs)
                    r.flags.append("variable without variable_config: uniform")
                if sum(ps) != 1:
                    r.flags.append(f"variable probabilities sum to {float(sum(ps))}")
                for cf, p in zip(cfgs, ps):
                    r.add(contents_ev(F, {k: v for k, v in cf.items() if k != "variable_config"},
                                      market, pricer, depth + 1), float(p))
            elif kind == "other":
                if "other contents valued 0" not in r.flags:
                    r.flags.append("other contents valued 0")
            else:
                raise ValueError(f"unknown contents kind {kind}")
    return r


def sealed_ev(F, uuid, market, pricer=None, depth=0):
    pricer = pricer or Pricer(F, market)
    return contents_ev(F, F["sealed"][uuid].get("contents", {}), market, pricer, depth)


def sealed_price(F, uuid, market):
    """Market price of the sealed product itself: Cardmarket guide `trend`, tcgcsv `marketPrice` (Normal)."""
    sp = F["sealed_prices"].get(uuid, {})
    if market == "cardmarket":
        return (sp.get("cardmarket") or {}).get("trend")
    rows = [r for r in sp.get("tcgplayer", []) if r.get("subTypeName") == "Normal"]
    return rows[0].get("marketPrice") if rows else None


def compute_all(F=None):
    F = F or load()
    out = {}
    for pid, uuid in F["pilots"].items():
        row = {"name": F["sealed"][uuid]["name"], "sealed_uuid": uuid}
        for m in MARKETS:
            pr = Pricer(F, m)
            r = sealed_ev(F, uuid, m, pr)
            row[m] = {
                "currency": CURRENCY[m],
                "ev_full": round(r.ev, 6),
                "unpriced": len(r.unpriced),
                "reachable": len(r.reachable),
                "expected_unpriced_copies": round(r.exp_unpriced_copies, 6),
                "face_fallbacks": len(pr.face_fallbacks),
                "sealed_price": sealed_price(F, uuid, m),
            }
            row["flags"] = sorted(set(r.flags))
        out[pid] = row
    return out


def main():
    F = load()
    res = compute_all(F)
    print(f"{'product':22} {'EV EUR':>9} {'unp':>4} {'EV USD':>9} {'unp':>4}  sealed EUR/USD")
    for pid, row in res.items():
        c, t = row["cardmarket"], row["tcgplayer"]
        print(f"{pid:22} {c['ev_full']:9.2f} {c['unpriced']:4d} {t['ev_full']:9.2f} {t['unpriced']:4d}  "
              f"{c['sealed_price']}/{t['sealed_price']}")
    if "--write" in sys.argv:
        golden = {"snapshot": F["snapshot"], "rules": {
            "FACE_FALLBACK": FACE_FALLBACK, "ETCHED_FALLBACK": ETCHED_FALLBACK,
            "INCLUDE_DISPLAY_COMMANDER": INCLUDE_DISPLAY_COMMANDER, "INCLUDE_DECK_TOKENS": INCLUDE_DECK_TOKENS,
            "missing_price": 0, "sheet_draws": "expected copies = P(config)*n*w/W (with-replacement mean)"},
            "products": res}
        with open(GOLDEN, "w", encoding="utf-8") as f:
            json.dump(golden, f, indent=1, ensure_ascii=False)
        print("wrote", GOLDEN)


if __name__ == "__main__":
    main()
