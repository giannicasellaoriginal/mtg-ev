"""DECISIONS 120: every build records each source's own time (status.json `sources`, sources_log.jsonl on the data
branch); the hourly probe (.github/workflows/probe.yml) compares the live sources with exactly those fields."""

from __future__ import annotations

import json
import re
from pathlib import Path

import build_status
import sources

ROOT = Path(__file__).resolve().parents[2]
SOURCES = {"cardmarket": {"url": "g", "last_modified": "Sat, 12 Dec 2026 01:44:37 GMT", "etag": "\"x\"",
                          "created_at": "2026-12-12T02:44:28+0100"},
           "tcgplayer": {"url": "t", "last_updated": "2026-12-13T20:06:24+0000"},
           "mtgjson": {"version": "5.3.0+20261213", "date": "2026-12-13"}}


def test_download_headers_are_kept_next_to_the_file(tmp_path):
    f = tmp_path / "cm_price_guide_1.json"
    assert sources.headers(f) == {}
    sources.meta_path(f).write_text(json.dumps({"last_modified": "Sat, 12 Dec 2026 01:44:37 GMT", "etag": "e"}))
    assert sources.headers(f)["last_modified"] == "Sat, 12 Dec 2026 01:44:37 GMT"
    assert sources.meta_path(f).name == "cm_price_guide_1.json.meta.json"


def test_each_build_appends_one_log_line(tmp_path):
    status = {"prices_dates": {"cardmarket": "2026-12-12", "tcgplayer": "2026-12-13"}, "sources": SOURCES}
    build_status.log_sources(tmp_path, status)
    build_status.log_sources(tmp_path, status)
    lines = [json.loads(x) for x in (tmp_path / build_status.SOURCES_LOG).read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 2 and lines[0]["sources"] == SOURCES and lines[0]["prices_dates"]["tcgplayer"] == "2026-12-13"
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", lines[0]["at"])


def test_probe_reads_the_recorded_fields_and_the_one_user_agent():
    probe = (ROOT / ".github" / "workflows" / "probe.yml").read_text(encoding="utf-8")
    assert ".sources.cardmarket.last_modified" in probe and ".sources.tcgplayer.last_updated" in probe
    assert "gh workflow run daily.yml" in probe and "actions: write" in probe
    assert """sed -n 's/^USER_AGENT = "\\([^"]*\\)".*/\\1/p' pipeline/sources.py""" in probe
    line = next(x for x in (ROOT / "pipeline" / "sources.py").read_text(encoding="utf-8").splitlines()
                if x.startswith("USER_AGENT = "))
    assert re.match(r'USER_AGENT = "([^"]*)"', line).group(1) == sources.USER_AGENT     # what that sed prints
    daily = (ROOT / ".github" / "workflows" / "daily.yml").read_text(encoding="utf-8")
    assert "sources_log.jsonl" in daily and build_status.SOURCES_LOG == "sources_log.jsonl"
