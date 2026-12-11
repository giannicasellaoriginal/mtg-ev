"""v0.7 prep (DECISIONS 79): Windows-safe file names (Python and site agree), card-table shards, fetch-data script."""

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

import build_products as B
from safe_name import safe_stem

ROOT = Path(__file__).resolve().parents[2]
NODE = shutil.which("node") or next(iter(Path("C:/Program Files/nodejs").glob("node.exe")), None)

CASES = {
    "con": "con_", "CON": "CON_", "Aux": "Aux_", "nul": "nul_", "prn": "prn_", "com1": "com1_", "COM9": "COM9_",
    "lpt1": "lpt1_", "lpt9": "lpt9_", "com\u00b9": "com\u00b9_", "con.x": "con_.x", "aux.tar.gz": "aux_.tar.gz",
    "con_": "con_", "conflux": "conflux", "com0": "com0_", "com10": "com10", "mkm-play-booster-box": "mkm-play-booster-box",
    "x.con": "x.con", "a.": "a_", "b ": "b_", "": "",
}


@pytest.mark.parametrize("stem,want", CASES.items())
def test_safe_stem(stem, want):
    assert safe_stem(stem) == want
    assert safe_stem(safe_stem(stem)) == want    # idempotent: the site can apply it to an already safe name


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_site_safename_matches_python():
    js = ("import {safeStem} from './site/src/lib/safename.js';"
          "const c=JSON.parse(process.argv[1]);console.log(JSON.stringify(c.map(safeStem))"
          ".replace(/[\\u0080-\\uffff]/g,(x)=>'\\\\u'+x.charCodeAt(0).toString(16).padStart(4,'0')))")
    out = subprocess.run([str(NODE), "--input-type=module", "-e", js, json.dumps(list(CASES))], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [safe_stem(s) for s in CASES]


def _part(keys, price=1.0):
    n = len(keys)
    return {"keys": [(u, f) for u, f in keys], "prices": {"cardmarket": np.full(n, price), "tcgplayer": np.full(n, np.nan)},
            "sources": {"cardmarket": ["native"] * n, "tcgplayer": ["converted"] * n},
            "sheets": {"s": [[f"{u}:{f}", 1] for u, f in keys]}, "decks": {}}


def test_card_table_is_global_sharded_and_lean(tmp_path):
    W = {"cards": {"ab1": {"name": "A", "number": "1", "setCode": "CON", "rarity": "rare",
                           "identifiers": {"scryfallId": "x", "mcmId": "5"}},
                   "cd2": {"name": "B", "number": "2", "setCode": "MKM", "rarity": "common"}}}
    t = B.SetTables(W, guide=None)
    t.add("con", _part([("ab1", "normal"), ("cd2", "foil")]))
    t.add("mkm", _part([("cd2", "foil"), ("ab1", "normal")], price=9.0))      # same cards again: stored once
    sets, cards = t.write(tmp_path)
    assert sorted(sets) == ["sets/con_.json", "sets/mkm.json"]                  # reserved name made safe
    assert sorted(cards) == ["cards/ab.json", "cards/cd.json"]
    assert not (tmp_path / "sets" / "con.json").exists()
    rows = B.read_card_table(tmp_path)
    assert set(rows) == {"ab1:normal", "cd2:foil"}
    assert rows["ab1:normal"] == {"name": "A", "number": "1", "set": "CON", "rarity": "rare", "mcm": "5",
                                  "price": {"cardmarket": 1.0, "tcgplayer": None}, "converted": ["tcgplayer"]}
    s = json.loads((tmp_path / "sets" / "con_.json").read_text(encoding="utf-8"))
    assert s["set"] == "CON" and s["sheets"] and "cards" not in s


def _git(cwd, *a):
    subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True,
                   env={**__import__("os").environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})


def _fetch(*args):
    env = {k: v for k, v in __import__("os").environ.items() if k != "MTGEV_DATA"}
    return subprocess.run([str(NODE), "site/scripts/fetch-data.mjs", *args], cwd=ROOT, capture_output=True, text=True, env=env)


@pytest.mark.skipif(NODE is None or shutil.which("git") is None, reason="node or git not installed")
def test_fetch_data_unpacks_and_falls_back(tmp_path):
    src = tmp_path / "src"
    (src / "sets").mkdir(parents=True)
    (src / "index.json").write_text("{}")
    (src / "sets" / "con_.json").write_text("{}")
    _git(src, "init", "-q", "-b", "data")
    _git(src, "add", "-A")
    _git(src, "commit", "-q", "-m", "old layout")
    # a branch in the layout before DECISIONS 79 (no cards/) is refused: nothing written, the build uses data/out
    r = _fetch("--remote", str(src), "--dest", str(tmp_path / "old"))
    assert r.returncode == 0 and "older layout" in r.stdout and not (tmp_path / "old").exists(), r.stdout + r.stderr
    (src / "cards").mkdir()
    (src / "cards" / "ab.json").write_text("{}")
    _git(src, "add", "-A")
    _git(src, "commit", "-q", "-m", "d")
    dest = tmp_path / "full"
    r = _fetch("--remote", str(src), "--dest", str(dest))
    assert r.returncode == 0 and "->" in r.stdout, r.stdout + r.stderr
    assert (dest / "sets" / "con_.json").exists() and (dest / ".fetched.json").exists()
    assert "already at" in _fetch("--remote", str(src), "--dest", str(dest)).stdout
    # unavailable remote: exit 0 and keep what is there; --require turns it into a failure
    bad = ["--remote", str(tmp_path / "nope"), "--dest", str(dest)]
    r = _fetch(*bad)
    assert r.returncode == 0 and "Keeping" in r.stdout
    assert (dest / "index.json").exists()
    assert _fetch(*bad, "--require").returncode == 1
    r = _fetch("--remote", str(tmp_path / "nope"), "--dest", str(tmp_path / "empty"))
    assert r.returncode == 0 and "data/out" in r.stdout and not (tmp_path / "empty").exists()
    # a data/full that fetch-data did not write (no .fetched.json) is left alone
    hand = tmp_path / "hand"
    hand.mkdir()
    (hand / "index.json").write_text("{}")
    r = _fetch("--remote", str(src), "--dest", str(hand))
    assert r.returncode == 0 and "leaving it" in r.stdout and not (hand / "sets").exists()
