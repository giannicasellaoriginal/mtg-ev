"""Sensitivity numbers quoted in QUESTIONS.md: how much each open modelling rule moves the pilot EVs.

    python pipeline/verify/analysis.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import montecarlo as MC  # noqa: E402
import reference as R  # noqa: E402

ECB_USD_PER_EUR = 1.0855   # ECB reference rate 2026-12-10 (the rate the live site used)


def ev(F, pid, m):
    return R.sealed_ev(F, F["pilots"][pid], m).ev


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    F = R.load()

    print("== Q-dupes: k>1 draws from unequal-weight sheets without allowDuplicates (sheet level, 200k sims)")
    for key, b in F["boosters"].items():
        for s, sh in b["sheets"].items():
            ks = {cf["contents"].get(s, 0) for cf in b["boosters"]} - {0}
            if sh.get("fixed") or sh.get("allowDuplicates") or len(set(sh["cards"].values())) == 1 or max(ks) < 2:
                continue
            k = max(ks)
            for m in R.MARKETS:
                d, se, lin = MC.nodupe_sheet_delta(F, key, s, k, m, 200_000, seed=7)
                print(f"  {key:18} {s:28} k={k:2d} {m:10} with-repl {lin:8.4f}  no-dupes delta {d:+.4f} ± {se:.4f}")

    print("== Q-finish: Cardmarket has no foil/etched price for MH2 cards that exist in etched+foil+nonfoil")
    for pid in ("MH2-draft-pack", "MH2-collector-pack"):
        r = R.sealed_ev(F, F["pilots"][pid], "cardmarket")
        print(f"  {pid}: unpriced on Cardmarket {len(r.unpriced)}, expected unpriced copies/pack "
              f"{r.exp_unpriced_copies:.3f}")
        # what those cards add on TCGplayer, converted at ECB: an order of magnitude for the gap
        pr = R.Pricer(F, "tcgplayer")
        key = MC.booster_of(F, pid)
        b = F["boosters"][key]
        gap = 0.0
        for (s, u), e in R.expected_copies(b).items():
            fin = R.sheet_finish(s, b["sheets"][s], F["cards"][u])
            if (u, fin) in r.unpriced:
                gap += float(e) * (pr.price(u, fin) or 0) / ECB_USD_PER_EUR
        print(f"    same cards on TCGplayer, in EUR: {gap:.3f} per pack (Cardmarket EV {r.ev:.3f})")
    R.ETCHED_FALLBACK = True
    for pid in ("MH2-collector-pack", "2X2-collector-pack"):
        print(f"  ETCHED_FALLBACK on {pid}: " + ", ".join(f"{m} {ev(F, pid, m):.4f}" for m in R.MARKETS))
    R.ETCHED_FALLBACK = False

    print("== Q-deck: displayCommander")
    for flag in (True, False):
        R.INCLUDE_DISPLAY_COMMANDER = flag
        print(f"  include={flag}: " + ", ".join(f"{m} {ev(F, 'MKC-deep-clue-sea', m):.4f}" for m in R.MARKETS))
    R.INCLUDE_DISPLAY_COMMANDER = True

    print("== Q-faces: face fallbacks used per product")
    R.FACE_FALLBACK = False
    nofb = {pid: [ev(F, pid, m) for m in R.MARKETS] for pid in F["pilots"]}
    R.FACE_FALLBACK = True
    for pid in F["pilots"]:
        d = [ev(F, pid, m) - nofb[pid][i] for i, m in enumerate(R.MARKETS)]
        if any(abs(x) > 1e-12 for x in d):
            print(f"  {pid}: +{d[0]:.4f} EUR, +{d[1]:.4f} USD")

    print("== Q-missing: unpriced (card, finish) per product and market")
    for pid, uuid in F["pilots"].items():
        for m in R.MARKETS:
            r = R.sealed_ev(F, uuid, m)
            if r.unpriced:
                ex = sorted(r.unpriced)[0]
                c = F["cards"][ex[0]]
                print(f"  {pid:20} {m:10} {len(r.unpriced):4d}  e.g. {c['name']} {c['setCode']} #{c['number']} {ex[1]}")


if __name__ == "__main__":
    main()
