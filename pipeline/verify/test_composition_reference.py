"""Independent check of the `composition` field (DECISIONS 85) of every pilot product JSON (data/out/products/).

Written WITHOUT reading pipeline/products/composition.py. Everything is recomputed from the raw MTGJSON booster
configs in fixtures/inputs.json (config weights, sheet draw counts, sheet foil flags, rarities of sheet cards) with
`reference.expected_copies` (successive weighted draws, exact Fractions) and plain config arithmetic:

  - cards per pack and per product (whole numbers, sum of items, sum of parts);
  - every item: its sheets, its `cards` (same in every config), its mixes (`odds`: grouping of configs by the draw
    counts on the item's sheets, p = summed config weight / total weight), its `rarity` (expected cards per pack from
    the item's sheets, by rarity);
  - P(at least one foil/etched card) per pack;
  - every claim in every text (count, foil / etched foil, rarity words, "any rarity", "from <set>", "basic land",
    "1 in N of these from <set>" with its share, "pool of N") against the sheet data: a word is allowed only when the sheet proves it, and a claim the sheet proves
    must not be silently missing;
  - the colour-balance note is in the product's notes (code balance_colors) iff a pack's sheet has balanceColors, and
    never repeated in `composition` (DECISIONS 87).
Offline, runs on the 14 pilots only.
"""
import glob
import itertools
import json
import os
import re
import sys
from collections import Counter, defaultdict
from fractions import Fraction

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import reference as R  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
PRODUCTS = os.path.join(ROOT, "data", "out", "products")
STD = {"common", "uncommon", "rare", "mythic"}
RARITY_WORDS = ["common", "uncommon", "rare", "mythic", "special", "bonus"]
# set code -> the name the text may use (hand-checked against MTGJSON set names)
SET_NAMES = {
    "MKC": "Murders at Karlov Manor Commander", "SPG": "Special Guests", "PLST": "The List",
    "MPS": "Kaladesh Inventions", "H1R": "Modern Horizons 1 Timeshifts",
}
TOL = 1.5e-6   # composition rounds p to 6 decimals


@pytest.fixture(scope="module")
def F():
    return R.load()


@pytest.fixture(scope="module")
def products():
    out = {}
    for f in glob.glob(os.path.join(PRODUCTS, "*.json")):
        d = json.load(open(f, encoding="utf-8"))
        out[d["uuid"]] = d
    return out


# ---------------------------------------------------------------------------------------------- raw structure
def walk(F, uuid, mult=1, acc=None):
    """Expand a sealed product from the RAW sealed table: {boosters: Counter, deck_cards: n, loose_cards: n}."""
    acc = acc if acc is not None else {"packs": Counter(), "deck_cards": 0, "loose": 0, "decks": []}
    c = F["sealed"][uuid]["contents"]
    for p in c.get("pack", []):
        acc["packs"][f"{p['set'].upper()}/{p['code']}"] += mult
    for s in c.get("sealed", []):
        walk(F, s["uuid"], mult * s.get("count", 1), acc)
    for d in c.get("deck", []):
        key = f"{d['set'].upper()}/{d['name']}"
        deck = F["decks"][key]
        n = sum(e["count"] for board in ("commander", "displayCommander", "mainBoard") for e in deck.get(board, []))
        acc["deck_cards"] += mult * n
        acc["decks"].append((mult, n))
    for cd in c.get("card", []):
        acc["loose"] += mult * cd.get("count", 1)
    return acc


def is_etched_sheet(name, sh, F):
    return "etched" in name.lower() or all(F["cards"][u]["finishes"] == ["etched"] for u in sh["cards"])


class Pack:
    """My own view of one booster."""

    def __init__(self, F, key):
        self.F, self.key = F, key
        self.b = F["boosters"][key]
        self.W = sum(c["weight"] for c in self.b["boosters"])
        assert self.W == self.b["boostersTotalWeight"]
        self.exp = R.expected_copies(self.b)            # {(sheet, uuid): Fraction}
        self.cfg = [(Fraction(c["weight"], self.W), c["contents"]) for c in self.b["boosters"]]

    def ncards(self, contents, sheets=None):
        return sum(n for s, n in contents.items() if sheets is None or s in sheets)

    def sheet_props(self, s):
        sh = self.b["sheets"][s]
        cards = [self.F["cards"][u] for u in sh["cards"]]
        etched = is_etched_sheet(s, sh, self.F)
        return {
            "foil": bool(sh.get("foil")) and not etched, "etched": etched,
            "rarities": {c["rarity"] for c in cards},
            "setcodes": Counter(c["setCode"] for c in cards),
            "distinct": len(cards), "balance": bool(sh.get("balanceColors")),
            # DECISIONS 87 wording: every card a basic land (raw MTGJSON supertypes/types), expected copies by set
            "basic": all("Basic" in (c.get("supertypes") or []) and "Land" in (c.get("types") or []) for c in cards),
            "exp_by_code": Counter({c2: sum((v for (s2, u), v in self.exp.items()
                                             if s2 == s and self.F["cards"][u]["setCode"] == c2), Fraction(0))
                                    for c2 in {c["setCode"] for c in cards}}),
        }

    def p_foil(self):
        tot = Fraction(0)
        for p, contents in self.cfg:
            if any(n > 0 and (self.b["sheets"][s].get("foil") or "etched" in s.lower()) for s, n in contents.items()):
                tot += p
        return tot

    def used_sheets(self):
        return {s for _, c in self.cfg for s, n in c.items() if n > 0}

    def rarity_expect(self, sheets):
        e = Counter()
        for (s, u), v in self.exp.items():
            if s in sheets:
                e[self.F["cards"][u]["rarity"]] += v
        return e


# ---------------------------------------------------------------------------------------------- text claims
TERM = re.compile(r"^(\d+) (etched foil |foil )?(.*?)\b(cards?|basic lands?)\b(.*)$")
SHARE = re.compile(r"^(1 in ([\d.]+)|([\d.]+)%) of these from (.+)$")


def share_ok(phrase_m, p):
    """'1 in 4.1' / '80%' against the true share p, within the rounding of the digits shown."""
    if p <= 0:
        return False
    if phrase_m.group(2):
        txt = phrase_m.group(2)
        tol = 0.5 if "." not in txt else 0.05
        return abs(1 / float(p) - float(txt)) <= tol + 1e-9
    txt = phrase_m.group(3)
    tol = 0.5 if "." not in txt else 0.05
    return abs(100 * float(p) - float(txt)) <= tol + 1e-9


def parse_term(t):
    m = TERM.match(t.strip())
    assert m, f"unparseable term: {t!r}"
    n, fin, body, noun, tail = m.groups()
    paren = re.search(r"\((.*)\)", tail)
    tail_np = re.sub(r"\(.*\)", "", tail)
    frm = re.search(r" from (.+?)\s*$", tail_np)
    return {
        "n": int(n), "fin": (fin or "").strip(), "basic": noun.startswith("basic land"),
        "rar": {w for w in RARITY_WORDS if re.search(rf"\b{w}\b", body)},
        "any": "of any rarity" in tail_np, "from": frm.group(1) if frm else None,
        "paren": paren.group(1) if paren else None,
    }


def check_term(pk, term, sheets_n):
    """term: text of one term; sheets_n: [(sheet, n)] merged under this term. Returns list of error strings."""
    errs = []
    t = parse_term(term)
    if t["n"] != sum(n for _, n in sheets_n):
        errs.append(f"{term!r}: count {t['n']} != {sum(n for _, n in sheets_n)}")
    props = [pk.sheet_props(s) for s, _ in sheets_n]
    fin = t["fin"]
    want = "etched foil" if all(p["etched"] for p in props) else "foil" if all(p["foil"] for p in props) else ""
    if any(p["etched"] or p["foil"] for p in props) and want == "" and fin:
        errs.append(f"{term!r}: finish word on a term merging foil and non-foil sheets")
    elif fin != want:
        errs.append(f"{term!r}: finish word {fin!r}, sheets say {want!r}")
    union = set().union(*[p["rarities"] for p in props])
    if t["basic"] or all(p["basic"] for p in props):
        # "basic land" iff every card of the term's sheets is a basic land; it replaces the rarity words
        if not (t["basic"] and all(p["basic"] for p in props)):
            errs.append(f"{term!r}: 'basic land' said={t['basic']}, sheets all basic lands={all(p['basic'] for p in props)}")
        if t["basic"] and (t["rar"] or t["any"]):
            errs.append(f"{term!r}: rarity words on a basic land term")
    elif t["any"]:
        if not STD <= union:
            errs.append(f"{term!r}: 'any rarity' but sheet rarities are {sorted(union)}")
        if t["rar"]:
            errs.append(f"{term!r}: both rarity words and 'any rarity'")
    elif t["rar"] != union:
        errs.append(f"{term!r}: rarity words {sorted(t['rar'])} != sheet rarities {sorted(union)}")
    codes = Counter()
    for p in props:
        codes.update(p["setcodes"])
    src = set(pk.b["sourceSetCodes"])
    # "from X": X must be the set name of the extra source sets, and the claim must be right about all vs some
    names = {SET_NAMES[c] for c in codes if c in SET_NAMES and c not in {pk.key.split("/")[0]}}
    if t["from"]:
        parts = set(re.split(r" and ", t["from"]))
        want_codes = {c for c in codes if c != pk.key.split("/")[0]}
        if not all(codes[c] > 0 for c in want_codes) or {SET_NAMES.get(c) for c in want_codes} != parts:
            errs.append(f"{term!r}: 'from {t['from']}' vs codes {dict(codes)}")
        if set(codes) - set(want_codes):
            errs.append(f"{term!r}: 'from' used but sheet also has cards of {pk.key.split('/')[0]}")
    own = pk.key.split("/")[0]
    others = {c for c in codes if c != own}
    if t["paren"]:
        pm = SHARE.match(t["paren"])
        pool = re.match(r"from a pool of (\d+)$", t["paren"])
        if pm:
            parts = set(re.split(r" and ", pm.group(4)))
            if {SET_NAMES.get(c) for c in others} != parts or not (set(codes) & {own}):
                errs.append(f"{term!r}: 'from {pm.group(4)}' vs codes {dict(codes)}")
            ex = Counter()
            for p_ in props:
                ex.update(p_["exp_by_code"])
            share = sum((v for c2, v in ex.items() if c2 != own), Fraction(0)) / sum(ex.values(), Fraction(0))
            if not share_ok(pm, share):
                errs.append(f"{term!r}: share {pm.group(1)} vs {float(share):.5f} of these from other sets")
        elif pool:
            if sum(p["distinct"] for p in props) != int(pool.group(1)):
                errs.append(f"{term!r}: pool {pool.group(1)} != {sum(p['distinct'] for p in props)}")
        else:
            errs.append(f"{term!r}: unknown parenthetical {t['paren']!r}")
    elif others and not t["from"] and (own in codes or True):
        # the sheet has cards of another set; the text must say so ("from"/"some from") unless the other code is an
        # own-set companion code (none in the pilots)
        errs.append(f"{term!r}: sheet has cards of {sorted(others)} but text does not say so")
    return errs


def assign(terms, sheets_n):
    """Yield every surjective assignment of sheets to terms."""
    for combo in itertools.product(range(len(terms)), repeat=len(sheets_n)):
        if len(set(combo)) == len(terms):
            groups = [[] for _ in terms]
            for sn, g in zip(sheets_n, combo):
                groups[g].append(sn)
            yield groups


def check_text(pk, text, sheets_n):
    """Text is a ' + '-joined list of terms covering `sheets_n` (sheet, draws). Returns (ok, errors)."""
    terms = text.split(" + ")
    best = None
    for groups in assign(terms, sheets_n):
        errs = []
        for tm, g in zip(terms, groups):
            errs += check_term(pk, tm, g)
        if not errs:
            return []
        best = best or errs
    return best if best is not None else [f"no assignment for {text!r}"]


# ---------------------------------------------------------------------------------------------- pack checker
def check_pack(pk, comp, label):
    errs = []
    sheets_drawn = pk.used_sheets()
    # cards per pack
    per_cfg = {pk.ncards(c) for _, c in pk.cfg}
    exp_cards = float(sum(p * pk.ncards(c) for p, c in pk.cfg))
    if abs(comp["cards"] - exp_cards) > 1e-9:
        errs.append(f"{label}: cards {comp['cards']} != {exp_cards}")
    whole = len(per_cfg) == 1
    # items cover every drawn sheet exactly once
    seen = []
    for it in comp["items"]:
        seen += it["sheets"]
    if pk.key != "JMP/jumpstart":
        if Counter(seen) != Counter(sheets_drawn):
            errs.append(f"{label}: item sheets {sorted(seen)} != drawn sheets {sorted(sheets_drawn)}")
    if abs(sum(i.get("cards", i.get("avg")) for i in comp["items"]) - comp["cards"]) > 1e-9:
        errs.append(f"{label}: items do not sum to cards")
    for it in comp["items"]:
        S = set(it["sheets"])
        tag = f"{label} {it['text']!r}"
        if pk.key == "JMP/jumpstart":
            n = len(pk.cfg)
            wts = {p for p, _ in pk.cfg}
            if not (it["text"] == f"one of {n} set packs of {comp['cards']:.0f} cards, each equally likely"
                    and len(wts) == 1 and not whole is False and it["cards"] == 20):
                errs.append(f"{tag}: JMP text/uniformity")
            continue
        per = [pk.ncards(c, S) for _, c in pk.cfg]
        if "cards" in it:
            if set(per) != {it["cards"]}:
                errs.append(f"{tag}: cards {it['cards']} not constant {sorted(set(per))}")
        else:
            avg = float(sum(p * n for (p, _), n in zip(pk.cfg, per)))
            if abs(avg - it["avg"]) > 1e-5 or len(set(per)) == 1:
                errs.append(f"{tag}: avg {it['avg']} vs {avg}")
        # mixes
        mixes = defaultdict(Fraction)
        for p, c in pk.cfg:
            key = tuple(sorted((s, n) for s, n in c.items() if s in S and n > 0))
            mixes[key] += p
        if "odds" in it:
            if len(mixes) < 2:
                errs.append(f"{tag}: odds given but only one mix exists")
            if len(it["odds"]) != len(mixes):
                errs.append(f"{tag}: {len(it['odds'])} odds vs {len(mixes)} mixes")
            if abs(sum(o["p"] for o in it["odds"]) - 1) > 1e-5:
                errs.append(f"{tag}: odds do not sum to 1")
            if sorted(round(float(v), 6) for v in mixes.values()) != sorted(round(o["p"], 6) for o in it["odds"]):
                errs.append(f"{tag}: p values {sorted(round(float(v), 6) for v in mixes.values())} vs "
                            f"{sorted(o['p'] for o in it['odds'])}")
            else:
                # pair each text with a mix of the same p whose claims hold
                pool = [(k, float(v)) for k, v in mixes.items()]
                for o in it["odds"]:
                    cands = [k for k, v in pool if abs(v - o["p"]) <= TOL]
                    res = [check_text(pk, o["text"], list(k)) for k in cands]
                    if not cands or all(res):
                        errs.append(f"{tag}: odds text {o['text']!r} p={o['p']}: {res[0] if res else 'no mix'}")
                    else:
                        ok = next(k for k, r in zip(cands, res) if not r)
                        pool.remove(next(x for x in pool if x[0] == ok))
        else:
            if len(mixes) != 1:
                errs.append(f"{tag}: {len(mixes)} mixes but no odds")
            else:
                # the item text covers the sheets with draws summed (per config they are constant here)
                k = next(iter(mixes))
                errs += [f"{tag}: {e}" for e in check_text_item(pk, it["text"], k)]
        # rarity expectation
        e = pk.rarity_expect(S)
        mixed = len({r for s in S for r in pk.sheet_props(s)["rarities"]}) > 1
        if "rarity" in it:
            got = it["rarity"]
            if set(got) != {r for r in e if e[r] > 0}:
                errs.append(f"{tag}: rarity keys {sorted(got)} vs {sorted(r for r in e if e[r] > 0)}")
            for r, v in got.items():
                if abs(v - float(e[r])) > TOL:
                    errs.append(f"{tag}: rarity {r} {v} vs {float(e[r])}")
            if abs(sum(got.values()) - sum(float(v) for v in e.values())) > 1e-5:
                errs.append(f"{tag}: rarity sum")
        elif mixed and "odds" not in it:
            errs.append(f"{tag}: mixes rarities {sorted({r for s in S for r in pk.sheet_props(s)['rarities']})} "
                        f"but has no rarity breakdown (omission)")
    # foil
    pf = float(pk.p_foil())
    if 0 < pf < 1:
        if "foil" not in comp or abs(comp["foil"] - pf) > TOL:
            errs.append(f"{label}: foil {comp.get('foil')} vs {pf}")
    elif "foil" in comp:
        errs.append(f"{label}: foil given but p={pf}")
    # note: colour balancing is stated once, in the product's notes (checked in the test below), never here
    notes = comp.get("notes", [])
    if any("balanced" in n.lower() for n in notes):
        errs.append(f"{label}: colour-balance note in the composition (it belongs to the product notes) {notes}")
    if set(comp) - {"cards", "items", "foil", "notes", "name"}:
        errs.append(f"{label}: unexpected keys {set(comp)}")
    return errs


def check_text_item(pk, text, mix):
    """Item text without odds: may be '<N> ... cards' (single term over all sheets of the item)."""
    return check_text(pk, text, list(mix))


# ---------------------------------------------------------------------------------------------- tests
def pilot_cases(F):
    return sorted(F["pilots"].items())


def test_all_pilots_have_composition(F, products):
    assert len(F["pilots"]) == 14
    for pid, uuid in F["pilots"].items():
        assert "composition" in products[uuid], pid


def test_compositions_against_raw_boosters(F, products):
    errors, claims = [], 0
    for pid, uuid in pilot_cases(F):
        comp = products[uuid].get("composition")
        raw = walk(F, uuid)
        packs = raw["packs"]
        total = float(sum(m * float(sum(p * Pack(F, k).ncards(c) for p, c in Pack(F, k).cfg))
                          for k, m in packs.items())) + raw["deck_cards"] + raw["loose"]
        if abs(comp["cards"] - total) > 1e-9:
            errors.append(f"{pid}: product cards {comp['cards']} != raw {total}")
        if abs(products[uuid]["expected_cards"] - total) > 1e-9:
            errors.append(f"{pid}: expected_cards {products[uuid]['expected_cards']} != raw {total}")
        if "parts" in comp:
            if abs(sum(p["count"] * p["cards"] for p in comp["parts"]) - comp["cards"]) > 1e-9:
                errors.append(f"{pid}: parts do not sum")
            want_packs = {k for k in packs}
            have = set(comp.get("packs", {}))
            if have != want_packs:
                errors.append(f"{pid}: packs {sorted(have)} vs raw {sorted(want_packs)}")
            part_packs = Counter()
            for p in comp["parts"]:
                if "pack" in p:
                    part_packs[p["pack"]] += p["count"]
            if part_packs != packs:
                errors.append(f"{pid}: part pack counts {dict(part_packs)} vs raw {dict(packs)}")
            deck_total = sum(p["count"] * p["cards"] for p in comp["parts"] if "pack" not in p)
            if abs(deck_total - raw["deck_cards"] - raw["loose"]) > 1e-9:
                errors.append(f"{pid}: non-pack parts {deck_total} vs raw {raw['deck_cards'] + raw['loose']}")
            for k, pc in comp.get("packs", {}).items():
                errors += check_pack(Pack(F, k), pc, f"{pid}/{k}")
                claims += 1 + len(pc["items"])
        else:
            (k,) = packs
            assert packs[k] == 1
            errors += check_pack(Pack(F, k), comp, f"{pid}/{k}")
            claims += 1 + len(comp["items"])
        # the colour-balance note (product notes, code balance_colors) appears iff a pack of the product has a sheet
        # with balanceColors (DECISIONS 87: moved out of `composition`, where it duplicated this note)
        bal = any(sh.get("balanceColors") for k in packs for sh in F["boosters"][k]["sheets"].values())
        has = any(n.get("code") == "balance_colors" for n in products[uuid].get("notes", []))
        if bal != has:
            errors.append(f"{pid}: balance_colors note {has} vs data balanceColors={bal}")
    assert not errors, "\n".join(errors)
    assert claims > 40


def test_hand_checks(F, products):
    """Two small cases on paper (see HANDCHECK style)."""
    # CHK: 8 configs, total weight 343000. Configs with a foilCommonOrBasic card, on paper:
    # 50853 + 2277 + 737 + 33 = 53900; 53900 / 343000 = 11/70 = 0.157143 = 1 in 6.36 ("1 in 6.4").
    chk = F["boosters"]["CHK/draft"]
    assert chk["boostersTotalWeight"] == 343000
    assert sorted(c["weight"] for c in chk["boosters"] if "foilCommonOrBasic" in c["contents"]) == [33, 737, 2277, 50853]
    assert Fraction(50853 + 2277 + 737 + 33, 343000) == Fraction(11, 70)
    comp = products[F["pilots"]["CHK-draft-pack"]]["composition"]
    odds = {o["text"]: o["p"] for it in comp["items"] for o in it.get("odds", [])}
    assert odds["10 common cards + 1 foil common card"] == pytest.approx(11 / 70, abs=1e-6)
    # MKM play: 4 configs, weights 28, 4, 7, 1 of 40. The List is in the 4 and the 1: (4 + 1) / 40 = 1/8.
    mkm = F["boosters"]["MKM/play"]
    assert [c["weight"] for c in mkm["boosters"]] == [28, 4, 7, 1] and mkm["boostersTotalWeight"] == 40
    assert Fraction(4 + 1, 40) == Fraction(1, 8)
    comp = products[F["pilots"]["MKM-play-pack"]]["composition"]
    odds = {o["text"]: o["p"] for it in comp["items"] for o in it.get("odds", [])}
    assert odds["6 common cards + 1 card of any rarity from The List and Special Guests"] == 0.125
    # P(at least one foil) in CHK on paper: foil rare 3953+737+177+33 = 4900 -> 1/70; foil uncommon
    # 12213+2277+177+33 = 14700 -> 3/70; foil common 11/70. Union of the three over the 8 configs = 1 - 272757/343000.
    comp = products[F["pilots"]["CHK-draft-pack"]]["composition"]
    assert comp["foil"] == pytest.approx(1 - 272757 / 343000, abs=1e-6)
    assert comp["foil"] == pytest.approx(0.20479, abs=1e-6)


def test_successive_draw_rarity_by_brute_force(F):
    """Second route for k >= 2 slots with unequal weights: enumerate ordered draws without replacement."""
    done = 0
    for key, b in F["boosters"].items():
        ks = defaultdict(set)
        for c in b["boosters"]:
            for s, n in c["contents"].items():
                ks[s].add(n)
        for s, kset in ks.items():
            sh = b["sheets"][s]
            ws = list(sh["cards"].values())
            if sh.get("fixed") or sh.get("allowDuplicates") or len(set(ws)) == 1:
                continue
            for k in kset:
                if k < 2 or len(ws) ** k > 400_000:
                    continue
                uu = list(sh["cards"])
                W = sum(ws)
                got = Counter()
                for order in itertools.permutations(range(len(uu)), k):
                    pr, left = Fraction(1), W
                    for i in order:
                        pr *= Fraction(ws[i], left)
                        left -= ws[i]
                    for i in order:
                        got[F["cards"][uu[i]]["rarity"]] += pr
                ref = defaultdict(Fraction)
                for u, e in R.sheet_expected_draw_copies(sh, k).items():
                    ref[F["cards"][u]["rarity"]] += e
                assert dict(got) == dict(ref), (key, s, k)
                done += 1
    assert done >= 1
