"""scheduler/run_scheduler.py의 잡들이 core.process_registry.is_enabled()를 존중하는지 검증한다.

모든 잡 함수를 다 찍어보지는 않는다(반복적) — 대표로 알림류/유지보수류 각각 하나씩만 확인해 가드 패턴 자체가 제대로 동작함을
검증한다. 실제 작업(DB 조회, API 호출 등)까지 가지 않고 가드에서 바로 return하는지만 본다.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pytest

from core import process_registry
from scheduler import run_scheduler


@pytest.fixture(autouse=True)
def _isolate_toggle_state(monkeypatch, tmp_path):
    monkeypatch.setattr(process_registry, "TOGGLE_STATE_PATH", tmp_path / "process_toggles.json")


def test_champion_signal_alert_job_skips_when_disabled(monkeypatch):
    process_registry.set_enabled("champion_signal_alert", False)
    called = {"hit": False}
    monkeypatch.setattr(
        run_scheduler, "check_and_notify_signal_changes",
        lambda *a, **kw: called.update(hit=True),
    )

    run_scheduler.champion_signal_alert_job()

    assert called["hit"] is False


def test_champion_signal_alert_job_runs_when_enabled(monkeypatch):
    called = {"hit": False}
    monkeypatch.setattr(
        run_scheduler, "check_and_notify_signal_changes",
        lambda *a, **kw: called.update(hit=True) or {"changed": False, "message": None},
    )

    run_scheduler.champion_signal_alert_job()

    assert called["hit"] is True


def test_data_integrity_check_job_skips_when_disabled(monkeypatch):
    process_registry.set_enabled("data_integrity_check", False)
    called = {"hit": False}
    import core.data_integrity as data_integrity
    monkeypatch.setattr(data_integrity, "run_integrity_checks", lambda: called.update(hit=True))

    run_scheduler.data_integrity_check_job()

    assert called["hit"] is False


def test_all_registered_job_keys_have_a_corresponding_scheduler_job():
    import inspect

    source = inspect.getsource(run_scheduler)
    for key in process_registry.PROCESS_REGISTRY:
        assert f'is_enabled("{key}")' in source, f"{key}에 대응하는 가드가 scheduler/run_scheduler.py에 없습니다"


def test_agent_batch_catchup_skips_when_any_research_slot_is_busy(monkeypatch):
    import core.research_jobs as research_jobs

    monkeypatch.setattr(run_scheduler, "is_enabled", lambda _key: True)
    monkeypatch.setattr(run_scheduler, "has_headroom", lambda: True)
    monkeypatch.setattr(research_jobs, "Config", lambda: object())
    monkeypatch.setattr(research_jobs, "max_parallel", lambda: 3)
    monkeypatch.setattr(research_jobs, "slot_lock_held", lambda _cfg, slot: slot == 1)
    called = []
    monkeypatch.setattr("subprocess.run", lambda *a, **kw: called.append((a, kw)))

    run_scheduler.agent_batch_catchup_job()

    assert called == []


def test_agent_batch_catchup_runs_when_research_slots_are_idle(monkeypatch):
    import subprocess
    import core.research_jobs as research_jobs

    monkeypatch.setattr(run_scheduler, "is_enabled", lambda _key: True)
    monkeypatch.setattr(run_scheduler, "has_headroom", lambda: True)
    monkeypatch.setattr(research_jobs, "Config", lambda: object())
    monkeypatch.setattr(research_jobs, "max_parallel", lambda: 3)
    monkeypatch.setattr(research_jobs, "slot_lock_held", lambda _cfg, _slot: False)
    calls = []
    monkeypatch.setattr(subprocess, "run", lambda args, **kw: calls.append((args, kw)) or type("Proc", (), {"returncode": 0, "stdout": "", "stderr": ""})())
    monkeypatch.setattr(run_scheduler, "report_job_failure", lambda *a: None)

    run_scheduler.agent_batch_catchup_job()

    assert calls and calls[0][0][-1] == "--catch-up"


@pytest.mark.parametrize("job_name, job_id, script", [
    ("decision_desk_job", "decision_desk", "decision_desk.py"),
    ("crash_forecast_log_job", "crash_forecast_log", "crash_forecast_log.py"),
])
def test_script_jobs_actually_launch_their_script(monkeypatch, job_name, job_id, script):
    """2026-11-24~2027-01-01: 모듈에 import subprocess 가 없어 두 잡이 매일 NameError 로 실패했다(판단판 파일이 한 번도 안 만들어짐)."""
    calls, failures = [], []

    class _Done:
        returncode, stdout, stderr = 0, "ok", ""

    monkeypatch.setattr(run_scheduler.subprocess, "run", lambda cmd, **kw: calls.append(cmd) or _Done())
    monkeypatch.setattr(run_scheduler, "report_job_failure", lambda *a, **kw: failures.append(a))

    getattr(run_scheduler, job_name)()

    assert failures == []
    assert len(calls) == 1 and calls[0][1].endswith(script)


def test_module_level_names_used_by_jobs_are_imported():
    """함수 안에서 따로 import 하지 않고 쓰는 표준 모듈 이름(subprocess 등)은 모듈 위에서 import 되어 있어야 한다."""
    import ast
    tree = ast.parse((PROJECT_ROOT / "scheduler" / "run_scheduler.py").read_text(encoding="utf-8"))
    top = set()
    for node in tree.body:
        if isinstance(node, ast.Import):
            top |= {a.asname or a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            top |= {a.asname or a.name for a in node.names}
    missing = []
    for fn in [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
        local = set()
        for n in ast.walk(fn):
            if isinstance(n, ast.Import):
                local |= {a.asname or a.name.split(".")[0] for a in n.names}
            elif isinstance(n, ast.ImportFrom):
                local |= {a.asname or a.name for a in n.names}
        for n in ast.walk(fn):
            if (isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)
                    and n.value.id in {"subprocess", "json", "time", "shutil", "os", "sys"}
                    and n.value.id not in top and n.value.id not in local):
                missing.append((fn.name, n.value.id))
    assert missing == []
