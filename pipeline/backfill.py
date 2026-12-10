"""One-off: reconstruct the price history from MTGJSON's AllPrices file (about the last 90 days).

    .venv\\Scripts\\python pipeline\\backfill.py            # downloads AllPrices.json.gz (~150 MB)
    .venv\\Scripts\\python pipeline\\backfill.py --offline  # reuse pipeline/cache
    .venv\\Scripts\\python pipeline\\backfill.py --offline --days 35  # only the newest 35 dates (quicker, for testing)

For every date in the file it runs exactly the same per-market calculation as the daily build
(build_data.compute_market): both EVs and the Monte Carlo simulation, using only that day's prices. A card with no
price on that day takes the other market's price that day, converted at the ECB reference rate for that day (the
latest one published on or before it); with no price in either market it counts as missing (0). Lines are written with
"source": "backfill" and never replace a line written by the daily build. See DECISIONS.md.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone

import build_data as bd
import history
import sources


def backfill_rows(booster, cards, prices, set_meta: dict, dates: list[str], usd_rates: dict | None = None) -> list[dict]:
    built = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = []
    for d in dates:
        r = sources.rate_on(usd_rates, d) if usd_rates else None
        fx = {"usd_per_eur": r[0], "date": r[1]} if r else None
        markets = {m: bd.compute_market(booster, cards, prices, m, on_date=d, fx=fx)[0] for m in bd.MARKETS}
        for mk in markets.values():
            mk.pop("_converted_keys", None)
            mk.pop("_sim_full", None)
            mk.pop("_sims_by", None)
        data = {"generated_at": built, "sources": {"mtgjson_version": set_meta["version"], "fx": fx}, "markets": markets}
        rows.append(history.snapshot(data, source="backfill", date=d))
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--offline", action="store_true", help="reuse cached downloads in pipeline/cache")
    ap.add_argument("--days", type=int, default=0, help="only rebuild the newest N dates (0 = all, about 90)")
    args = ap.parse_args()
    set_path = sources.download(f"{sources.MTGJSON_BASE}/{bd.SET_CODE}.json", bd.CACHE / f"{bd.SET_CODE}.json", args.offline)
    price_path = sources.download(f"{sources.MTGJSON_BASE}/AllPrices.json.gz", bd.CACHE / "AllPrices.json.gz", args.offline)
    set_data, cards, booster, _, needed = bd.load_set_inputs(set_path)
    prices = sources.load_prices(price_path, needed)
    fx_path = sources.download(sources.ECB_HIST_URL, bd.CACHE / "ecb_eurofxref_hist.zip", args.offline)
    usd_rates = sources.load_ecb_hist_usd(fx_path)
    # Only dates on which every market has prices (a market missing a whole day is not a real data point).
    dates = sorted(set.intersection(*(set(sources.price_dates(prices, m)) for m in bd.MARKETS)))
    if args.days > 0:
        dates = dates[-args.days:]  # older lines already in the history file are kept as they are
    print(f"{len(dates)} dates with prices in every market: {dates[0]} .. {dates[-1]}")

    rows = history.read(bd.HISTORY)
    for snap in backfill_rows(booster, cards, prices, set_data["meta"], dates, usd_rates):
        rows = history.merge(rows, snap)
        cm = ", ".join(
            f"{k} {m['ev_full']:.2f}/{m['ev_ex_bulk']:.2f} ({m['priced']}/{m['total']} +{m['converted']} conv)"
            for k, m in snap["markets"].items()
        )
        print(f"{snap['date']}: {cm}")
    history.write(bd.HISTORY, rows)
    print(f"wrote {bd.HISTORY.relative_to(bd.ROOT)} ({len(rows)} days)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
