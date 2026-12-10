"""Random-sample check of the v0.6 engine against the independent reference (Quinn2, v0.6 step 4).

    .venv\\Scripts\\python pipeline\\verify\\sample_check.py SEED [--out DIR] [--reuse] [--mc-n 20000] [--md PATH]

1. Loads MTGJSON (AllPrintings, AllPricesToday, ECB) from pipeline/cache itself, picks ~33 sealed products with a
   stratified random draw (seeded; seed printed), builds a reference fixture for exactly those products.
2. Runs the engine on only those products (`build_products.py --offline --workers 1 --out DIR <uuids>`; DIR is not
   data/out). `--reuse` skips the run and reads DIR.
3. For each product and market: exact value with reference.py (full, and sellable at thresholds 0/1/2/5 = a card priced
   strictly below the threshold counts 0), a separately written numpy Monte Carlo (packs as montecarlo.py: own price
   and finish lookup), then compares with the engine:
     exact      engine value / sellable_by[t]  vs reference, relative tolerance 1e-6
     MC         reference exact vs our MC mean, within 4 standard errors (full and t=2)
     MC vs eng  engine value vs our MC mean, within 4 standard errors
     share      engine share_worth_more(_by[t]) vs our MC share, within 4 combined binomial standard errors
     shown      engine `shown` vs reference rule (unpriced value share <= 10%)
4. Hand-checks one tiny product by arithmetic printed line by line. Writes the markdown summary.

Never imports pipeline/ev.py, build_data.py or pipeline/products (the engine is only run as a subprocess and its JSON
read). Does not modify reference.py or montecarlo.py; it reuses them (Pricer, expected_copies, contents_ev, _price, _finish).
"""
import argparse
import gzip
import json
import lzma
import math
import os
import random
import re
import subprocess
import sys
import tempfile
import time
from fractions import Fraction

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import montecarlo as M  # noqa: E402
import reference as R  # noqa: E402

CACHE = os.path.join(ROOT, "pipeline", "cache")
THRESH = (0.0, 1.0, 2.0, 5.0)
MARKETS = R.MARKETS
REL_TOL = 1e-6
DECK_BOARDS = ("commander", "displayCommander", "mainBoard", "sideBoard", "planes", "schemes", "tokens")
CARD_FIELDS = ("uuid", "name", "setCode", "number", "rarity", "finishes", "side", "layout", "otherFaceIds")


# ---------------------------------------------------------------------------------------------------- data
def load_world():
    t = time.time()
    ap = json.load(lzma.open(os.path.join(CACHE, "AllPrintings.json.xz"), "rt", encoding="utf-8"))
    D = ap["data"]
    pt = json.load(gzip.open(os.path.join(CACHE, "AllPricesToday.json.gz"), "rt", encoding="utf-8"))
    ecb = open(os.path.join(CACHE, "ecb_eurofxref_daily.xml"), encoding="utf-8").read()
    rate = float(re.search(r"currency='USD' rate='([0-9.]+)'", ecb).group(1))
    cards = {}
    for st in D.values():
        for c in st.get("cards", []) + st.get("tokens", []):
            cards[c["uuid"]] = c
    sealed = {p["uuid"]: p for st in D.values() for p in st.get("sealedProduct", [])}
    return dict(D=D, meta=ap["meta"], pt=pt, rate=rate, cards=cards, sealed=sealed, secs=time.time() - t)


def build_fixture(W, uuids):
    """Reference fixture (format of fixtures/inputs.json) for the given sealed uuids. Raises KeyError if the data
    references something absent from MTGJSON (the caller records that product as 'reference cannot value')."""
    D, cards_by_uuid, sealed_by_uuid = W["D"], W["cards"], W["sealed"]
    sealed, boosters, decks, card_uuids = {}, {}, {}, set()

    def walk_contents(contents):
        for kind, items in contents.items():
            for it in items:
                if kind == "sealed":
                    walk_sealed(sealed_by_uuid[it["uuid"]])
                elif kind == "pack":
                    key = f"{it['set'].upper()}/{it['code']}"
                    if key not in boosters:
                        b = D[it["set"].upper()]["booster"][it["code"]]
                        boosters[key] = b
                        for sh in b["sheets"].values():
                            card_uuids.update(sh["cards"])
                elif kind == "deck":
                    key = f"{it['set'].upper()}/{it['name']}"
                    if key not in decks:
                        dk = next(d for d in D[it["set"].upper()]["decks"] if d["name"] == it["name"])
                        decks[key] = {k: dk.get(k, []) for k in ("code", "name", "type") + DECK_BOARDS}
                        for bd in DECK_BOARDS:
                            card_uuids.update(e["uuid"] for e in dk.get(bd, []))
                elif kind == "card":
                    card_uuids.add(it["uuid"])
                elif kind == "variable":
                    for cf in it["configs"]:
                        walk_contents({k: v for k, v in cf.items() if k != "variable_config"})

    def walk_sealed(p):
        if p["uuid"] in sealed:
            return
        sealed[p["uuid"]] = {k: p[k] for k in ("uuid", "name", "setCode", "category", "subtype", "contents", "cardCount")
                             if k in p}
        walk_contents(p.get("contents", {}))

    for u in uuids:
        walk_sealed(sealed_by_uuid[u])
    for u in list(card_uuids):
        c = cards_by_uuid.get(u)
        if c:
            card_uuids.update(c.get("otherFaceIds", []))
    cards = {u: {k: cards_by_uuid[u][k] for k in CARD_FIELDS if k in cards_by_uuid[u]}
             for u in sorted(card_uuids) if u in cards_by_uuid}
    prices = {}
    for u in cards:
        paper = W["pt"]["data"].get(u, {}).get("paper", {})
        row = {}
        for mk in MARKETS:
            m = paper.get(mk)
            if not m:
                continue
            fin = {}
            for f, series in m.get("retail", {}).items():
                if series:
                    fin[f] = series[max(series)]
            if fin:
                row[mk] = fin
        if row:
            prices[u] = row
    return {"snapshot": {"ecb_usd_per_eur": W["rate"]}, "sealed": sealed, "boosters": boosters, "decks": decks,
            "cards": cards, "prices": prices}


# ---------------------------------------------------------------------------------------------------- sampling
def classify(p, D):
    cat, sub, name, s = p.get("category"), p.get("subtype"), p.get("name", ""), p.get("setCode")
    rel = D.get(s, {}).get("releaseDate", "9999")
    tags = set()
    if cat == "booster_pack":
        tags.add({"set": "set pack", "collector": "collector pack", "play": "play pack", "draft": "draft pack",
                  "theme": "theme pack"}.get(sub, "other pack"))
    if cat == "booster_box":
        tags.add("box")
    if cat == "booster_case":
        tags.add("case")
    if cat == "bundle":
        tags.add("bundle")
    if cat == "deck":
        tags.add("deck")
    if s == "SLD":
        tags.add("secret lair")
    if cat in ("booster_pack", "booster_box", "deck", "bundle") and rel <= "2003-12-31":
        tags.add("old set")
    if cat == "limited_aid_tool" and sub == "prerelease_kit":
        tags.add("prerelease kit")
    c = p.get("contents", {})
    if c and list(c) == ["card"] and sum(i.get("count", 1) for i in c["card"]) <= 3:
        tags.add("tiny")
    return tags


QUOTA = [("set pack", 3), ("collector pack", 4), ("play pack", 3), ("draft pack", 3), ("theme pack", 1), ("box", 3),
         ("case", 1), ("bundle", 3), ("deck", 3), ("secret lair", 2), ("old set", 2), ("prerelease kit", 1),
         ("tiny", 1)]


def pick_sample(W, rng):
    D = W["D"]
    uu = sorted(W["sealed"])
    tags = {u: classify(W["sealed"][u], D) for u in uu}
    picked, why = [], {}
    for tag, n in QUOTA:
        pool = [u for u in uu if tag in tags[u] and u not in why and W["sealed"][u].get("contents")]
        for u in rng.sample(pool, min(n, len(pool))):
            picked.append(u)
            why[u] = tag
    # hidden market: random packs, keep those the reference hides (unpriced value share > 10%) in some market
    pool = [u for u in uu if W["sealed"][u].get("category") == "booster_pack" and u not in why
            and list(W["sealed"][u].get("contents", {})) == ["pack"]]
    hidden = 0
    for u in rng.sample(pool, min(120, len(pool))):
        if hidden == 3:
            break
        try:
            F = build_fixture(W, [u])
            sh = [R.sealed_ev(F, u, m, R.Pricer(F, m)).unpriced_value_share > R.HIDE_SHARE for m in MARKETS]
        except Exception:  # noqa: BLE001
            continue
        if any(sh):
            picked.append(u)
            why[u] = "hidden market (ref)"
            hidden += 1
    return picked, why


# ---------------------------------------------------------------------------------------------------- exact
class ThresholdPricer(R.Pricer):
    """Sellable value: a card whose (filled) price is strictly below t counts 0."""

    def __init__(self, F, market, t):
        super().__init__(F, market)
        self.t = t

    def price(self, uuid, finish):
        p = super().price(uuid, finish)
        return p if (p is not None and p >= self.t) else None


def ref_exact(F, uuid):
    out = {}
    for m in MARKETS:
        pr = R.Pricer(F, m)
        r = R.sealed_ev(F, uuid, m, pr)
        d = {"full": r.ev, "unpriced_share": r.unpriced_value_share, "unpriced": len(r.unpriced), "flags": sorted(set(r.flags))}
        for t in THRESH:
            d[t] = R.sealed_ev(F, uuid, m, ThresholdPricer(F, m, t)).ev
        out[m] = d
    return out


# ---------------------------------------------------------------------------------------------------- Monte Carlo
class PackSim:
    """Whole packs, numpy. Draws: fixed sheet whole; allowDuplicates (or k == 1) with replacement; otherwise k
    distinct cards by successive weighted sampling (Efraimidis-Spirakis keys). Returns (2, 4, n): market x threshold."""

    def __init__(self, F, key):
        b = F["boosters"][key]
        self.sheets = {}
        for s, sh in b["sheets"].items():
            uu = list(sh["cards"])
            w = np.array([sh["cards"][u] for u in uu], dtype=float)
            P = np.zeros((2, 4, len(uu)))
            for i, m in enumerate(MARKETS):
                for j, u in enumerate(uu):
                    p = M._price(F, u, M._finish(s, sh.get("foil"), F["cards"][u].get("finishes", [])), m)
                    for ti, t in enumerate(THRESH):
                        P[i, ti, j] = p if p >= t else 0.0
            self.sheets[s] = dict(w=w, cum=np.cumsum(w) / w.sum(), P=P, fixed=bool(sh.get("fixed")),
                                  dup=bool(sh.get("allowDuplicates")), fsum=(P * w).sum(axis=2) if sh.get("fixed") else None)
        self.cfgs = b["boosters"]
        cw = np.array([c["weight"] for c in self.cfgs], dtype=float)
        self.ccum = np.cumsum(cw) / cw.sum()

    def draw(self, sh, m, k, rng):
        S = len(sh["w"])
        if sh["dup"] or k == 1 or k > S:
            return np.minimum(np.searchsorted(sh["cum"], rng.random((m, k))), S - 1)
        out = np.empty((m, k), dtype=np.int64)
        step = max(1, 4_000_000 // S)
        for a in range(0, m, step):
            keys = -np.log(rng.random((min(step, m - a), S))) / sh["w"]
            out[a:a + step] = np.argpartition(keys, k - 1, axis=1)[:, :k]
        return out

    def sim(self, n, rng):
        ci = np.minimum(np.searchsorted(self.ccum, rng.random(n)), len(self.cfgs) - 1)
        tot = np.zeros((2, 4, n))
        for c in np.unique(ci):
            rows = np.flatnonzero(ci == c)
            m = len(rows)
            acc = np.zeros((2, 4, m))
            for s, k in self.cfgs[c]["contents"].items():
                sh = self.sheets[s]
                if sh["fixed"]:
                    acc += sh["fsum"][:, :, None]
                elif k:
                    idx = self.draw(sh, m, k, rng)
                    acc += sh["P"][:, :, idx].sum(axis=3)
            tot[:, :, rows] = acc
        return tot


class ContentsSim:
    def __init__(self, F):
        self.F, self.packs = F, {}
        self.cache = {}

    def pack(self, key):
        if key not in self.packs:
            self.packs[key] = PackSim(self.F, key)
        return self.packs[key]

    def const(self, ev_fn):
        return ev_fn

    def npacks(self, contents):
        tot = 0
        for kind, items in contents.items():
            for it in items:
                c = it.get("count", 1)
                if kind == "pack":
                    tot += c
                elif kind == "sealed":
                    tot += c * self.npacks(self.F["sealed"][it["uuid"]].get("contents", {}))
                elif kind == "variable":
                    tot += c * max([self.npacks({k: v for k, v in cf.items() if k != "variable_config"}) for cf in it["configs"]] or [0])
        return tot

    def constant(self, contents):
        """Exact (2,4) of the non-random parts (decks, cards) via reference.contents_ev with the threshold pricers."""
        out = np.zeros((2, 4))
        for i, m in enumerate(MARKETS):
            for ti, t in enumerate(THRESH):
                pr = ThresholdPricer(self.F, m, t)
                out[i, ti] = R.contents_ev(self.F, contents, m, pr).ev
        return out

    def sim(self, contents, n, rng):
        tot = np.zeros((2, 4, n))
        for kind, items in contents.items():
            for it in items:
                c = it.get("count", 1)
                if kind == "pack":
                    ps = self.pack(f"{it['set'].upper()}/{it['code']}")
                    for _ in range(c):
                        tot += ps.sim(n, rng)
                elif kind == "sealed":
                    sub = self.F["sealed"][it["uuid"]].get("contents", {})
                    for _ in range(c):
                        tot += self.sim(sub, n, rng)
                elif kind in ("deck", "card"):
                    tot += self.constant({kind: [it]})[:, :, None]
                elif kind == "variable":
                    cfgs = it["configs"]
                    ps = []
                    for cf in cfgs:
                        vc = cf.get("variable_config")
                        ps.append(Fraction(vc[0]["chance"], vc[0]["weight"]) if vc else None)
                    if None in ps:
                        ps = [Fraction(1, len(cfgs))] * len(cfgs)
                    cum = np.cumsum([float(p) for p in ps])
                    pick = np.minimum(np.searchsorted(cum, rng.random(n) * cum[-1]), len(cfgs) - 1)
                    for _ in range(c):
                        for j, cf in enumerate(cfgs):
                            rows = np.flatnonzero(pick == j)
                            if len(rows):
                                sub = {k: v for k, v in cf.items() if k != "variable_config"}
                                tot[:, :, rows] += self.sim(sub, len(rows), rng)
                elif kind == "other":
                    pass
        return tot


def mc_product(F, uuid, n_max, rng, price):
    """-> dict market -> {...} or a reason string. n shrinks with the number of packs in the product."""
    cs = ContentsSim(F)
    contents = F["sealed"][uuid].get("contents", {})
    npk = cs.npacks(contents)
    if npk == 0:
        return "no random part (exact only)"
    n = int(min(n_max, max(4000, 3_000_000 // max(npk, 1))))
    tot = cs.sim(contents, n, rng)
    out = {"n": n, "packs": npk}
    for i, m in enumerate(MARKETS):
        d = {}
        for ti, t in enumerate(THRESH):
            x = tot[i, ti]
            mu, sd = float(x.mean()), float(x.std(ddof=1))
            d[t] = {"mean": mu, "se": sd / math.sqrt(n)}
            if price.get(m):
                d[t]["share"] = float((x >= price[m]).mean())
        out[m] = d
    return out


# ---------------------------------------------------------------------------------------------------- compare
def rel(a, b):
    return abs(a - b) / max(abs(b), 1e-9)


def compare(doc, ref, mc):
    """-> (list of check dicts, list of failure strings)."""
    checks, fails = [], []
    for m in MARKETS:
        e, r = doc["markets"][m], ref[m]
        label = "EUR" if m == "cardmarket" else "USD"
        worst = 0.0
        for t in THRESH:
            ev = e["sellable_by"][f"{t:g}"]
            worst = max(worst, rel(ev, r[t]))
            if rel(ev, r[t]) > REL_TOL:
                fails.append(f"{label} sellable@{t:g}: engine {ev:.9g} ref {r[t]:.9g} (rel {rel(ev, r[t]):.2e})")
        worst = max(worst, rel(e["value"], r["full"]))
        if rel(e["value"], r["full"]) > REL_TOL:
            fails.append(f"{label} value: engine {e['value']:.9g} ref {r['full']:.9g} (rel {rel(e['value'], r['full']):.2e})")
        shown_ref = r["unpriced_share"] <= R.HIDE_SHARE
        if bool(e["shown"]) != shown_ref:
            fails.append(f"{label} shown: engine {e['shown']} ref share {r['unpriced_share']:.4f}")
        cov = e.get("coverage", {}).get("value_share_unpriced")
        if cov is not None and abs(cov - r["unpriced_share"]) > 1e-4:
            fails.append(f"{label} unpriced share: engine {cov:.6f} ref {r['unpriced_share']:.6f}")
        zmax, shmax = None, None
        if isinstance(mc, dict):
            zs = []
            for t in THRESH:
                x = mc[m][t]
                se = max(x["se"], 1e-12)
                for nm, val in (("ref", r[t if t else 0.0]), ("engine", e["sellable_by"][f"{t:g}"])):
                    z = (x["mean"] - val) / se if x["se"] > 0 else (0.0 if abs(x["mean"] - val) < 1e-9 else 99.0)
                    zs.append(abs(z))
                    if abs(z) > 4:
                        fails.append(f"{label} MC@{t:g} vs {nm} exact: z={z:.1f} (MC {x['mean']:.6g} ± {x['se']:.2g}, exact {val:.6g})")
            zmax = max(zs)
            pp = e.get("pack_price") or {}
            if pp.get("value") is not None and "share" in mc[m][0.0]:
                shs = []
                nE = (e.get("mc") or {}).get("n") or 0
                for t in THRESH:
                    mine = mc[m][t]["share"]
                    eng = pp["share_worth_more_by"][f"{t:g}"]
                    if nE:
                        se = math.sqrt(max(mine * (1 - mine), 0) / mc["n"] + max(eng * (1 - eng), 0) / nE)
                        se = max(se, 1.0 / math.sqrt(mc["n"]) / 4)   # a 0/1 share still carries sampling noise
                        z = abs(mine - eng) / se
                    else:
                        z = 0.0 if abs(mine - eng) < 1e-9 else 99.0
                    shs.append(z)
                    if z > 4:
                        fails.append(f"{label} share@{t:g}: engine {eng:.4f} ours {mine:.4f} (z={z:.1f})")
                shmax = max(shs)
        checks.append(dict(market=m, rel=worst, z=zmax, share_z=shmax, ev=e["value"], ref=r["full"], shown=e["shown"]))
    return checks, fails


# ---------------------------------------------------------------------------------------------------- hand check
def hand_check(F, uuid, doc):
    """Arithmetic for a tiny fixed product: count x price per card, summed by hand, versus the engine."""
    lines = [f"Hand check: {F['sealed'][uuid]['name']} ({uuid[:8]})", ""]
    contents = F["sealed"][uuid]["contents"]
    ok = True
    for m, cur in (("cardmarket", "EUR"), ("tcgplayer", "USD")):
        tot, rows = 0.0, []
        for it in contents.get("card", []):
            u, c = it["uuid"], it.get("count", 1)
            fin = R.card_item_finish(it)
            raw = F["prices"].get(u, {}).get(m, {}).get(fin)
            how = "own price"
            if raw is None:
                o = "tcgplayer" if m == "cardmarket" else "cardmarket"
                oth = F["prices"].get(u, {}).get(o, {}).get(fin)
                if oth is not None:
                    raw = round(oth * F["snapshot"]["ecb_usd_per_eur"] if m == "tcgplayer" else oth / F["snapshot"]["ecb_usd_per_eur"], 2)
                    how = f"other market {oth} x ECB {F['snapshot']['ecb_usd_per_eur']} (rounded to the cent)"
                else:
                    raw, how = 0.0, "no price in either market, counts 0"
            rows.append(f"  {c} x {F['cards'][u]['name']} [{fin}] = {c} x {raw} ({how})")
            tot += c * raw
        e = doc["markets"][m]["value"]
        ok &= abs(tot - e) < 1e-6 * max(1, abs(tot))
        lines += [f"{cur}:"] + rows + [f"  sum = {tot:.4f}; engine value {e:.4f}; sellable@2 engine "
                                         f"{doc['markets'][m]['sellable_by']['2']:.4f}", ""]
    lines.append("Result: " + ("agrees" if ok else "DISAGREES"))
    return lines, ok


# ---------------------------------------------------------------------------------------------------- main
def run_engine(uuids, out, log):
    py = os.path.join(ROOT, ".venv", "Scripts", "python.exe")
    if not os.path.exists(py):
        py = sys.executable
    t = time.time()
    r = subprocess.run([py, os.path.join(ROOT, "pipeline", "build_products.py"), "--offline", "--workers", "1",
                        "--out", out] + uuids, capture_output=True, text=True, cwd=ROOT)
    secs = time.time() - t
    open(log, "w", encoding="utf-8").write(r.stdout[-20000:] + "\n" + r.stderr[-5000:])
    if r.returncode:
        raise SystemExit(f"engine failed ({r.returncode}); see {log}")
    return secs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("seed", type=int)
    ap.add_argument("--out", default=os.path.join(tempfile.gettempdir(), "sample_check_out"))
    ap.add_argument("--reuse", action="store_true", help="read --out instead of running the engine")
    ap.add_argument("--mc-n", type=int, default=20000)
    ap.add_argument("--md", default=os.path.join(HERE, "SAMPLE_2026-12.md"))
    a = ap.parse_args()
    T0 = time.time()
    print("seed", a.seed)
    rng = random.Random(a.seed)
    W = load_world()
    print(f"MTGJSON {W['meta']['version']} loaded in {W['secs']:.0f}s; ECB {W['rate']}")
    picked, why = pick_sample(W, rng)
    print(f"sample: {len(picked)} products")
    os.makedirs(a.out, exist_ok=True)
    eng_s = None
    if not a.reuse:
        eng_s = run_engine(picked, a.out, os.path.join(a.out, "engine.log"))
        print(f"engine run: {eng_s:.0f}s")
    docs = {}
    pdir = os.path.join(a.out, "products")
    for f in os.listdir(pdir):
        d = json.load(open(os.path.join(pdir, f), encoding="utf-8"))
        docs[d["uuid"]] = d
    status = json.load(open(os.path.join(a.out, "status.json"), encoding="utf-8"))
    skipped = {s["uuid"]: s["reason"] for s in status["skipped"]}

    rows, mism, cannot, hand = [], [], [], None
    mcrng = np.random.default_rng(a.seed)
    t_ref = time.time()
    for u in picked:
        p = W["sealed"][u]
        row = dict(uuid=u, name=p["name"], set=p["setCode"], stratum=why[u], cat=f"{p.get('category')}/{p.get('subtype')}")
        if u in skipped:
            row["result"] = f"engine skipped ({skipped[u]['code']})"
            rows.append(row)
            continue
        doc = docs[u]
        row["id"], row["kind"], row["status"] = doc["id"], doc["kind"], doc["status"]
        try:
            F = build_fixture(W, [u])
            ref = ref_exact(F, u)
        except Exception as ex:  # noqa: BLE001
            row["result"] = "reference cannot value"
            cannot.append((row, f"{type(ex).__name__}: {ex}"))
            rows.append(row)
            continue
        row["flags"] = sorted({f for m in MARKETS for f in ref[m]["flags"]})
        if doc["status"] != "ok":
            row["result"] = "engine quarantined: " + "; ".join(x["code"] for x in doc["reasons"])
            row["ref"] = {m: ref[m]["full"] for m in MARKETS}
            rows.append(row)
            continue
        price = {m: (doc["markets"][m].get("pack_price") or {}).get("value") for m in MARKETS}
        try:
            mc = mc_product(F, u, a.mc_n, mcrng, price)
        except Exception as ex:  # noqa: BLE001
            mc = f"MC failed: {type(ex).__name__}: {ex}"
            cannot.append((row, mc))
        checks, fails = compare(doc, ref, mc)
        row.update(checks=checks, mc=mc if isinstance(mc, str) else f"n={mc['n']}, {mc['packs']} packs",
                   has_price=any(price.values()))
        row["result"] = "match" if not fails else "MISMATCH"
        if fails:
            mism.append((row, fails))
        rows.append(row)
        if "tiny" in row["stratum"] and hand is None and list(F["sealed"][u]["contents"]) == ["card"]:
            hand = hand_check(F, u, doc)
    ref_s = time.time() - t_ref

    # ---------- markdown
    n_checked = sum(1 for r in rows if "checks" in r)
    n_match = sum(1 for r in rows if r["result"] == "match")
    md = [f"# Sample check of the v0.6 engine, seed {a.seed}", "",
          f"Snapshot: MTGJSON {W['meta']['version']}, prices {W['pt']['meta']['date']}, ECB {W['rate']} USD/EUR. "
          f"Script: `pipeline/verify/sample_check.py {a.seed}`. Engine run on only these {len(picked)} products "
          f"(`build_products.py --offline`, one worker, default 100k simulated products).", "",
          f"**{n_match} of {n_checked} checked products match** "
          f"({len(picked)} drawn; {sum(1 for r in rows if r['result'].startswith('engine skipped'))} skipped by the engine, "
          f"{sum(1 for r in rows if r['result'].startswith('engine quarantined'))} quarantined, "
          f"{len(cannot)} the reference cannot value).", "",
          "Checks per product and market: engine value and sellable value at thresholds 0, 1, 2, 5 vs the reference exact "
          f"(relative {REL_TOL:g}); our separately written numpy Monte Carlo vs both exacts (4 standard errors); the share of "
          "packs worth at least the price (full and at each threshold) vs our simulation (4 combined binomial standard errors); "
          "the `shown` flag and unpriced value share vs the 10% rule.", "",
          "| product | stratum | kind | EUR engine | EUR ref | USD engine | USD ref | max rel diff | max MC z | max share z | MC sample | result |",
          "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|"]
    for r in rows:
        if "checks" in r:
            c, t = r["checks"]
            zs = [x for x in (c["z"], t["z"]) if x is not None]
            ss = [x for x in (c["share_z"], t["share_z"]) if x is not None]
            hid = "".join(" (hidden)" if not x["shown"] else "" for x in (c,))
            md.append(f"| {r['id']} | {r['stratum']} | {r['kind']} | {c['ev']:.4f}{hid} | {c['ref']:.4f} | "
                      f"{t['ev']:.4f}{' (hidden)' if not t['shown'] else ''} | {t['ref']:.4f} | "
                      f"{max(c['rel'], t['rel']):.1e} | {max(zs) if zs else float('nan'):.2f} | {max(ss) if ss else float('nan'):.2f} | "
                      f"{r['mc']} | {r['result']} |".replace("nan", "-"))
        else:
            md.append(f"| {r.get('id', r['name'])} | {r['stratum']} | {r.get('kind', '-')} | - | - | - | - | - | - | - | - | {r['result']} |")
    md += ["", "## Mismatches", ""]
    if not mism:
        md.append("None.")
    for r, fl in mism:
        md.append(f"- `{r['id']}` ({r['stratum']}, flags: {', '.join(r.get('flags', [])) or '-'})")
        md += [f"  - {x}" for x in fl[:6]]
    md += ["", "## Not valued by the reference", ""]
    if not cannot:
        md.append("None: every non-skipped product in the sample was valued (exact and Monte Carlo).")
    for r, why_ in cannot:
        md.append(f"- `{r.get('id', r['name'])}`: {why_}")
    quar = [r for r in rows if r["result"].startswith("engine quarantined")]
    if quar:
        md += ["", "## Quarantined by the engine (intended behaviour; reference value shown)", ""]
        md += [f"- `{r['id']}`: {r['result']}; reference EUR {r['ref']['cardmarket']:.4f}, USD {r['ref']['tcgplayer']:.4f}" for r in quar]
    sk = [r for r in rows if r["result"].startswith("engine skipped")]
    if sk:
        md += ["", "## Skipped by the engine (out of scope, DECISIONS 77)", ""]
        md += [f"- {r['name']} ({r['set']}): {r['result']}" for r in sk]
    md += ["", "## Hand check", ""]
    if hand:
        md += ["```"] + hand[0] + ["```"]
    else:
        md.append("No tiny fixed product in this sample.")
    md += ["", "## Runtime", "",
           f"Total {time.time() - T0:.0f}s: MTGJSON load {W['secs']:.0f}s, engine run "
           f"{'%.0fs' % eng_s if eng_s else 'reused'}, reference exact and Monte Carlo {ref_s:.0f}s.", "",
           "## Limits of this check", "",
           "- Card and price data are read from the same `pipeline/cache` files the engine reads (a data-fetch bug would not show).",
           "- Pack prices (for the share check) are taken from the engine output; the sealed-price lookup itself is not verified here.",
           "- Our Monte Carlo draws distinct cards on sheets without `allowDuplicates` (successive weighted sampling), the "
           "reference exact is the with-replacement mean: the known open multi-draw issue shows up only as a small, "
           "flagged difference.",
           "- Products inside a case or with more than ~700 packs use a smaller simulation (sample size is in the table)."]
    with open(a.md, "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    print(f"checked {n_checked}, match {n_match}, mismatch {len(mism)}, cannot {len(cannot)}, quarantined {len(quar)}, "
          f"skipped {len(sk)}; wrote {a.md}; {time.time() - T0:.0f}s")
    for r, fl in mism:
        print("MISMATCH", r["id"], r["stratum"], r.get("flags"))
        for x in fl[:4]:
            print("   ", x)
    return 1 if mism else 0


if __name__ == "__main__":
    sys.exit(main())
