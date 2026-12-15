"""rules.json: every code the pipeline can publish has a label, labels and thresholds follow the module constants, and
the build writes it next to index.json."""

from __future__ import annotations

import json
import re
from pathlib import Path

import build_products as B
from products import price_sanity as S
from products import product as P
from products import rules
from products import world as Wd
from products.sealed_prices import FixtureSealedPrices

ROOT = Path(__file__).resolve().parents[2]
EMITS = re.compile(r'Quarantine\("(\w+)"|"code": "(\w+)"|notes\.append\(\("(\w+)"')


def test_every_published_code_has_a_label_and_no_label_is_stale():
    src = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "pipeline" / "products").glob("*.py")
                  if p.name != "rules.py")
    emitted = {c for m in EMITS.finditer(src) for c in m.groups() if c}
    labelled = {c for name, group in rules.codes().items() if name != "pack_era" for c in group}   # eras: own test
    assert emitted == labelled
    assert all(x["label"] for group in rules.codes().values() for x in group.values())


def test_thresholds_and_labels_follow_the_constants(monkeypatch):
    t = rules.thresholds()
    assert t["price_sanity.MAX_VALUE_PER_PRICE"] == S.MAX_VALUE_PER_PRICE and t["product.HIDE_SHARE"] == P.HIDE_SHARE
    monkeypatch.setattr(S, "MAX_VALUE_PER_PRICE", 7.0)
    assert rules.thresholds()["price_sanity.MAX_VALUE_PER_PRICE"] == 7.0
    assert "worth 7 times" in rules.codes()["not_used"]["price_far_below_value"]["why"]


def test_build_writes_rules_next_to_index(tmp_path):
    W = Wd.load_fixture(ROOT / "pipeline" / "verify" / "fixtures" / "inputs.json")
    B.build([next(iter(W["sealed"]))], W, FixtureSealedPrices(W), tmp_path, 200, 0.0, write_history=False,
            source="fixture", verbose=False)
    assert (tmp_path / "index.json").exists()
    assert json.loads((tmp_path / "rules.json").read_text(encoding="utf-8")) == json.loads(json.dumps(rules.doc()))
