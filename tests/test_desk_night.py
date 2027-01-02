"""판단 엔진 연구의 계산 자원(늘 코어 1개, KST 0~8시 2개까지)과 마감 멈춤(종료 코드 3) — desk-night/night.py, 6판 run.py."""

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


def test_cores_one_by_day_two_at_night():
    assert night.cores_at(_at(1)) == 2 and night.cores_at(_at(7, 59)) == 2
    assert night.cores_at(_at(8)) == 1 and night.cores_at(_at(13)) == 1 and night.cores_at(_at(23, 59)) == 1
    env = {}
    night.limit_threads(1, env)
    assert env["OPENBLAS_NUM_THREADS"] == "1" and env["OMP_NUM_THREADS"] == "1"


def test_day_two_cores_only_when_vm_is_quiet():
    day = _at(13)
    assert night.cores_at(day) == 1 and night.cores_at(day, None, 2) == 1                          # 부하를 모르면 1개
    assert night.cores_at(day, 0.2) == 2 and night.cores_at(day, 0.49) == 2                        # 다른 일이 한가하면 낮에도 2개
    assert night.cores_at(day, 1.5, 2) == 1 and night.cores_at(day, 0.91, 2) == 1                  # 바빠지면 1개로
    assert night.cores_at(day, 0.7, 2) == 2 and night.cores_at(day, 0.7, 1) == 1                   # 사이에서는 지금 그대로(오르내림 여유)
    assert night.cores_at(_at(3), 5.0, 1) == 2                                                     # 밤은 부하와 상관없이 2개(예전 규칙)
    ol = night.other_load(1)
    assert ol is None or ol >= 0.0


def test_pin_restricts_affinity(monkeypatch):
    calls = {}
    monkeypatch.setattr(night, "ALL_CPUS", [0, 1])
    monkeypatch.setattr(night.os, "listdir", lambda p: ["11", "12"])
    monkeypatch.setattr(night.os, "sched_setaffinity", lambda tid, cpus: calls.__setitem__(tid, set(cpus)))
    assert night.pin(1) == [0] and calls == {11: {0}, 12: {0}}
    assert night.pin(2) == [0, 1] and calls[12] == {0, 1}
    monkeypatch.setattr(night, "ALL_CPUS", [])
    assert night.pin(1) == []


def test_clock_follows_runner_deadline_any_hour():
    d = night.Clock(now=lambda: _at(13), env={"RESEARCH_JOB_DEADLINE_EPOCH": str(int(_at(14)))})
    assert d.remaining() == pytest.approx(3600 - night.MARGIN_SECONDS)                         # 낮에도 계산한다
    d.check(3000)
    with pytest.raises(night.Paused):
        d.check(3600)
    assert night.Clock(now=lambda: _at(13), env={}).remaining() == float("inf")
    assert night.Clock(ignore=True, now=lambda: _at(13), env={"RESEARCH_JOB_DEADLINE_EPOCH": "1"}).remaining() == float("inf")


def test_v6_pauses_when_deadline_too_close_before_loading(tmp_path, monkeypatch):
    run = _mod("desk_engine_v6", "research/jobs/desk-engine-v6/run.py")
    monkeypatch.setattr(night, "Clock", _Late)
    monkeypatch.setattr(night, "govern", lambda: None)
    monkeypatch.setattr(run, "build_points", lambda smoke: pytest.fail("마감이 모자란데 자료를 읽음"))
    assert run.main(["--out", str(tmp_path / "o"), "--checkpoint", str(tmp_path / "c")]) == night.EXIT_PAUSED
    assert not (tmp_path / "o" / "results.json").exists()
    data = json.loads((ROOT / "research" / "jobs" / "desk-engine-v6" / "job.json").read_text(encoding="utf-8"))
    assert data["resumable"] is True and data["max_runs"] >= 300


class _Late(night.Clock):
    def __init__(self):
        super().__init__(now=lambda: _at(13), env={"RESEARCH_JOB_DEADLINE_EPOCH": str(int(_at(13, 3)))})
