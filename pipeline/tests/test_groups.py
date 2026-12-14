"""DECISIONS 117: product groups from category, subtype and the set's type; labels come from rules.json."""

from __future__ import annotations

from build_output import index_row
from products import product as P
from products import rules
from products.groups import groups_of


def d(category="booster_pack", subtype="draft", set_type="expansion"):
    return {"category": category, "subtype": subtype, "set": {"type": set_type}}


def test_main_boosters():
    assert groups_of(d()) == ["main"] and groups_of(d("booster_box", "collector", "masters")) == ["main"]
    assert groups_of(d("case")) == [] and groups_of(d(subtype="theme")) == []
    assert groups_of(d(set_type="commander")) == [] and groups_of(d(set_type=None)) == []


def test_secret_lair():
    assert groups_of(d("deck", "secret_lair", "box")) == ["secret_lair"]
    assert groups_of(d("bundle", "secret_lair_bundle", "box")) == ["secret_lair"]


def test_index_row_and_rules_carry_groups():
    doc = {"id": "x", "name": "X", "set": {"code": "T", "type": "core"}, "category": "booster_box", "subtype": "set",
           "kind": "composite", "status": "quarantined", "markets": {}}
    assert index_row(P.Result("x", doc))["groups"] == ["main"]
    assert set(rules.doc()["groups"]) == {"main", "secret_lair"} and rules.doc()["groups"]["main"]["label"]
