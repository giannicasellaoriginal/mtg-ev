import json

import data_branch as db


def test_slim_keeps_what_status_page_reads():
    status = {"schema": 3, "built": "2026-12-10", "counts": {"ok": 1}, "counts_by_reason": {"quarantined": {}},
              "quarantined": [{"id": "x", "name": "X", "set": "S", "reasons": [{"code": "z_check", "message": "m"}]}],
              "skipped": [{"uuid": "u"}] * 300, "hidden_markets": [{"id": "y"}] * 300,
              "timings": {"products_wall_s": 1.0, "slowest": [{"id": str(i), "s": 1.0} for i in range(20)]},
              "sealed_price_errors": ["e1", "e2"]}
    s = db.slim(status)
    assert "skipped" not in s and "hidden_markets" not in s
    assert s["quarantined"] == status["quarantined"] and s["counts"] == status["counts"]
    assert len(s["timings"]["slowest"]) == 5 and s["sealed_price_errors"] == 2
    assert len(json.dumps(s)) < 2000


def test_seed_copies_pilot_history_and_drops_retired_files(tmp_path):
    main = tmp_path / "main"
    (main / "history").mkdir(parents=True)
    (main / "history" / "chk-booster-pack.jsonl").write_text("new\n")
    out = tmp_path / "all"
    (out / "history").mkdir(parents=True)
    (out / "history" / "chk-booster-pack.jsonl").write_text("old\n")
    (out / "history" / "other.jsonl").write_text("kept\n")
    for name in db.RETIRED:
        (out / name).write_text("legacy\n")
    db.seed(out, main)
    assert (out / "history" / "chk-booster-pack.jsonl").read_text() == "new\n"
    assert (out / "history" / "other.jsonl").read_text() == "kept\n"
    assert not any((out / name).exists() for name in db.RETIRED)
