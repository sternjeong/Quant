"""판단 엔진 연구의 계산 시간대(KST 0~8시) — research/jobs/desk-night/night.py 와 6판 run.py 의 멈춤(종료 코드 3)."""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _mod(name, rel):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


night = _mod("desk_night", "research/jobs/desk-night/night.py")


def _at(h, mi=0):
    return datetime(2026, 11, 30, h, mi, tzinfo=night.KST).timestamp()


def test_night_end_only_inside_window():
    assert night.night_end(_at(0, 0)) == _at(8)
    assert night.night_end(_at(7, 59)) == _at(8)
    assert night.night_end(_at(8, 0)) is None and night.night_end(_at(23, 59)) is None and night.night_end(_at(12)) is None


def test_clock_respects_window_and_runner_deadline():
    c = night.Clock(now=lambda: _at(7, 30), env={})
    assert c.remaining() == pytest.approx(1800)
    c.check(1700)
    with pytest.raises(night.Paused):
        c.check(1900)
    d = night.Clock(now=lambda: _at(1, 0), env={"RESEARCH_JOB_DEADLINE_EPOCH": str(int(_at(2, 48)))})
    assert d.remaining() == pytest.approx(108 * 60 - night.MARGIN_SECONDS)                  # 실행기 마감이 더 이르다
    day = night.Clock(now=lambda: _at(13), env={})
    assert day.remaining() == 0
    with pytest.raises(night.Paused):
        day.check()
    assert night.Clock(ignore=True, now=lambda: _at(13), env={}).remaining() == float("inf")


def test_v6_pauses_outside_window_before_loading(tmp_path, monkeypatch):
    run = _mod("desk_engine_v6", "research/jobs/desk-engine-v6/run.py")
    monkeypatch.setattr(night, "Clock", _Day)
    monkeypatch.setattr(run, "build_points", lambda smoke: pytest.fail("시간대 밖에서 자료를 읽음"))
    assert run.main(["--out", str(tmp_path / "o"), "--checkpoint", str(tmp_path / "c")]) == night.EXIT_PAUSED
    assert not (tmp_path / "o" / "results.json").exists()
    data = json.loads((ROOT / "research" / "jobs" / "desk-engine-v6" / "job.json").read_text(encoding="utf-8"))
    assert data["resumable"] is True and data["max_runs"] >= 300                               # 낮 동안의 멈춤도 실행 횟수로 센다


class _Day(night.Clock):
    def __init__(self):
        super().__init__(now=lambda: _at(13), env={})
