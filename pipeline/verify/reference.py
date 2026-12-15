"""Independent reference implementation of mtg-ev's expected value (EV), for verification only.

Plain Python, no numpy. Reads only fixtures/inputs.json (see build_fixtures.py). Does not import or read the
production engine. Every modelling choice is a named rule here and is discussed in QUESTIONS.md.

EV at full price. The golden pilots use the fixture's frozen prices; sample_check.py passes the markets' own.

    python pipeline/verify/reference.py            # prints the table
    python pipeline/verify/reference.py --write    # also rewrites golden.json
"""
import json
import os
import sys
from collections import Counter
from fractions import Fraction
from math import comb

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, "fixtures", "inputs.json")
GOLDEN = os.path.join(HERE, "golden.json")
MARKETS = ("cardmarket", "tcgplayer")
CURRENCY = {"cardmarket": "EUR", "tcgplayer": "USD"}

# --- rules (see QUESTIONS.md) -------------------------------------------------------------------
DECK_BOARDS = ("commander", "mainBoard", "sideBoard", "planes", "schemes", "displayCommander", "tokens")  # 71, 115
CROSS_MARKET_FILL = True   # DECISIONS 52/70: missing price -> other market's price x ECB, rounded to the cent
SUCCESSIVE = True          # DECISIONS 80: successive weighted draws without replacement, unless allowDuplicates
HIDE_SHARE = 0.10          # DECISIONS 70: a market is not shown when its unpriced value share exceeds 10%


def load(path=FIXTURE):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class Pricer:
    """Card price lookup (DECISIONS 52/70).

    1. this market's price for the exact finish (face rule: another face of the same card may supply it);
    2. else the other market's price for the same card and finish, converted at the ECB rate (USD per EUR) and
       rounded to the cent - recorded in `filled` with its value;
    3. else None (= 0, recorded by the caller as unpriced).
    Any price is raised to the market's cheapest listing in F["floors"] (if given) and is then its own (DECISIONS 125);
    F["borrowed"] = own prices rule 113 took from the other market, which count as filled.
    """

    def __init__(self, F, market):
        self.F, self.market = F, market
        self.face_fallbacks = set()
        self.filled = {}          # (uuid, finish) -> converted price used
        self.rate = F.get("snapshot", {}).get("ecb_usd_per_eur")

    def raw(self, uuid, finish, market=None):
        return self.F["prices"].get(uuid, {}).get(market or self.market, {}).get(finish)

    def own(self, uuid, finish, market=None):
        """Price in one market only (face rule and floor applied), or None."""
        p = self.raw(uuid, finish, market)
        if p is None:
            for other in self.F["cards"].get(uuid, {}).get("otherFaceIds", []):
                q = self.raw(other, finish, market)
                if q is not None:
                    self.face_fallbacks.add((uuid, finish))
                    p = q
                    break
        if p is not None and not p > 0:      # NaN, 0 or negative -> missing
            p = None
        return p and self.raised(p, uuid, finish, market)

    def raised(self, p, uuid, finish, market=None):
        return max(p, self.F.get("floors", {}).get(uuid, {}).get(market or self.market, {}).get(finish) or 0)

    def price(self, uuid, finish):
        """Return (price or None), with the cross-market fill."""
        p = self.own(uuid, finish)
        if p is not None and (uuid, self.market, finish) in self.F.get("borrowed", ()):
            self.filled[(uuid, finish)] = p
        if p is None and CROSS_MARKET_FILL and self.rate:
            other = "tcgplayer" if self.market == "cardmarket" else "cardmarket"
            q = self.own(uuid, finish, other)
            if q is not None:
                conv = q * self.rate if self.market == "tcgplayer" else q / self.rate
                p = round(conv, 2)
                if not p > 0:
                    p = None
                elif self.raised(p, uuid, finish) > p:
                    p = self.raised(p, uuid, finish)
                else:
                    self.filled[(uuid, finish)] = p
        return p


def sheet_finish(sheet_name, sheet, card):
    """Which price finish a card drawn from this sheet has.

    DECISIONS 69: etched when the sheet name contains "etched", or when the card's finishes have etched but not
    foil; otherwise foil for a foil sheet and normal for a non-foil sheet.
    """
    fins = card.get("finishes", [])
    if "etched" in sheet_name.lower():
        return "etched"
    if not sheet.get("foil"):
        return "normal"
    if "etched" in fins and "foil" not in fins:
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
    """EV plus bookkeeping.

    `unpriced`: reachable (uuid, finish) with no price in THIS market (they are filled from the other market when
    possible, else 0). `filled_value`: expected value contributed by those fills = the estimate of the unpriced value.
    """

    def __init__(self):
        self.ev = 0.0
        self.filled_value = 0.0
        self.unpriced = set()
        self.lines = Counter()     # (slot, uuid, finish) -> expected copies; slot = "SET/code:sheet", board or "card"
        self.exp_unpriced_copies = 0.0
        self.exp_copies = self.exp_missing_copies = 0.0      # missing: no price in either market, tokens apart (115)
        self.flags = []

    def add(self, other, k):
        self.ev += k * other.ev
        self.filled_value += k * other.filled_value
        self.exp_unpriced_copies += k * other.exp_unpriced_copies
        self.exp_copies += k * other.exp_copies
        self.exp_missing_copies += k * other.exp_missing_copies
        self.unpriced |= other.unpriced
        for line, copies in other.lines.items():
            self.lines[line] += k * copies
        self.flags += [f for f in other.flags if f not in self.flags]

    def take(self, pricer, uuid, finish, k, slot):
        """Add k expected copies of (uuid, finish)."""
        self.lines[slot, uuid, finish] += k
        p = pricer.price(uuid, finish)
        self.exp_copies += k
        if p is None and uuid not in pricer.F.get("tokens", ()):
            self.exp_missing_copies += k
        if p is None or (uuid, finish) in pricer.filled:
            self.unpriced.add((uuid, finish))
            self.exp_unpriced_copies += k
            self.filled_value += k * (p or 0.0)
        self.ev += k * (p or 0.0)

    @property
    def unpriced_value_share(self):
        return self.filled_value / self.ev if self.ev > 0 else 0.0

    @property
    def shown(self):
        """DECISIONS 70, 112."""
        missing = self.exp_missing_copies / self.exp_copies if self.exp_copies else 0.0
        return self.ev > 0 and self.unpriced_value_share <= HIDE_SHARE and missing <= HIDE_SHARE


def inclusion_probabilities(weights, k):
    """P(card is among the k cards) for successive weighted sampling without replacement, exact Fractions.

    weights: positive integers, one per card. Returns {weight: inclusion probability of a card of that weight}.
    Method (exponential clocks): successive sampling = ordering cards by independent Exp(w_i) arrival times T_i.
    Card i is in the sample iff fewer than k others arrive before T_i. With x = e^-t every P(T_j < t) = 1 - x^w_j is
    a polynomial, and P(i in) = integral_0^1 w_i x^(w_i - 1) * P(#others before < k | x) dx, a finite sum of
    w_i / (w_i + degree). Cards with equal weight are grouped, so the cost depends on the number of distinct weights.
    Hand check (weights 2,1,1, k=2): P(w=2) = 5/6, P(w=1) = 7/12.
    """
    n = len(weights)
    assert 1 <= k <= n and all(isinstance(w, int) and w > 0 for w in weights)
    cnt = Counter(weights)
    out = {}
    for wt in cnt:
        # poly[r] = {degree: coefficient}: coefficient of y^r (r others already arrived), as a polynomial in x
        poly = [dict() for _ in range(k)]
        poly[0] = {0: 1}
        for w, m in cnt.items():
            m = m - 1 if w == wt else m
            if m == 0:
                continue
            terms = []                           # r' of this class arrived: C(m,r') x^(w(m-r')) (1-x^w)^r'
            for r2 in range(0, min(m, k - 1) + 1):
                t = {}
                for j in range(r2 + 1):
                    t[w * (m - r2 + j)] = t.get(w * (m - r2 + j), 0) + comb(m, r2) * (-1) ** j * comb(r2, j)
                terms.append(t)
            new = [dict() for _ in range(k)]
            for r, pr in enumerate(poly):
                if not pr:
                    continue
                for r2, t in enumerate(terms):
                    if r + r2 >= k:
                        break
                    tgt = new[r + r2]
                    for d1, c1 in pr.items():
                        for d2, c2 in t.items():
                            tgt[d1 + d2] = tgt.get(d1 + d2, 0) + c1 * c2
            poly = new
        total = {}
        for pr in poly:
            for d, c in pr.items():
                total[d] = total.get(d, 0) + c
        out[wt] = sum(Fraction(c * wt, wt + d) for d, c in total.items())
    return out


def sheet_expected_draw_copies(sheet, k):
    """{uuid: expected copies} when k cards are drawn from `sheet` in one pack."""
    cards = sheet["cards"]
    ws = list(cards.values())
    sw = sum(ws)
    linear = SUCCESSIVE is False or sheet.get("allowDuplicates") or len(set(ws)) == 1 or k <= 1
    if not linear and k > len(ws):
        linear = True                            # cannot draw k distinct cards: with-replacement mean (flagged by caller)
    if linear:
        return {u: Fraction(k * w, sw) for u, w in cards.items()}
    inc = inclusion_probabilities(ws, k)
    return {u: inc[w] for u, w in cards.items()}


def expected_copies(booster):
    """{(sheet, uuid): expected copies per pack}, exact Fractions.

    E[copies of c from sheet s] = sum_config P(config) * E_k(c), with E_k(c) = k * w(c) / W(s) when the draws are
    independent (allowDuplicates, equal weights, or k = 1) and the successive-sampling inclusion probability
    otherwise (SUCCESSIVE; `inclusion_probabilities`). A `fixed` sheet yields exactly w(card) copies when n == W.
    """
    W = sum(c["weight"] for c in booster["boosters"])
    assert W == booster["boostersTotalWeight"], "config weights do not sum to boostersTotalWeight"
    k_prob = {}                                   # sheet -> {k: P(config draws k from it)}
    for cf in booster["boosters"]:
        for s, n in cf["contents"].items():
            k_prob.setdefault(s, {})
            k_prob[s][n] = k_prob[s].get(n, 0) + Fraction(cf["weight"], W)
    out = {}
    for s, kp in k_prob.items():
        sh = booster["sheets"][s]
        sw = sum(sh["cards"].values())
        assert sw == sh["totalWeight"], f"sheet {s}: card weights {sw} != totalWeight {sh['totalWeight']}"
        if sh.get("fixed"):
            for k in kp:
                assert k == sw, f"fixed sheet {s} drawn {k} != {sw}"
            for u, w in sh["cards"].items():
                out[(s, u)] = sum(kp.values()) * w
            continue
        for k, pk in kp.items():
            for u, e in sheet_expected_draw_copies(sh, k).items():
                out[(s, u)] = out.get((s, u), 0) + pk * e
    return out


def pack_ev(F, key, market, pricer=None):
    booster = F["boosters"][key]
    pricer = pricer or Pricer(F, market)
    r = Result()
    for (s, u), ec in expected_copies(booster).items():
        sh = booster["sheets"][s]
        fin = sheet_finish(s, sh, F["cards"][u])
        r.take(pricer, u, fin, float(ec), f"{key}:{s}")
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
    r = Result()
    for b in DECK_BOARDS:
        for e in dk.get(b, []):
            fin = deck_entry_finish(e)
            r.take(pricer, e["uuid"], fin, e["count"], b)
    if dk.get("displayCommander"):
        r.flags.append("deck has displayCommander (counted)")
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
                r.take(pricer, it["uuid"], fin, it.get("count", 1), "card")
            elif kind == "variable":
                cfgs = it["configs"]
                ps = []
                for cf in cfgs:
                    vc = cf.get("variable_config")
                    ps.append(Fraction(vc[0]["chance"], vc[0]["weight"]) if vc else None)
                if None in ps:
                    ps = [Fraction(1, len(cfgs))] * len(cfgs)
                    r.flags.append("variable: assumed equal chances")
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
                "reachable": len({line[1:] for line in r.lines}),
                "expected_unpriced_copies": round(r.exp_unpriced_copies, 6),
                "face_fallbacks": len(pr.face_fallbacks),
                "sealed_price": sealed_price(F, uuid, m),
                "unpriced_value_share": round(r.unpriced_value_share, 6),
                "shown": r.shown,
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
              f"{c['sealed_price']}/{t['sealed_price']}  share {c['unpriced_value_share']:.3f}/"
              f"{t['unpriced_value_share']:.3f}" + ("" if c["shown"] and t["shown"] else "  HIDDEN"))
    if "--write" in sys.argv:
        golden = {"snapshot": F["snapshot"], "rules": {
            "CROSS_MARKET_FILL": CROSS_MARKET_FILL, "SUCCESSIVE": SUCCESSIVE, "HIDE_SHARE": HIDE_SHARE,
            "ecb_usd_per_eur": F["snapshot"].get("ecb_usd_per_eur"),
            "missing_price": "this market's price, else the other market's x ECB rounded to the cent, else 0",
            "unpriced": "count of reachable (card, finish) with no price in this market",
            "unpriced_value_share": "value of this market's unpriced cards at the other market's converted price / EV",
            "shown": "value > 0, unpriced_value_share and share of cards priced nowhere <= HIDE_SHARE",
            "finish": "etched if sheet name contains 'etched' or card finishes have etched but not foil; else foil/normal",
            "sheet_draws": "k draws from a sheet without allowDuplicates = successive weighted draws without replacement (exact inclusion probabilities); allowDuplicates, equal weights, fixed: k*w/W"},
            "products": res}
        with open(GOLDEN, "w", encoding="utf-8") as f:
            json.dump(golden, f, indent=1, ensure_ascii=False)
        print("wrote", GOLDEN)


if __name__ == "__main__":
    main()
