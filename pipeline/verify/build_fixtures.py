"""Build the offline fixture for the reference implementation (run once; output is committed).

Reads MTGJSON AllPrintings.json.xz + AllPricesToday.json.gz, the Cardmarket price guide and tcgcsv,
and writes fixtures/inputs.json: only what the pilot products can contain.

    python pipeline/verify/build_fixtures.py [CACHE_DIR]

Independent of pipeline/ev.py and pipeline/build_data.py by design.
"""
import gzip
import json
import lzma
import os
import re
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
UA = "mtg-ev-pipeline/0.2"
TCGCSV_UA = "mtg-ev-verify/0.5 (reference fixtures)"
CM_GUIDE_URL = "https://downloads.s3.cardmarket.com/productCatalog/priceGuide/price_guide_1.json"

# product id -> (set code, sealedProduct name)
PILOTS = {
    "CHK-draft-pack": ("CHK", "Champions of Kamigawa Booster Pack"),
    "ONS-draft-pack": ("ONS", "Onslaught Booster Pack"),
    "M10-draft-pack": ("M10", "2010 Core Set Booster Pack"),
    "KLD-draft-pack": ("KLD", "Kaladesh Booster Pack"),
    "MH2-draft-pack": ("MH2", "Modern Horizons 2 Draft Booster Pack"),
    "MH2-collector-pack": ("MH2", "Modern Horizons 2 Collector Booster Pack"),
    "MKM-play-pack": ("MKM", "Murders at Karlov Manor Play Booster Pack"),
    "MKM-collector-pack": ("MKM", "Murders at Karlov Manor Collector Booster Pack"),
    "MKM-play-box": ("MKM", "Murders at Karlov Manor Play Booster Box"),
    "MKM-bundle": ("MKM", "Murders at Karlov Manor Bundle"),
    "JMP-pack": ("JMP", "Jumpstart Booster Pack"),
    "2X2-collector-pack": ("2X2", "Double Masters 2022 Collector Booster Pack"),
    "MKC-deep-clue-sea": ("MKC", "Murders at Karlov Manor Commander Deck Deep Clue Sea"),
    "SLD-sol-ring-promo": ("SLD", "Secret Lair Drop Secret Lair Promo Sol Ring"),
}

CARD_FIELDS = ("uuid", "name", "setCode", "number", "rarity", "finishes", "side", "layout",
               "otherFaceIds", "isPromo", "promoTypes", "frameEffects", "borderColor", "isOversized",
               "supertypes", "types")
DECK_BOARDS = ("commander", "displayCommander", "mainBoard", "sideBoard", "planes", "schemes", "tokens")


def get(url, ua, path=None):
    req = urllib.request.Request(url, headers={"User-Agent": ua})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
    if path:
        with open(path, "wb") as f:
            f.write(data)
    return data


def main(cache):
    t0 = time.time()
    ap = json.load(lzma.open(os.path.join(cache, "AllPrintings.json.xz"), "rt", encoding="utf-8"))
    meta, D = ap["meta"], ap["data"]
    print("AllPrintings", meta, f"{time.time() - t0:.0f}s")
    cards_by_uuid = {}
    for st in D.values():
        for c in st.get("cards", []) + st.get("tokens", []):
            cards_by_uuid[c["uuid"]] = c
    sealed_by_uuid = {p["uuid"]: p for st in D.values() for p in st.get("sealedProduct", [])}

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
        sealed[p["uuid"]] = {k: p[k] for k in ("uuid", "name", "setCode", "category", "subtype", "contents",
                                               "identifiers", "cardCount") if k in p}
        walk_contents(p.get("contents", {}))

    pilots = {}
    for pid, (s, name) in PILOTS.items():
        p = next(p for p in D[s]["sealedProduct"] if p["name"] == name)
        pilots[pid] = p["uuid"]
        walk_sealed(p)

    # pull in other faces so a face-fallback rule can be evaluated offline
    for u in list(card_uuids):
        c = cards_by_uuid.get(u)
        if c:
            card_uuids.update(c.get("otherFaceIds", []))
    missing_cards = sorted(u for u in card_uuids if u not in cards_by_uuid)
    cards = {u: {k: cards_by_uuid[u][k] for k in CARD_FIELDS if k in cards_by_uuid[u]}
             for u in sorted(card_uuids) if u in cards_by_uuid}
    for u, c in cards.items():
        c["identifiers"] = {k: v for k, v in cards_by_uuid[u].get("identifiers", {}).items()
                            if k in ("mcmId", "tcgplayerProductId", "tcgplayerEtchedProductId", "scryfallId")}

    pt = json.load(gzip.open(os.path.join(cache, "AllPricesToday.json.gz"), "rt", encoding="utf-8"))
    prices, dates = {}, set()
    for u in cards:
        paper = pt["data"].get(u, {}).get("paper", {})
        row = {}
        for mk, cur in (("cardmarket", "EUR"), ("tcgplayer", "USD")):
            m = paper.get(mk)
            if not m:
                continue
            assert m["currency"] == cur, (u, mk, m["currency"])
            fin = {}
            for f, series in m.get("retail", {}).items():
                if series:
                    d = max(series)
                    dates.add(d)
                    fin[f] = series[d]
            if fin:
                row[mk] = fin
        if row:
            prices[u] = row

    # sealed prices
    cm_path = os.path.join(cache, "cm_price_guide_1.json")
    if not os.path.exists(cm_path):
        get(CM_GUIDE_URL, UA, cm_path)
    cm = json.load(open(cm_path, encoding="utf-8"))
    cm_by_id = {str(g["idProduct"]): g for g in cm["priceGuides"]}
    tcg_cache = {}
    sealed_prices = {}
    for u, p in sealed.items():
        ids = p.get("identifiers", {})
        row = {}
        if ids.get("mcmId") in cm_by_id:
            row["cardmarket"] = cm_by_id[ids["mcmId"]]
        tid = ids.get("tcgplayerProductId")
        gid = D[p["setCode"]].get("tcgplayerGroupId")
        if tid and gid:
            if gid not in tcg_cache:
                time.sleep(0.2)
                tcg_cache[gid] = json.loads(get(f"https://tcgcsv.com/tcgplayer/1/{gid}/prices", TCGCSV_UA))["results"]
            rows = [r for r in tcg_cache[gid] if str(r["productId"]) == str(tid)]
            if rows:
                row["tcgplayer"] = rows
        sealed_prices[u] = row

    ecb = open(os.path.join(cache, "ecb_eurofxref_daily.xml"), encoding="utf-8").read()
    ecb_rate = float(re.search(r"currency='USD' rate='([0-9.]+)'", ecb).group(1))
    ecb_date = re.search(r"time='([0-9-]+)'", ecb).group(1)

    out = {
        "snapshot": {
            "ecb_usd_per_eur": ecb_rate, "ecb_date": ecb_date,
            "mtgjson_version": meta["version"], "mtgjson_date": meta["date"],
            "prices_today_date": pt["meta"]["date"], "price_dates_seen": sorted(dates),
            "cardmarket_guide_created_at": cm.get("createdAt"),
            "tcgcsv_fetched_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "price_basis": {"cardmarket": "MTGJSON paper.cardmarket.retail (= Price Trend), EUR",
                            "tcgplayer": "MTGJSON paper.tcgplayer.retail (= Market Price), USD"},
        },
        "pilots": pilots,
        "sealed": sealed,
        "boosters": boosters,
        "decks": decks,
        "cards": cards,
        "missing_cards": missing_cards,
        "prices": prices,
        "sealed_prices": sealed_prices,
        "set_tcgplayer_group": {s: D[s].get("tcgplayerGroupId") for s in sorted({p["setCode"] for p in sealed.values()})},
    }
    os.makedirs(os.path.join(HERE, "fixtures"), exist_ok=True)
    path = os.path.join(HERE, "fixtures", "inputs.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"), sort_keys=True, ensure_ascii=False)
    print(f"wrote {path}: {os.path.getsize(path) / 1e6:.2f} MB; sealed {len(sealed)} boosters {len(boosters)} "
          f"decks {len(decks)} cards {len(cards)} priced {len(prices)} missing_cards {len(missing_cards)}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "cache"))
