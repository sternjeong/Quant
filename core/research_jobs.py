"""검증 연구 작업 실행기 — 저장소에 커밋된 결정론적 백테스트 스크립트를 VM 의 한가한 시간에 사람 손 없이 돌린다.

배경(2026-09-26): 사용자는 폰으로만 작업하고 Codespace 는 늘 켜 둘 수 없다. 대화·에이전트 세션이 설계한 사전 등록
검증 연구(판정 규칙이 코드에 박힌 파이썬 스크립트)는 계산이 무거워 VM 에서 돌아야 하는데, 계산 자체에는 AI 가 필요 없다.
이 모듈은 그 '연구 작업 실행기'다. 작업 계약은 docs/RESEARCH_JOBS.md 에 있다(연구 에이전트는 그 문서대로 스크립트를 맞춘다).

  - 작업 정의: research/jobs/<id>/job.json (저장소에 커밋) — load_job_definitions()/validate_job() 가 검증한다.
  - 실행: scheduler/run_scheduler.py 의 research_job_runner_job 이 창(RUN_WINDOWS) 안에서 10분마다 run_tick() 을 부른다.
    동시에 최대 N 작업(슬롯, RESEARCH_JOBS_MAX_PARALLEL 기본 3·1~4, 슬롯마다 파일 락; N=1 이면 예전처럼 한 번에 하나),
    여유(has_headroom)·메모리(예약 20% + 슬롯별 상한)·디스크 확인 뒤, 남은 창 시간으로 줄인 시간 예산을 준다.
    자식은 nice 5 로 실행하며 '다른 일'의 CPU 사용률(전체에서 그 슬롯 자식 그룹 몫을 뺀 것 — 2027-01-02 부터)이 60%를 넘으면
    우선순위가 가장 낮은 자식부터 하나씩 일시 중지하고 40% 이하에서 반대 순서로 재개한다(CpuGuard). 결과 push 는 publish.lock 으로 한 번에 하나.
  - 상태: data/research_jobs/state.json (원자적 쓰기 + 짧은 락). 살아 있는 다른 슬롯이 돌리지 않는 running 은
    다음 회차에 in_progress 로 복구한다(live_run_checker).
  - 결과: data/research_results/<id>/ 보관 + data/research_results/index.html(관제 센터 '검증 연구 결과' 카드) + 텔레그램 1건
    + origin/main 의 research/results/<id>/ 에 작은 텍스트 파일만 커밋(작업트리를 건드리지 않는 git 배관, publish_files()).

주문 경로와 무관하다. 텔레그램·로그·커밋에 키가 섞이지 않도록 로그 꼬리와 요약은 redact() 를 거친다.
"""

from __future__ import annotations

import contextlib
import fcntl
import hashlib
import html
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time as _time
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional
from zoneinfo import ZoneInfo

PROJECT_ROOT = Path(__file__).resolve().parent.parent
KST = ZoneInfo("Asia/Seoul")

# 실행 창(KST) — 2026-10-08 사용자 지시 "VM 에 부하가 걸리지 않는 이상 매시간 계속 돌려 빠르게 결과를 받도록": 하루 종일 열되
# 정해진 시각에 도는 다른 잡 구간만 비운다(그 사이에는 has_headroom·CPU 감시가 부하를 막는다).
#   비움: 00:00~01:00 야간 잡 블록(00:00~00:50), 02:50~09:30 (03:00~05:50 에이전트 배치, 06:10 paper 주문, 06:30 백업, 06:40 새벽 미리 계산,
#         07:30 뉴스, 07:45 전까지), 08:55~09:30 (09:00 대회 알림·09:01 아침 재추천·09:05 워치독), 11:55~12:15 (12:00 거장 동기화).
RUN_WINDOWS: tuple[tuple[time, time], ...] = (
    (time(1, 0), time(2, 50)), (time(7, 45), time(8, 55)), (time(9, 30), time(11, 55)), (time(12, 15), time(23, 55)),
)
# 스케줄러 cron(core/job_schedule.py 와 같아야 함): 창 밖 회차는 '실행 창 밖'으로 바로 끝나므로 10분마다 깨워도 싸다.
CRON = {"hour": "1,2,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23", "minute": "0,10,20,30,40,50", "timezone": "Asia/Seoul"}
SATELLITE_LAB_MIN_GAP_HOURS = 20  # 사전 등록 연구가 계속 대기 중이어도 새틀라이트 R&D 가 하루 한 번은 차례를 받는다

END_MARGIN_SECONDS = 120  # 창 끝나기 이만큼 전에 자식이 끝나 있어야 한다
MIN_BUDGET_SECONDS = 300  # 이보다 짧게 남으면 이번 회차는 시작하지 않는다
TERM_GRACE_SECONDS = 30  # SIGTERM 뒤 체크포인트 저장할 시간, 그 뒤 SIGKILL
MIN_FREE_DISK_MB = 2048  # 시작 전 필요한 여유 디스크
ABORT_FREE_DISK_MB = 1024  # 실행 중 이 아래로 떨어지면 양보(중단)
ABORT_AVAILABLE_MEMORY_MB = 600  # 실행 중 시스템 여유 메모리의 절대 하한
SYSTEM_MEMORY_RESERVE_FRACTION = 0.20  # 시스템 전체 메모리의 20%는 연구가 점유하지 않게 남긴다
MAX_JOB_MEMORY_FRACTION = 0.80
DEFAULT_MAX_MEMORY_MB = 10240  # 실제 상한은 VM 총 메모리의 80% ÷ 슬롯 수 와 이 값 중 작은 쪽
# CPU 감시 기준(2027-01-02 사용자 지시 "CPU 감시 기준도 바꿔줘"): 전체 사용률 80%/70% 대신, 그 슬롯 자식 그룹이 쓰는 몫을 뺀
# '다른 일'의 사용률로 판단한다 — 연구가 2코어를 꽉 써도 스스로 멈추지 않고, VM 의 다른 일이 바빠질 때만 물러난다.
RESEARCH_CPU_PAUSE_PERCENT = 60.0   # 다른 일이 이만큼 이상 쓰면 일시 중지(2코어 VM 에서 약 1.2코어)
RESEARCH_CPU_RESUME_PERCENT = 40.0  # 다른 일이 이만큼 이하로 내려오면 재개(약 0.8코어)
DEFAULT_MAX_DISK_MB = 2048
DEFAULT_MAX_RUNS = 60  # 종료 코드 3(진행 중)을 이만큼 반복해도 안 끝나면 실패로 본다
MAX_INTERRUPTIONS = 6  # 재부팅·재배포로 끊긴 횟수 상한
POST_PUBLISH_COOLDOWN_SECONDS = 12 * 60  # 결과 push → 자동배포가 스케줄러를 재시작할 때까지 새 작업을 시작하지 않는다
PUBLISH_QUEUE_MAX_AGE_SECONDS = 12 * 3600  # 미룬 결과 반영이 이보다 오래 기다리면 다른 슬롯이 돌고 있어도 push(안전판)
LOG_TAIL_CHARS = 2000
KEEP_LOGS = 5
PEAK_HISTORY = 5  # 작업마다 남기는 최근 실행별 최대 메모리 기록 수

# 동시 실행(2026-10-10 사용자 지시 "새로 등록한 연구가 한 줄 대기열이 아니라 함께 진행되게"): 슬롯 N 개.
# VM 은 2 vCPU·12GB·스왑 없음이고 다른 프로젝트와 함께 쓰므로 처리량이 아니라 '진행이 섞이게' 하는 것이 목적이다.
# 보호 장치(여유 확인·메모리 예약·CPU 일시 중지·디스크)는 슬롯마다 그대로 걸린다. N=1 이면 예전(한 번에 한 작업)과 같다.
DEFAULT_MAX_PARALLEL = 3
MAX_PARALLEL_CAP = 4
MAX_PARALLEL_ENV = "RESEARCH_JOBS_MAX_PARALLEL"
CPU_GUARD_STALE_SECONDS = 60.0  # 이보다 오래 소식 없는 슬롯은 CPU 조정 명단에서 뺀다(최소값, 실제는 poll×6 과 큰 쪽)
CPU_GUARD_LOCK_WAIT_SECONDS = 2.0  # 조정 파일 락을 이만큼 못 잡으면 그 회차는 자기 자식만 보고 판단한다(예전 방식)


def max_parallel() -> int:
    """동시에 돌릴 연구 작업 수 N(기본 3, 환경 변수 RESEARCH_JOBS_MAX_PARALLEL, 1~4 로 자름)."""
    raw = os.environ.get(MAX_PARALLEL_ENV, "").strip()
    try:
        value = int(raw) if raw else DEFAULT_MAX_PARALLEL
    except ValueError:
        value = DEFAULT_MAX_PARALLEL
    return max(1, min(MAX_PARALLEL_CAP, value))


def slot_lock_path(cfg: "Config", slot: int) -> Path:
    """슬롯 0 은 예전 이름(runner.lock)을 그대로 쓴다 — N=1 이면 동작·파일이 예전과 같다."""
    return cfg.state_dir / ("runner.lock" if slot == 0 else f"runner-slot-{slot}.lock")

PUBLISH_MAX_FILE_BYTES = 256 * 1024
PUBLISH_MAX_TOTAL_BYTES = 1024 * 1024
PUBLISH_EXTENSIONS = (".json", ".md", ".csv", ".txt")
REPORT_RENDER_MAX_CHARS = 200_000

JOB_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
GROUP_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,31}$")
STATUSES = ("pending", "running", "in_progress", "done", "failed", "cancelled", "invalid")

SECRET_PATTERNS = (
    r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----",
    r"\bghp_[A-Za-z0-9]{30,}", r"\bgithub_pat_[A-Za-z0-9_]{30,}",
    r"\bsk-ant-[A-Za-z0-9_-]{20,}", r"\bsk-[A-Za-z0-9]{32,}",
    r"\bAKIA[0-9A-Z]{16}\b", r"\bxox[baprs]-[A-Za-z0-9-]{10,}",
    r"\bAIza[0-9A-Za-z_-]{35}\b", r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b",
)
_SENSITIVE_ENV = re.compile(r"(KEY|TOKEN|SECRET|PASSWORD|PASSPHRASE)", re.I)
_NO_CREDENTIALS = re.compile(
    r"permission denied|permission to \S+ denied|authentication failed|could not read username|"
    r"access denied|publickey|write access to repository not granted|returned error: 403|\b403\b|terminal prompts disabled",
    re.I,
)
_NON_FAST_FORWARD = re.compile(r"non-fast-forward|fetch first|rejected|failed to update ref|cannot lock ref", re.I)


# ---------------------------------------------------------------------------
# 설정·경로
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Config:
    repo_root: Path = PROJECT_ROOT
    jobs_dir: Path = PROJECT_ROOT / "research" / "jobs"
    state_dir: Path = PROJECT_ROOT / "data" / "research_jobs"
    results_dir: Path = PROJECT_ROOT / "data" / "research_results"
    publish_prefix: str = "research/results"
    python: str = sys.executable
    satellite_lab: bool = True  # 대기 작업이 없는 창을 새틀라이트 R&D 센터 심판에 쓴다(아래 _satellite_lab_turn)

    @classmethod
    def for_root(cls, root: Path) -> "Config":
        root = Path(root)
        return cls(repo_root=root, jobs_dir=root / "research" / "jobs", state_dir=root / "data" / "research_jobs",
                   results_dir=root / "data" / "research_results", satellite_lab=False)

    @property
    def state_path(self) -> Path:
        return self.state_dir / "state.json"

    def work_dir(self, job_id: str) -> Path:
        return self.state_dir / "work" / job_id

    def out_dir(self, job_id: str) -> Path:
        return self.work_dir(job_id) / "out"

    def checkpoint_dir(self, job_id: str) -> Path:
        return self.work_dir(job_id) / "checkpoint"

    def log_dir(self, job_id: str) -> Path:
        return self.state_dir / "logs" / job_id


@dataclass(frozen=True)
class JobDef:
    id: str
    title: str
    entrypoint: str
    args: tuple[str, ...]
    timeout_seconds: int
    max_attempts: int
    resumable: bool
    outputs: tuple[str, ...]
    summary_from: Optional[str]
    priority: int
    revision: str = "1"
    max_memory_mb: int = DEFAULT_MAX_MEMORY_MB
    max_disk_mb: int = DEFAULT_MAX_DISK_MB
    max_runs: int = DEFAULT_MAX_RUNS
    exclusive_group: Optional[str] = None


# ---------------------------------------------------------------------------
# 비밀 가리기
# ---------------------------------------------------------------------------
def redact(text: str) -> str:
    text = str(text or "")
    for pattern in SECRET_PATTERNS:
        text = re.sub(pattern, "[가림]", text)
    text = re.sub(r"(://)[^@/\s]+@", r"\1***@", text)  # URL 안의 자격 증명
    for key, value in os.environ.items():
        if _SENSITIVE_ENV.search(key) and value and len(value) >= 8:
            text = text.replace(value, "[가림]")
    return text


def looks_secret(text: str) -> bool:
    return any(re.search(p, text or "") for p in SECRET_PATTERNS)


# ---------------------------------------------------------------------------
# 작업 정의 검증
# ---------------------------------------------------------------------------
def _safe_rel(path: str) -> bool:
    if not isinstance(path, str) or not path or path.startswith(("/", "\\")) or "\\" in path:
        return False
    parts = Path(path).parts
    return ".." not in parts and "." not in parts


def validate_job(data: object, dir_name: str, repo_root: Path = PROJECT_ROOT) -> tuple[Optional[JobDef], str]:
    """job.json 내용을 검증한다. (JobDef, "") 또는 (None, 사유)."""
    if not isinstance(data, dict):
        return None, "job.json 이 객체(JSON object)가 아닙니다"
    required = ("id", "title", "entrypoint", "args", "timeout_seconds", "max_attempts", "resumable", "outputs",
                "summary_from", "priority")
    missing = [k for k in required if k not in data]
    if missing:
        return None, f"필수 필드 없음: {', '.join(missing)}"
    job_id = data["id"]
    if not isinstance(job_id, str) or not JOB_ID_RE.match(job_id):
        return None, "id 는 소문자·숫자·. _ - 로 된 64자 이하여야 합니다"
    if job_id != dir_name:
        return None, f"id({job_id})가 폴더 이름({dir_name})과 다릅니다"
    if not isinstance(data["title"], str) or not data["title"].strip():
        return None, "title 이 비어 있습니다"
    entry = data["entrypoint"]
    if not _safe_rel(entry) or not entry.endswith(".py"):
        return None, "entrypoint 는 저장소 루트 기준 .py 상대 경로여야 합니다(.. 금지)"
    if not (Path(repo_root) / entry).is_file():
        return None, f"entrypoint 파일이 없습니다: {entry}"
    args = data["args"]
    if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
        return None, "args 는 문자열 목록이어야 합니다"
    if any(a in ("--out", "--checkpoint") for a in args):
        return None, "args 에 --out/--checkpoint 를 넣지 마세요(실행기가 붙입니다)"

    def _int(name, lo, hi):
        value = data.get(name)
        if isinstance(value, bool) or not isinstance(value, int) or not lo <= value <= hi:
            raise ValueError(f"{name} 는 {lo}~{hi} 사이 정수여야 합니다")
        return value

    try:
        timeout = _int("timeout_seconds", 60, 3 * 3600)
        attempts = _int("max_attempts", 1, 10)
        priority = _int("priority", -1000, 1000)
        max_memory = _int("max_memory_mb", 256, 10240) if "max_memory_mb" in data else DEFAULT_MAX_MEMORY_MB
        max_disk = _int("max_disk_mb", 16, 20480) if "max_disk_mb" in data else DEFAULT_MAX_DISK_MB
        max_runs = _int("max_runs", 1, 500) if "max_runs" in data else DEFAULT_MAX_RUNS
    except ValueError as exc:
        return None, str(exc)
    if not isinstance(data["resumable"], bool):
        return None, "resumable 은 true/false 여야 합니다"
    outputs = data["outputs"]
    if not isinstance(outputs, list) or not outputs or not all(_safe_rel(o) for o in outputs):
        return None, "outputs 는 비어 있지 않은 상대 경로 목록이어야 합니다(.. 금지)"
    if len(set(outputs)) != len(outputs):
        return None, "outputs 에 중복이 있습니다"
    summary_from = data["summary_from"]
    if summary_from is not None and (not isinstance(summary_from, str) or not summary_from.strip()):
        return None, "summary_from 은 키 경로 문자열(예: verdicts) 또는 null 이어야 합니다"
    if summary_from and ":" in summary_from and summary_from.split(":", 1)[0] not in outputs:
        return None, "summary_from 의 파일 부분이 outputs 에 없습니다"
    if not data["resumable"] and timeout > longest_window_seconds() - END_MARGIN_SECONDS:
        return None, "재개 불가(resumable=false) 작업의 timeout_seconds 가 가장 긴 실행 창보다 깁니다"
    revision = data.get("revision", 1)
    if isinstance(revision, bool) or not isinstance(revision, (int, str)):
        return None, "revision 은 정수 또는 문자열이어야 합니다"
    group = data.get("exclusive_group")
    if group is not None and (not isinstance(group, str) or not GROUP_RE.match(group)):
        return None, "exclusive_group 은 소문자·숫자·. _ - 로 된 32자 이하 문자열이어야 합니다"
    return JobDef(
        id=job_id, title=data["title"].strip(), entrypoint=entry, args=tuple(args), timeout_seconds=timeout,
        max_attempts=attempts, resumable=data["resumable"], outputs=tuple(outputs),
        summary_from=summary_from.strip() if summary_from else None, priority=priority, revision=str(revision),
        max_memory_mb=max_memory, max_disk_mb=max_disk, max_runs=max_runs, exclusive_group=group,
    ), ""


def load_job_definitions(cfg: Config) -> tuple[dict[str, JobDef], dict[str, str]]:
    valid: dict[str, JobDef] = {}
    invalid: dict[str, str] = {}
    if not cfg.jobs_dir.is_dir():
        return valid, invalid
    for job_file in sorted(cfg.jobs_dir.glob("*/job.json")):
        name = job_file.parent.name
        try:
            data = json.loads(job_file.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            invalid[name] = f"job.json 을 읽지 못함: {type(exc).__name__}"
            continue
        job, reason = validate_job(data, name, cfg.repo_root)
        if job is None:
            invalid[name] = reason
        else:
            valid[job.id] = job
    return valid, invalid


# ---------------------------------------------------------------------------
# 상태 파일
# ---------------------------------------------------------------------------
@contextlib.contextmanager
def _flock(path: Path, blocking: bool = True):
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(path, "a+")
    try:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
        except BlockingIOError:
            yield False
            return
        try:
            yield True
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)
    finally:
        handle.close()


def _empty_state() -> dict:
    return {"version": 1, "jobs": {}, "runner": {}}


def load_state(cfg: Config) -> dict:
    try:
        state = json.loads(cfg.state_path.read_text(encoding="utf-8"))
        if isinstance(state, dict) and isinstance(state.get("jobs"), dict):
            state.setdefault("runner", {})
            return state
    except (FileNotFoundError, ValueError):
        pass
    # 권한 없음 등 다른 OSError 는 그대로 올린다 — 빈 상태로 보이면 관리 도구가 106개 작업을 전부 '대기'로 보여 주고
    # (2026-11-19, quant 전용 파일을 ubuntu 로 읽음), 그 상태로 저장하면 실행 기록이 지워진다.
    return _empty_state()


def save_state(cfg: Config, state: dict) -> None:
    cfg.state_dir.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix="state.", suffix=".tmp", dir=str(cfg.state_dir))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(state, handle, ensure_ascii=False, indent=2, default=str)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, cfg.state_path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


@contextlib.contextmanager
def edit_state(cfg: Config):
    """짧은 읽기-수정-쓰기 구간. 실행기와 관리 CLI 가 동시에 써도 서로 덮어쓰지 않게 한다."""
    with _flock(cfg.state_dir / "state.lock"):
        state = load_state(cfg)
        yield state
        save_state(cfg, state)


def _new_entry(job: JobDef) -> dict:
    return {"status": "pending", "title": job.title, "revision": job.revision, "priority": job.priority,
            "failures": 0, "runs": 0, "interruptions": 0, "last_started_at": None, "last_finished_at": None,
            "last_duration_seconds": None, "last_exit_code": None, "last_reason": None, "log_tail": "",
            "pid": None, "cancel_requested": False, "notified_signature": None, "summary": None,
            "publish": None, "result_dir": None}


def _now_iso(now: Optional[datetime] = None) -> str:
    return (now or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat(timespec="seconds")


def sync_definitions(cfg: Config, state: dict, jobs: dict[str, JobDef], invalid: dict[str, str]) -> list[tuple[str, str]]:
    """정의와 상태를 맞춘다. 새로 알릴 잘못된 작업 [(id, 사유)] 를 돌려준다(같은 사유는 한 번만)."""
    to_notify = []
    for job_id, job in jobs.items():
        entry = state["jobs"].get(job_id)
        if entry is not None and entry.get("status") == "running" and str(entry.get("revision")) != job.revision:
            continue  # 다른 슬롯이 아직 돌리는 중 — 끝난 뒤(또는 멈춘 실행으로 복구된 뒤) 다음 회차에 새 revision 으로 바꾼다
        if entry is None or entry.get("status") == "invalid" or str(entry.get("revision")) != job.revision:
            if entry is not None and str(entry.get("revision")) != job.revision:
                shutil.rmtree(cfg.work_dir(job_id), ignore_errors=True)  # 정의가 바뀌면 처음부터
            state["jobs"][job_id] = _new_entry(job)
        else:
            entry.update(title=job.title, priority=job.priority)
    for job_id, reason in invalid.items():
        entry = state["jobs"].setdefault(job_id, {"status": "invalid", "title": job_id})
        if entry.get("status") in ("running",):
            continue
        entry["status"] = "invalid"
        entry["last_reason"] = reason
        sig = hashlib.sha1(reason.encode()).hexdigest()[:12]
        if entry.get("notified_signature") != sig:
            entry["notified_signature"] = sig
            to_notify.append((job_id, reason))
    return to_notify


def _proc_start_ticks(pid: int) -> Optional[int]:
    """/proc/<pid>/stat 의 시작 시각(부팅 후 틱). pid 재사용을 가려낸다. 리눅스가 아니면 None."""
    try:
        raw = Path(f"/proc/{pid}/stat").read_text()
        return int(raw[raw.rindex(")") + 2:].split()[19])
    except (OSError, ValueError, IndexError):
        return None


def pid_alive(pid: object, start_ticks: object = None) -> bool:
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    except OSError:
        return False
    if isinstance(start_ticks, int) and not isinstance(start_ticks, bool):
        current = _proc_start_ticks(pid)
        if current is not None and current != start_ticks:
            return False  # 같은 번호를 다른 프로세스가 물려받았다
    return True


def slot_lock_held(cfg: Config, slot: int) -> bool:
    """다른 회차가 그 슬롯 락을 잡고 있는가(잠깐 잡아 보고 바로 놓는다)."""
    with _flock(slot_lock_path(cfg, slot), blocking=False) as got:
        return not got


def live_run_checker(cfg: Config, state: dict, my_slot: Optional[int]) -> Callable[[str, dict], bool]:
    """running 항목이 다른 살아 있는 슬롯에서 정말 돌고 있는지 판단하는 함수를 만든다.

    살아 있음 = 기록된 슬롯이 내 슬롯이 아니고, 그 슬롯의 점유 기록(state.runner.slots)이 같은 실행 토큰을 가리키며,
    그 슬롯 락이 잡혀 있고, 자식 pid 가 기록돼 있다면 그 pid(시작 시각까지)가 살아 있다.
    슬롯을 새로 잡은 회차는 점유 기록을 자기 토큰으로 덮으므로, 죽은 실행이 남긴 토큰은 다시 살아 보이지 않는다.
    """
    slots = (state.get("runner") or {}).get("slots") or {}

    def _is_live(job_id: str, entry: dict) -> bool:
        slot = entry.get("slot")
        if not isinstance(slot, int) or isinstance(slot, bool) or slot == my_slot:
            return False
        record = slots.get(str(slot)) or {}
        if not entry.get("run_token") or record.get("token") != entry.get("run_token") or record.get("job_id") != job_id:
            return False
        if not slot_lock_held(cfg, slot):
            return False
        child = entry.get("child_pid")
        return child is None or pid_alive(child, entry.get("child_start"))
    return _is_live


def recover_stale(state: dict, jobs: dict[str, JobDef], is_live: Optional[Callable[[str, dict], bool]] = None) -> list[str]:
    """슬롯 락을 잡은 상태에서 호출한다. is_live 가 없으면(예전 방식) running 은 모두 죽은 실행으로 본다.

    동시 실행에서는 다른 살아 있는 슬롯이 돌리는 작업(is_live 가 True)은 건드리지 않는다.
    연구 결과 push(자동 배포가 스케줄러를 재시작)로 끊긴 실행은 끊김 횟수 상한에 세지 않는다 — 동시 실행에서는
    한 작업의 결과 반영이 다른 슬롯을 끊는 일이 정상적으로 생기기 때문이다(결과 push 는 작업마다 한 번뿐이라 유한하다).
    """
    recovered = []
    last_publish = _parse_iso((state.get("runner") or {}).get("last_publish_at"))
    for job_id, entry in state["jobs"].items():
        if entry.get("status") != "running":
            continue
        if is_live is not None and is_live(job_id, entry):
            continue
        started = _parse_iso(entry.get("last_started_at"))
        by_publish = last_publish is not None and started is not None and started <= last_publish
        if by_publish:
            entry["publish_interruptions"] = int(entry.get("publish_interruptions") or 0) + 1
        else:
            entry["interruptions"] = int(entry.get("interruptions") or 0) + 1
        entry.update(pid=None, child_pid=None, child_start=None, slot=None, run_token=None)
        job = jobs.get(job_id)
        if entry.get("interruptions", 0) > MAX_INTERRUPTIONS:
            entry["status"] = "failed"
            entry["last_reason"] = f"실행 중 {entry['interruptions']}번 끊김(재부팅·재배포 반복)"
        else:
            entry["status"] = "in_progress" if (job is None or job.resumable) else "pending"
            entry["last_reason"] = ("다른 연구의 결과 반영(재배포)으로 끊김 — 이어서 실행 대기" if by_publish
                                    else "이전 실행이 끊김(재부팅·재배포) — 이어서 실행 대기")
        recovered.append(job_id)
    return recovered


def _parse_iso(value: object) -> Optional[datetime]:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


# ---------------------------------------------------------------------------
# 창·예산
# ---------------------------------------------------------------------------
def longest_window_seconds() -> int:
    return max((datetime.combine(datetime.min, e) - datetime.combine(datetime.min, s)).seconds for s, e in RUN_WINDOWS)


def active_windows(now: datetime) -> tuple[tuple[time, time], ...]:
    """지금 유효한 실행 창(2026-10-08 부터 스프린트 별도 창 없이 RUN_WINDOWS 하나)."""
    return RUN_WINDOWS


def window_end_for(now: datetime) -> Optional[datetime]:
    """now 가 실행 창 안이면 그 창의 끝(tz-aware), 아니면 None."""
    local = now.astimezone(KST)
    for start, end in active_windows(now):
        if start <= local.time() < end:
            return datetime.combine(local.date(), end, tzinfo=KST)
    return None


def budget_for(job: JobDef, now: datetime, window_end: datetime) -> tuple[int, bool]:
    """(이번 실행 시간 예산 초, 창 때문에 줄었는지)."""
    remaining = int((window_end - now).total_seconds()) - END_MARGIN_SECONDS
    budget = min(job.timeout_seconds, remaining)
    return max(budget, 0), budget < job.timeout_seconds


def _live_running(state: dict, is_live: Optional[Callable[[str, dict], bool]]) -> list[tuple[str, dict]]:
    """running 항목 중 정말 살아 있는 것(is_live 가 없으면 모두)."""
    return [(jid, e) for jid, e in state["jobs"].items()
            if e.get("status") == "running" and (is_live is None or is_live(jid, e))]


def solo_running(state: dict, is_live: Optional[Callable[[str, dict], bool]] = None) -> bool:
    """메모리 초과 뒤 단독 재시도 중인 작업이 살아 있는가(그동안 다른 연구·R&D 계산은 시작하지 않는다)."""
    return any(e.get("solo_retry") for _jid, e in _live_running(state, is_live))


def pick_job(state: dict, jobs: dict[str, JobDef], now: datetime, window_end: datetime, *,
             is_live: Optional[Callable[[str, dict], bool]] = None, solo_allowed: bool = True) -> tuple[Optional[JobDef], int, bool]:
    """다음에 돌릴 작업. 같은 exclusive_group 이 이미 실행 중이면 그 작업은 건너뛴다(실패·횟수 변화 없음).
    solo_retry 작업은 solo_allowed(다른 등록 작업·R&D 계산이 하나도 안 도는 때)일 때만 고르고,
    단독 재시도가 도는 동안은 아무것도 새로 고르지 않는다. is_live 로 죽은 슬롯의 running 항목은 그룹을 막지 않게 한다."""
    live = _live_running(state, is_live)
    if any(e.get("solo_retry") for _jid, e in live):
        return None, 0, False
    busy_groups = {jobs[jid].exclusive_group for jid, _e in live if jid in jobs and jobs[jid].exclusive_group}
    candidates = [j for j in jobs.values() if state["jobs"].get(j.id, {}).get("status") in ("pending", "in_progress")]
    for job in sorted(candidates, key=lambda j: (j.priority, j.id)):
        if job.exclusive_group and job.exclusive_group in busy_groups:
            continue
        if not solo_allowed and state["jobs"][job.id].get("solo_retry"):
            continue
        budget, shortened = budget_for(job, now, window_end)
        if budget < MIN_BUDGET_SECONDS:
            continue
        if not job.resumable and shortened:
            continue  # 재개 불가 작업은 한 번에 끝낼 시간이 있을 때만
        return job, budget, shortened
    return None, 0, False


# ---------------------------------------------------------------------------
# 자원 점검
# ---------------------------------------------------------------------------
def free_disk_mb(path: Path) -> Optional[float]:
    try:
        path.mkdir(parents=True, exist_ok=True)
        return shutil.disk_usage(path).free / 1024 / 1024
    except OSError:
        return None


def dir_size_mb(path: Path) -> float:
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            with contextlib.suppress(OSError):
                total += os.lstat(os.path.join(root, name)).st_size
    return total / 1024 / 1024


def tree_rss_mb(pid: int) -> Optional[float]:
    """pid 와 그 자손 프로세스의 RSS 합(MB). 리눅스가 아니면 None."""
    if not Path("/proc").is_dir():
        return None
    seen, stack, total = set(), [pid], 0.0
    while stack:
        current = stack.pop()
        if current in seen:
            continue
        seen.add(current)
        try:
            for line in Path(f"/proc/{current}/status").read_text().splitlines():
                if line.startswith("VmRSS:"):
                    total += int(line.split()[1]) / 1024
                    break
            for task in Path(f"/proc/{current}/task").iterdir():
                with contextlib.suppress(OSError, ValueError):
                    stack.extend(int(c) for c in (task / "children").read_text().split())
        except (OSError, ValueError):
            continue
    return total


def _system_available_mb() -> Optional[float]:
    from core.resource_guard import available_memory_mb

    return available_memory_mb()


def _system_total_mb() -> Optional[float]:
    from core.resource_guard import total_memory_mb

    return total_memory_mb()


def _memory_reserve_mb(total_mb: Optional[float] = None) -> float:
    total_mb = _system_total_mb() if total_mb is None else total_mb
    return max(ABORT_AVAILABLE_MEMORY_MB, total_mb * SYSTEM_MEMORY_RESERVE_FRACTION) if total_mb else ABORT_AVAILABLE_MEMORY_MB


def _effective_job_memory_limit_mb(job: JobDef, total_mb: Optional[float] = None, slots: Optional[int] = None) -> int:
    """자식 트리 RSS 상한 = min(job.max_memory_mb, 총 메모리 80% / 슬롯 수 N). 슬롯 수로 나누므로 N 개가 동시에 돌아도
    합이 총 메모리의 80%(= 20% 시스템 예약)를 넘지 않는다. 나중에 다른 슬롯이 시작해도 이미 도는 작업의 상한은 그대로다."""
    total_mb = _system_total_mb() if total_mb is None else total_mb
    if total_mb is None:
        return job.max_memory_mb
    slots = max_parallel() if slots is None else max(1, int(slots))
    return min(job.max_memory_mb, max(256, int(total_mb * MAX_JOB_MEMORY_FRACTION / slots)))


def start_memory_ok(job: JobDef, available_mb: Optional[float], total_mb: Optional[float], others_running: int,
                    slots: Optional[int] = None) -> tuple[bool, str]:
    """새 슬롯을 시작해도 되는가. 혼자 돌 때는 예전처럼 '20% 예약'만, 다른 연구가 이미 돌고 있으면
    '예약 + 이 작업의 메모리 상한'만큼 여유가 있어야 시작한다."""
    if available_mb is None:
        return True, ""
    reserve = _memory_reserve_mb(total_mb)
    need = reserve + (_effective_job_memory_limit_mb(job, total_mb, slots) if others_running > 0 else 0)
    if available_mb < need:
        what = f"예약 {int(reserve)}MB" + (f" + 작업 상한 {int(need - reserve)}MB" if need > reserve else "")
        return False, f"연구 메모리 여유 부족({int(available_mb)}MB < {what})"
    return True, ""


def _read_cpu_counters() -> Optional[tuple[int, int]]:
    """Aggregate CPU (total ticks, idle+iowait ticks) from /proc/stat."""
    try:
        line = Path("/proc/stat").read_text().splitlines()[0].split()
        if line[0] != "cpu" or len(line) < 5:
            return None
        values = [int(v) for v in line[1:]]
        return sum(values), values[3] + (values[4] if len(values) > 4 else 0)
    except (OSError, ValueError, IndexError):
        return None


def _group_cpu_ticks(pgid: int) -> Optional[int]:
    """프로세스 그룹 pgid 에 속한 살아 있는 프로세스들의 utime+stime 합(/proc/<pid>/stat, /proc/stat 과 같은 USER_HZ 단위)."""
    total, seen = 0, False
    try:
        entries = os.listdir("/proc")
    except OSError:
        return None
    for name in entries:
        if not name.isdigit():
            continue
        try:
            raw = Path("/proc", name, "stat").read_text()
        except OSError:
            continue
        fields = raw[raw.rfind(")") + 2:].split()
        try:
            if int(fields[2]) != pgid:
                continue
            total += int(fields[11]) + int(fields[12])
            seen = True
        except (IndexError, ValueError):
            continue
    return total if seen else 0


class _CpuUsageSampler:
    """전체 CPU 사용률 — attach(pgid) 뒤에는 그 그룹(연구 자식) 몫을 뺀 '다른 일'의 사용률(2027-01-02)."""

    def __init__(self):
        self.previous = _read_cpu_counters()
        self.pgid: Optional[int] = None
        self.previous_own: Optional[int] = None

    def attach(self, pgid: int) -> None:
        self.pgid = int(pgid)
        self.previous = _read_cpu_counters()
        self.previous_own = _group_cpu_ticks(self.pgid)

    def sample_percent(self) -> Optional[float]:
        current = _read_cpu_counters()
        previous, self.previous = self.previous, current
        own_delta = 0
        if self.pgid is not None:
            own = _group_cpu_ticks(self.pgid)
            prev_own, self.previous_own = self.previous_own, own
            if own is not None and prev_own is not None:
                own_delta = max(0, own - prev_own)  # 끝난 손자 프로세스 몫이 사라지면 음수가 될 수 있다 — 0 으로
        if current is None or previous is None:
            return None
        total_delta = current[0] - previous[0]
        idle_delta = current[1] - previous[1]
        if total_delta <= 0:
            return None
        return max(0.0, min(100.0, 100.0 * (total_delta - idle_delta - own_delta) / total_delta))


class CpuGuard:
    """여러 슬롯의 CPU 일시 중지를 맞추는 작은 공유 파일(state_dir/cpu_guard.json, 락 cpu_guard.lock).

    각 슬롯의 감시 루프는 자기 자식만 SIGSTOP/SIGCONT 한다. 다른 일의 CPU(전체 − 자기 자식 몫)가 60% 이상이면 '멈추지 않은 자식 중 가장 낮은
    우선순위(priority 숫자가 가장 큰 것, 같으면 가장 늦게 시작한 것)' 하나만 멈추고, 40% 이하면 멈춘 자식 중 가장 높은
    우선순위부터(멈춘 순서의 반대) 하나씩 재개한다. 어느 슬롯이든 한 번 조치하면 poll 간격(×0.8) 동안은 아무도 추가로
    조치하지 않아 '한 감시 주기에 하나씩'이 된다. 파일·락을 쓰지 못하면 decide() 가 None 을 돌려주고 호출자는 예전처럼
    자기 자식만 보고 멈춘다(조정 실패가 보호를 약하게 만들지 않게).
    """

    def __init__(self, state_dir: Path, key: str, priority: int, started: float, poll_interval: float,
                 clock: Callable[[], float] = _time.time):
        self.path = Path(state_dir) / "cpu_guard.json"
        self.lock = Path(state_dir) / "cpu_guard.lock"
        self.key, self.priority, self.started = key, int(priority), float(started)
        self.min_gap = max(0.0, poll_interval * 0.8)
        self.stale = max(CPU_GUARD_STALE_SECONDS, poll_interval * 6)
        self.clock = clock
        self.pid: Optional[int] = None

    @contextlib.contextmanager
    def _locked(self):
        deadline = _time.monotonic() + CPU_GUARD_LOCK_WAIT_SECONDS
        while True:
            with _flock(self.lock, blocking=False) as got:
                if got:
                    yield True
                    return
            if _time.monotonic() >= deadline:
                yield False
                return
            _time.sleep(0.05)

    def _load(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("children"), dict):
                return data
        except (OSError, ValueError):
            pass
        return {"children": {}, "last_action_at": 0.0}

    def _save(self, data: dict) -> None:
        fd, tmp = tempfile.mkstemp(prefix="cpu_guard.", suffix=".tmp", dir=str(self.path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(data, handle)
            os.replace(tmp, self.path)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(tmp)
            raise

    @staticmethod
    def _order(item: tuple[str, dict]) -> tuple:
        key, child = item
        return int(child.get("priority") or 0), float(child.get("started") or 0.0), key

    def decide(self, cpu_percent: Optional[float], paused: bool) -> Optional[str]:
        """"pause" | "resume" | "hold" — 조정 파일을 못 쓰면 None(호출자가 예전 방식으로 판단)."""
        try:
            with self._locked() as got:
                if not got:
                    return None
                now = self.clock()
                data = self._load()
                children = {k: v for k, v in data["children"].items()
                            if isinstance(v, dict) and k != self.key and now - float(v.get("heartbeat") or 0) <= self.stale
                            and pid_alive(v.get("pid"))}
                me = {"pid": self.pid, "priority": self.priority, "started": self.started, "paused": bool(paused),
                      "heartbeat": now}
                children[self.key] = me
                gap_ok = now - float(data.get("last_action_at") or 0.0) >= self.min_gap
                action = "hold"
                if cpu_percent is None:
                    action = "resume" if paused else "hold"  # 판단할 수 없으면 멈춰 두지 않는다(예전과 같음)
                elif cpu_percent >= RESEARCH_CPU_PAUSE_PERCENT and not paused and gap_ok:
                    running = [(k, v) for k, v in children.items() if not v.get("paused")]
                    if max(running, key=self._order)[0] == self.key:
                        action = "pause"
                elif cpu_percent <= RESEARCH_CPU_RESUME_PERCENT and paused and gap_ok:
                    stopped = [(k, v) for k, v in children.items() if v.get("paused")]
                    if min(stopped, key=self._order)[0] == self.key:
                        action = "resume"
                if action in ("pause", "resume"):
                    me["paused"] = action == "pause"
                    data["last_action_at"] = now
                data["children"] = children
                self._save(data)
                return action
        except Exception:  # noqa: BLE001 — 조정 실패는 예전 방식(자기 자식만)으로 떨어진다
            return None

    def leave(self) -> None:
        with contextlib.suppress(Exception):
            with self._locked() as got:
                if got:
                    data = self._load()
                    if data["children"].pop(self.key, None) is not None:
                        self._save(data)


# ---------------------------------------------------------------------------
# 자식 실행
# ---------------------------------------------------------------------------
@dataclass
class RunOutcome:
    exit_code: Optional[int]
    stopped_by: Optional[str]  # None | budget | cancel | job_memory | job_disk | system_memory | system_disk
    duration: float
    log_tail: str
    log_path: Optional[Path] = None
    peak_rss_mb: Optional[float] = None


def _child_preexec() -> None:  # pragma: no cover - 자식 프로세스 안에서 돈다
    with contextlib.suppress(OSError):
        os.nice(5)


def build_command(cfg: Config, job: JobDef) -> list[str]:
    cmd = [cfg.python, str(cfg.repo_root / job.entrypoint), *job.args,
           "--out", str(cfg.out_dir(job.id)), "--checkpoint", str(cfg.checkpoint_dir(job.id))]
    ionice = shutil.which("ionice")
    if ionice:
        cmd = [ionice, "-c", "3", *cmd]  # 디스크 입출력도 가장 낮은 우선순위(idle)
    return cmd


def _kill_group(proc: subprocess.Popen, sig: int) -> None:
    with contextlib.suppress(ProcessLookupError, PermissionError, OSError):
        os.killpg(proc.pid, sig)


def run_child(cfg: Config, job: JobDef, budget: int, *, poll_interval: float = 5.0,
              cancel_check: Callable[[], bool] = lambda: False,
              system_memory: Callable[[], Optional[float]] = _system_available_mb,
              on_start: Optional[Callable[[subprocess.Popen], None]] = None, guard_key: Optional[str] = None,
              memory_limit_mb: Optional[int] = None) -> RunOutcome:
    """자식 하나를 돌리며 5초마다 예산·취소·메모리·디스크·CPU 를 감시한다.

    guard_key 가 있으면 CPU 일시 중지를 다른 슬롯과 CpuGuard 로 맞춘다(없으면 혼자 판단 — 예전 방식).
    on_start(proc) 는 자식이 뜬 직후 불린다(상태에 자식 pid 를 남기는 용도).
    """
    cfg.out_dir(job.id).mkdir(parents=True, exist_ok=True)
    cfg.checkpoint_dir(job.id).mkdir(parents=True, exist_ok=True)
    log_dir = cfg.log_dir(job.id)
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"{datetime.now(KST).strftime('%Y%m%d-%H%M%S')}.log"
    deadline = _time.time() + budget
    cpu_sampler = _CpuUsageSampler()
    if memory_limit_mb is None:
        memory_limit_mb = _effective_job_memory_limit_mb(job)
    peak: dict = {}
    memory_reserve_mb = _memory_reserve_mb()
    env = {**os.environ, "PYTHONUNBUFFERED": "1", "RESEARCH_JOB_ID": job.id,
           "RESEARCH_JOB_DEADLINE_EPOCH": str(int(deadline)), "RESEARCH_JOB_TIME_BUDGET_SECONDS": str(int(budget))}
    env.pop("PYTEST_CURRENT_TEST", None)
    started = _time.time()
    stopped_by: Optional[str] = None
    with open(log_path, "wb") as log:
        proc = subprocess.Popen(build_command(cfg, job), cwd=str(cfg.repo_root), stdout=log, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, env=env, start_new_session=True, preexec_fn=_child_preexec)
        if hasattr(cpu_sampler, "attach"):
            cpu_sampler.attach(proc.pid)  # start_new_session → 그룹 id = 자식 pid. 이후 '다른 일'의 사용률로 판단
        guard = CpuGuard(cfg.state_dir, guard_key, job.priority, started, poll_interval) if guard_key else None
        if guard is not None:
            guard.pid = proc.pid
        if on_start is not None:
            with contextlib.suppress(Exception):
                on_start(proc)
        try:
            stopped_by, _ = _watch_child(cfg, job, proc, deadline, poll_interval, cancel_check, system_memory,
                                                   cpu_sampler, guard, memory_limit_mb, memory_reserve_mb, peak)
        finally:
            if guard is not None:
                guard.leave()
        _kill_group(proc, signal.SIGKILL)  # 자식이 남긴 손자 프로세스 정리
    duration = _time.time() - started
    try:
        raw = log_path.read_bytes()[-LOG_TAIL_CHARS * 4:].decode("utf-8", "replace")
    except OSError:
        raw = ""
    _prune_logs(log_dir)
    return RunOutcome(proc.returncode, stopped_by, duration, redact(raw[-LOG_TAIL_CHARS:]), log_path, peak.get("mb"))


def _watch_child(cfg: Config, job: JobDef, proc: subprocess.Popen, deadline: float, poll_interval: float,
                 cancel_check: Callable[[], bool], system_memory: Callable[[], Optional[float]],
                 cpu_sampler: "_CpuUsageSampler", guard: Optional[CpuGuard], memory_limit_mb: int,
                 memory_reserve_mb: float, peak: Optional[dict] = None) -> tuple[Optional[str], bool]:
    stopped_by: Optional[str] = None
    last_disk_check = 0.0
    cpu_paused = False
    term_sent_at: Optional[float] = None
    while True:
        try:
            proc.wait(timeout=poll_interval)
            break
        except subprocess.TimeoutExpired:
            pass
        now = _time.time()
        cpu_percent = cpu_sampler.sample_percent()
        if term_sent_at is not None:
            if now - term_sent_at >= TERM_GRACE_SECONDS:
                _kill_group(proc, signal.SIGKILL)
            continue
        reason = None
        if now >= deadline:
            reason = "budget"
        elif cancel_check():
            reason = "cancel"
        else:
            rss = tree_rss_mb(proc.pid)
            if rss is not None and peak is not None and rss > peak.get("mb", 0.0):
                peak["mb"] = round(rss, 1)
            avail = system_memory()
            if rss is not None and rss > memory_limit_mb:
                reason = "job_memory"
            elif avail is not None and avail < memory_reserve_mb:
                reason = "system_memory"
            elif now - last_disk_check >= max(30.0, poll_interval):
                last_disk_check = now
                free = free_disk_mb(cfg.state_dir)
                if dir_size_mb(cfg.work_dir(job.id)) > job.max_disk_mb:
                    reason = "job_disk"
                elif free is not None and free < ABORT_FREE_DISK_MB:
                    reason = "system_disk"
        if reason:
            stopped_by = reason
            term_sent_at = now
            if cpu_paused:
                _kill_group(proc, signal.SIGCONT)
                cpu_paused = False
            if guard is not None:
                guard.leave()  # 끝나는 중인 자식은 CPU 조정 명단에서 뺀다(다른 슬롯의 일시 중지 차례를 막지 않게)
                guard = None
            _kill_group(proc, signal.SIGTERM)
        else:
            action = guard.decide(cpu_percent, cpu_paused) if guard is not None else None
            if action is None:  # 혼자이거나 조정 실패 — 자기 자식만 보고 판단(예전 방식)
                if cpu_paused and (cpu_percent is None or cpu_percent <= RESEARCH_CPU_RESUME_PERCENT):
                    action = "resume"
                elif not cpu_paused and cpu_percent is not None and cpu_percent >= RESEARCH_CPU_PAUSE_PERCENT:
                    action = "pause"
            if action == "resume" and cpu_paused:
                _kill_group(proc, signal.SIGCONT)
                cpu_paused = False
            elif action == "pause" and not cpu_paused:
                _kill_group(proc, signal.SIGSTOP)
                cpu_paused = True
    if cpu_paused:
        _kill_group(proc, signal.SIGCONT)
    return stopped_by, cpu_paused


def _prune_logs(log_dir: Path) -> None:
    logs = sorted(log_dir.glob("*.log"))
    for old in logs[:-KEEP_LOGS]:
        with contextlib.suppress(OSError):
            old.unlink()


# ---------------------------------------------------------------------------
# 결과 요약·보관·색인
# ---------------------------------------------------------------------------
def _dig(data: object, path: str) -> object:
    for part in [p for p in path.split(".") if p]:
        if isinstance(data, dict) and part in data:
            data = data[part]
        elif isinstance(data, list) and part.isdigit() and int(part) < len(data):
            data = data[int(part)]
        else:
            return None
    return data


def _short(value: object, limit: int = 120) -> str:
    if isinstance(value, (dict, list)):
        text = json.dumps(value, ensure_ascii=False)
    else:
        text = str(value)
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def extract_summary(job: JobDef, result_dir: Path, max_lines: int = 8) -> str:
    """summary_from 키 경로의 값을 짧은 여러 줄 문자열로. 없으면 빈 문자열."""
    if not job.summary_from:
        return ""
    spec = job.summary_from
    if ":" in spec:
        file_name, key_path = spec.split(":", 1)
    else:
        file_name = next((o for o in job.outputs if o.endswith(".json")), "")
        key_path = spec
    if not file_name:
        return ""
    try:
        data = json.loads((result_dir / file_name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    value = _dig(data, key_path)
    if value is None:
        return ""
    if isinstance(value, dict):
        lines = [f"{k}: {_short(v)}" for k, v in value.items()]
    elif isinstance(value, list):
        lines = [f"- {_short(v)}" for v in value]
    else:
        lines = [_short(value, 400)]
    if len(lines) > max_lines:
        lines = lines[:max_lines] + [f"… 외 {len(lines) - max_lines}개"]
    return redact("\n".join(lines))[:900]


def store_results(cfg: Config, job: JobDef) -> tuple[Optional[Path], list[str]]:
    """out 디렉터리의 선언된 결과를 data/research_results/<id>/ 로 옮긴다. (결과 폴더, 누락 목록)."""
    out = cfg.out_dir(job.id)
    missing = [o for o in job.outputs if not (out / o).is_file()]
    if missing:
        return None, missing
    target = cfg.results_dir / job.id
    staging = cfg.results_dir / f".{job.id}.new"
    shutil.rmtree(staging, ignore_errors=True)
    for rel in job.outputs:
        dest = staging / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(out / rel, dest)
    shutil.rmtree(target, ignore_errors=True)
    staging.rename(target)
    return target, []


def _md_inline(text: str) -> str:
    text = html.escape(text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    return re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)


def markdown_to_html(md: str) -> str:
    """표준 라이브러리만으로 하는 최소 변환(제목·목록·표·코드 블록·문단). 모든 텍스트는 escape 한다."""
    out: list[str] = []
    lines = md.splitlines()
    i = 0
    para: list[str] = []

    def flush():
        if para:
            out.append("<p>" + _md_inline(" ".join(para)) + "</p>")
            para.clear()

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if stripped.startswith("```"):
            flush()
            block = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                block.append(lines[i])
                i += 1
            out.append("<pre>" + html.escape("\n".join(block)) + "</pre>")
        elif re.match(r"^#{1,6} ", stripped):
            flush()
            level = min(len(stripped) - len(stripped.lstrip("#")) + 1, 6)
            out.append(f"<h{level}>{_md_inline(stripped.lstrip('#').strip())}</h{level}>")
        elif stripped.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                    rows.append(cells)
                i += 1
            i -= 1
            if rows:
                head = "".join(f"<th>{_md_inline(c)}</th>" for c in rows[0])
                body = "".join("<tr>" + "".join(f"<td>{_md_inline(c)}</td>" for c in r) + "</tr>" for r in rows[1:])
                out.append(f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>")
        elif re.match(r"^([-*]|\d+\.) ", stripped):
            flush()
            items = []
            while i < len(lines) and re.match(r"^([-*]|\d+\.) ", lines[i].strip()):
                items.append(re.sub(r"^([-*]|\d+\.) ", "", lines[i].strip()))
                i += 1
            i -= 1
            out.append("<ul>" + "".join(f"<li>{_md_inline(t)}</li>" for t in items) + "</ul>")
        elif not stripped:
            flush()
        else:
            para.append(stripped)
        i += 1
    flush()
    return "\n".join(out)


_STATUS_LABEL = {"pending": "대기", "running": "실행 중", "in_progress": "진행 중(이어서 실행)", "done": "완료",
                 "failed": "실패", "cancelled": "취소", "invalid": "정의 오류"}

_HOLM_FAMILY_20261019 = (
    "stagger-sso-combine-v1", "sleeve-local-execution-v1", "momentum-rebound-switch-v1",
    "sso-contrib-confirm-v1", "stock-residual-momentum-v1", "earnings-confirm-momentum-v1",
)


def _research_interpretation(cfg: Config) -> dict[str, str]:
    """원 보고서를 수정하지 않고 결과 카드에 붙이는 사후 해석. 판정 자체는 유지한다."""
    notes = {
        "core-universe-expansion-v1": "추가 자산이 실제 비중에 들어가지 않은 무효 비교입니다. v2가 이 구현 오류를 확인했습니다. 원래 FAIL을 효과 부재의 증거로 쓰지 마세요.",
        "sat-sizing-v1": "당시 역변동성 비중 상한 계산에 오류가 확인됐습니다. 40% 제한을 넘은 실행의 성과는 수정 회계와 함께 재검증해야 합니다.",
        "contrib-reval-champion-v1": "원 보고서의 검정력 부족 분류는 연 IR이 아닌 중앙 IRR 차이를 넣었습니다. FAIL/PASS 경제 관문은 별도로 보고, 검정력 분류는 근거 부족으로 취급합니다.",
        "spy-champion-v1": "PASS_FORWARD_CANDIDATE는 현 챔피언 대비 경제 관문입니다. SPY 초과를 뜻하지 않으며 원 보고서의 SPY 우위 조건은 별도입니다.",
    }
    values = []
    for job_id in _HOLM_FAMILY_20261019:
        path = cfg.repo_root / "research" / "results" / job_id / "results.json"
        if not path.is_file():
            return notes
        try:
            result = json.loads(path.read_text(encoding="utf-8"))
            p = (result.get("statistical_support") or {}).get("one_sided_p", 1.0)
            p = float(p)
            if not 0.0 <= p <= 1.0:
                return notes
            values.append((job_id, p))
        except (OSError, ValueError, TypeError):
            return notes
    ordered = sorted(values, key=lambda item: item[1])
    adjusted = {}
    running = 0.0
    for rank, (job_id, p) in enumerate(ordered):
        running = max(running, min(1.0, p * (len(ordered) - rank)))
        adjusted[job_id] = running
    for job_id, raw in values:
        notes[job_id] = (f"6개 사전 등록 가족의 Holm 보정 p={adjusted[job_id]:.3f} "
                         f"(개별 p={raw:.3f}; 기준 0.05). 검정은 SPY 대비 일별 TWR 평균 차이이며 세후 IRR 검정이 아닙니다. "
                         "기존 경제·전진 후보 판정은 유지됩니다.")
    return notes

_INDEX_STYLE = """<style>
:root{--bg:#f7f7f5;--fg:#1d1d1b;--muted:#6b6b66;--card:#fff;--line:#e3e2dc;--ok:#1f7a3a;--bad:#b3261e;--run:#8a5a00}
@media (prefers-color-scheme: dark){:root{--bg:#161615;--fg:#ecebe6;--muted:#a3a29b;--card:#20201e;--line:#34332f;--ok:#6fcf8a;--bad:#f28b82;--run:#f2c46d}}
body{margin:0;padding:16px;background:var(--bg);color:var(--fg);font:15px/1.55 -apple-system,system-ui,sans-serif;max-width:900px}
a{color:inherit}.muted{color:var(--muted)}.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px;margin:12px 0}
.st{font-weight:600}.st.done{color:var(--ok)}.st.failed,.st.invalid{color:var(--bad)}.st.running,.st.in_progress{color:var(--run)}
pre{white-space:pre-wrap;overflow-x:auto;background:var(--bg);padding:8px;border-radius:6px;font-size:13px}
table{border-collapse:collapse;display:block;overflow-x:auto}td,th{border:1px solid var(--line);padding:4px 8px;text-align:left}
summary{cursor:pointer;font-weight:600}
</style>"""


def write_index(cfg: Config, state: dict, jobs: Optional[dict[str, JobDef]] = None) -> Path:
    """관제 센터 '검증 연구 결과' 카드가 보여 줄 index.html 을 다시 만든다."""
    interpretations = _research_interpretation(cfg)
    parts = []
    entries = sorted(state.get("jobs", {}).items(), key=lambda kv: (kv[1].get("status") != "running",
                                                                     kv[1].get("priority") or 0, kv[0]))
    for job_id, entry in entries:
        status = entry.get("status", "?")
        meta = [f"시도(실패) {entry.get('failures', 0)}", f"실행 {entry.get('runs', 0)}회"]
        if entry.get("last_finished_at"):
            meta.append(f"마지막 종료 {entry['last_finished_at']}")
        if entry.get("last_duration_seconds") is not None:
            meta.append(f"소요 {int(entry['last_duration_seconds'])}초")
        if entry.get("peak_rss_mb"):
            meta.append(f"최대 메모리 {int(round(entry['peak_rss_mb'])):,}MB")
        if entry.get("solo_retry"):
            meta.append("단독 재시도 모드")
        body = [f'<h2>{html.escape(entry.get("title") or job_id)}</h2>',
                f'<p><span class="st {html.escape(status)}">{html.escape(_STATUS_LABEL.get(status, status))}</span>'
                f' · <span class="muted">{html.escape(job_id)} · {html.escape(" · ".join(meta))}</span></p>']
        if entry.get("last_reason"):
            body.append(f'<p class="muted">{html.escape(redact(entry["last_reason"]))}</p>')
        if entry.get("summary"):
            body.append(f"<pre>{html.escape(entry['summary'])}</pre>")
        if job_id in interpretations:
            body.append(f'<p class="muted"><strong>2026-10-21 결과 해석:</strong> '
                        f'{html.escape(interpretations[job_id])}</p>')
        publish = entry.get("publish") or {}
        if publish.get("status"):
            body.append(f'<p class="muted">저장소 반영: {html.escape(publish["status"])} {html.escape(publish.get("detail") or "")}</p>')
        report = cfg.results_dir / job_id / "REPORT.md"
        if status == "done" and report.is_file():
            with contextlib.suppress(OSError):
                text = report.read_text(encoding="utf-8", errors="replace")[:REPORT_RENDER_MAX_CHARS]
                body.append(f"<details open><summary>REPORT.md</summary>{markdown_to_html(redact(text))}</details>")
        if status in ("failed", "in_progress") and entry.get("log_tail"):
            body.append(f"<details><summary>로그 끝부분</summary><pre>{html.escape(entry['log_tail'][-1500:])}</pre></details>")
        parts.append('<div class="card">' + "".join(body) + "</div>")
    runner = state.get("runner", {})
    windows = ", ".join(f"{s.strftime('%H:%M')}~{e.strftime('%H:%M')}" for s, e in RUN_WINDOWS)
    page = (
        '<!doctype html><html lang="ko"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"><title>검증 연구 결과</title>'
        f'{_INDEX_STYLE}</head><body><p><a href="/">&larr; 관제 센터로</a></p><h1>검증 연구 결과</h1>'
        f'<p class="muted">실행 창(KST) {windows}, 10분마다 빈 슬롯에 한 작업씩(동시 최대 {int(runner.get("max_parallel") or max_parallel())}개). 마지막 확인 {html.escape(str(runner.get("last_tick_at") or "-"))}'
        f' — {html.escape(str(runner.get("last_tick_result") or "-"))}</p>'
        + ("".join(parts) or "<p>등록된 작업이 없습니다(research/jobs/&lt;id&gt;/job.json).</p>")
        + '<p class="muted">재시도·취소: python scripts/research_jobs_admin.py list / retry &lt;id&gt; / cancel &lt;id&gt;</p>'
        "</body></html>"
    )
    cfg.results_dir.mkdir(parents=True, exist_ok=True)
    target = cfg.results_dir / "index.html"
    tmp = target.with_suffix(".html.tmp")
    tmp.write_text(page, encoding="utf-8")
    tmp.replace(target)
    return target


# ---------------------------------------------------------------------------
# 저장소 반영 (작업트리를 건드리지 않는 git 배관 — deploy/codex_telegram/runner.py push_progress_entry 와 같은 원리)
# ---------------------------------------------------------------------------
def collect_publishable(cfg: Config, job: JobDef, result_dir: Path) -> tuple[dict[str, bytes], list[str]]:
    """저장소에 올릴 작은 텍스트 파일 {저장소 경로: 내용}과 건너뛴 이유 목록."""
    files: dict[str, bytes] = {}
    skipped: list[str] = []
    total = 0
    for rel in job.outputs:
        path = result_dir / rel
        if not rel.lower().endswith(PUBLISH_EXTENSIONS):
            skipped.append(f"{rel}(텍스트 아님)")
            continue
        try:
            data = path.read_bytes()
        except OSError:
            skipped.append(f"{rel}(읽기 실패)")
            continue
        if len(data) > PUBLISH_MAX_FILE_BYTES or total + len(data) > PUBLISH_MAX_TOTAL_BYTES:
            skipped.append(f"{rel}(크기 상한 초과)")
            continue
        text = data.decode("utf-8", "replace")
        if looks_secret(text):
            skipped.append(f"{rel}(비밀처럼 보이는 내용)")
            continue
        files[f"{cfg.publish_prefix}/{job.id}/{rel}"] = data
        total += len(data)
    return files, skipped


def _git(root: Path, *args: str, env: Optional[dict] = None, input_bytes: Optional[bytes] = None,
         timeout: int = 120) -> subprocess.CompletedProcess:
    full_env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", **(env or {})}
    return subprocess.run(["git", "-C", str(root), *args], input=input_bytes, capture_output=True,
                          env=full_env, timeout=timeout)


def _err(proc: subprocess.CompletedProcess) -> str:
    text = (proc.stderr or b"").decode("utf-8", "replace") + (proc.stdout or b"").decode("utf-8", "replace")
    return redact(text.strip())


def publish_files(repo_root: Path, files: dict[str, bytes], message: str, *, remote: str = "origin",
                  branch: str = "main", attempts: int = 3, index_dir: Optional[Path] = None) -> dict:
    """origin/<branch> 위에 files 만 바꾼 커밋 하나를 만들어 push 한다. 작업트리·HEAD·기본 인덱스는 건드리지 않는다.

    반환: {"status": "pushed"|"no-credentials"|"failed"|"skipped", "detail": str, "sha": str|None}
    non-fast-forward(그 사이 누가 push)면 다시 fetch 해서 attempts 번까지 재시도한다.
    """
    if not files:
        return {"status": "skipped", "detail": "올릴 파일 없음", "sha": None}
    repo_root = Path(repo_root)
    index_dir = Path(index_dir or tempfile.gettempdir())
    index_dir.mkdir(parents=True, exist_ok=True)
    last = ""
    for _attempt in range(attempts):
        fetch = _git(repo_root, "fetch", "--quiet", remote, f"+refs/heads/{branch}:refs/remotes/{remote}/{branch}", timeout=180)
        if fetch.returncode != 0:
            last = _err(fetch)
            if _NO_CREDENTIALS.search(last):
                return {"status": "no-credentials", "detail": last.splitlines()[-1][:200] if last else "", "sha": None}
            continue
        base_proc = _git(repo_root, "rev-parse", f"refs/remotes/{remote}/{branch}")
        base = base_proc.stdout.decode().strip()
        if base_proc.returncode != 0 or not base:
            return {"status": "failed", "detail": f"{remote}/{branch} 를 찾지 못함", "sha": None}
        index = index_dir / f"research-publish-index-{os.getpid()}-{os.urandom(4).hex()}"  # 슬롯이 겹쳐도 인덱스 파일을 나눠 쓰지 않게
        env = {"GIT_INDEX_FILE": str(index)}
        try:
            if _git(repo_root, "read-tree", base, env=env).returncode != 0:
                return {"status": "failed", "detail": "트리 준비 실패", "sha": None}
            for path, data in sorted(files.items()):
                blob = _git(repo_root, "hash-object", "-w", "--stdin", input_bytes=data)
                if blob.returncode != 0:
                    return {"status": "failed", "detail": "blob 기록 실패", "sha": None}
                upd = _git(repo_root, "update-index", "--add", "--cacheinfo", f"100644,{blob.stdout.decode().strip()},{path}", env=env)
                if upd.returncode != 0:
                    return {"status": "failed", "detail": f"인덱스 갱신 실패: {path}", "sha": None}
            tree = _git(repo_root, "write-tree", env=env)
        finally:
            with contextlib.suppress(OSError):
                index.unlink()
        if tree.returncode != 0:
            return {"status": "failed", "detail": "트리 작성 실패", "sha": None}
        tree_sha = tree.stdout.decode().strip()
        base_tree = _git(repo_root, "rev-parse", f"{base}^{{tree}}").stdout.decode().strip()
        if tree_sha == base_tree:
            return {"status": "skipped", "detail": "origin 에 이미 같은 내용", "sha": base}
        commit = _git(repo_root, "-c", "user.name=quant-research-runner", "-c", "user.email=quant-research-runner@localhost",
                      "-c", "commit.gpgsign=false", "commit-tree", tree_sha, "-p", base, "-m", message)
        if commit.returncode != 0:
            return {"status": "failed", "detail": "커밋 작성 실패", "sha": None}
        new_sha = commit.stdout.decode().strip()
        push = _git(repo_root, "push", "--quiet", remote, f"{new_sha}:refs/heads/{branch}", timeout=180)
        if push.returncode == 0:
            return {"status": "pushed", "detail": f"{base[:7]}..{new_sha[:7]}", "sha": new_sha}
        last = _err(push)
        if _NO_CREDENTIALS.search(last):
            return {"status": "no-credentials", "detail": last.splitlines()[-1][:200] if last else "", "sha": None}
        if not _NON_FAST_FORWARD.search(last):
            break
    tail = last.splitlines()[-1][:200] if last else "알 수 없는 오류"
    return {"status": "failed", "detail": tail, "sha": None}


def default_publisher(cfg: Config) -> Callable[[dict[str, bytes], str], dict]:
    def _publish(files: dict[str, bytes], message: str) -> dict:
        if os.getenv("RESEARCH_JOBS_PUBLISH", "1") == "0":
            return {"status": "skipped", "detail": "RESEARCH_JOBS_PUBLISH=0", "sha": None}
        if os.getenv("PYTEST_CURRENT_TEST"):
            return {"status": "skipped", "detail": "테스트 중에는 실제 origin 에 올리지 않음", "sha": None}
        return publish_files(cfg.repo_root, files, message, index_dir=cfg.state_dir)
    return _publish


# ---------------------------------------------------------------------------
# 한 회차
# ---------------------------------------------------------------------------
_PUBLISH_NOTE = {
    "pushed": "저장소 {prefix}/{id}/ 에 반영됨",
    "no-credentials": "VM 에 push 권한이 없어 저장소 반영은 건너뜀(VM 과 관제 센터에만 있음)",
    "skipped": "저장소 반영 없음({detail})",
    "failed": "저장소 반영 실패: {detail}",
    "queued": "저장소 반영은 다른 연구가 끝난 뒤 함께(한 번의 커밋으로 모아 push — 재배포가 도는 연구를 끊지 않게)",
}


def _finish_message(cfg: Config, job: JobDef, summary: str, publish: dict, peak_mb: Optional[float] = None) -> str:
    lines = [f"[검증 연구 결과] {job.title} — 완료"]
    if summary:
        lines.append(summary)
    lines.append("결과: 관제 센터 '검증 연구 결과' 카드")
    note = _PUBLISH_NOTE.get(publish.get("status"), "저장소 반영: {detail}")
    lines.append(note.format(prefix=cfg.publish_prefix, id=job.id, detail=publish.get("detail") or ""))
    if peak_mb:
        lines.append(f"최대 메모리 {int(round(peak_mb)):,}MB")
    return redact("\n".join(lines))[:3500]


_STOP_TEXT = {"budget": "시간 예산 초과", "cancel": "사용자 취소", "job_memory": "작업 메모리 상한 초과",
              "job_disk": "작업 디스크 상한 초과", "system_memory": "VM 여유 메모리 부족으로 양보",
              "system_disk": "VM 여유 디스크 부족으로 양보"}


def _record_peak(entry: dict, outcome: "RunOutcome", now: datetime) -> None:
    """이번 실행의 최대 RSS 를 기록한다: 전체 최대(peak_rss_mb·peak_rss_at), 이번 값(last_peak_rss_mb), 최근 5회 이력."""
    peak = outcome.peak_rss_mb
    if peak is None:
        return
    entry["last_peak_rss_mb"] = round(peak, 1)
    if peak > float(entry.get("peak_rss_mb") or 0):
        entry["peak_rss_mb"] = round(peak, 1)
        entry["peak_rss_at"] = _now_iso(now)
    history = list(entry.get("peak_rss_history") or [])
    history.append({"run": entry.get("runs"), "peak_rss_mb": round(peak, 1), "exit": outcome.exit_code,
                    "seconds": round(outcome.duration, 1)})
    entry["peak_rss_history"] = history[-PEAK_HISTORY:]


def _first_error_line(log_tail: str) -> str:
    lines = [l.strip() for l in (log_tail or "").splitlines() if l.strip()]
    return lines[-1][:160] if lines else ""


def apply_outcome(cfg: Config, job: JobDef, entry: dict, outcome: RunOutcome, budget_shortened: bool,
                  notify: Callable[[str], object], publish: Callable[[dict[str, bytes], str], dict],
                  now: datetime, runner: dict) -> str:
    """실행 결과를 상태에 반영하고 알림·보관·반영을 한다. 결과 한 단어(done/in_progress/failed/...)를 돌려준다."""
    entry.update(pid=None, last_finished_at=_now_iso(now), last_duration_seconds=round(outcome.duration, 1),
                 last_exit_code=outcome.exit_code, log_tail=outcome.log_tail)
    entry["runs"] = int(entry.get("runs") or 0) + 1
    code = outcome.exit_code
    _record_peak(entry, outcome, now)

    def fail(reason: str) -> str:
        entry["failures"] = int(entry.get("failures") or 0) + 1
        entry["last_reason"] = reason
        final = entry["failures"] >= job.max_attempts
        entry["status"] = "failed" if final else ("in_progress" if job.resumable else "pending")
        signature = hashlib.sha1(reason.split(":")[0].encode()).hexdigest()[:12]
        if final or entry.get("notified_signature") != signature:
            entry["notified_signature"] = signature
            head = "실패(재시도 중단)" if final else f"실패 {entry['failures']}/{job.max_attempts}회, 다음 회차에 다시 시도"
            notify(redact(f"[검증 연구 결과] {job.title} — {head}\n사유: {reason}"[:1000]))
        return "failed" if final else "retry"

    if code == 0:
        result_dir, missing = store_results(cfg, job)
        if result_dir is None:
            return fail(f"출력 누락: {', '.join(missing)}")
        summary = extract_summary(job, result_dir)
        files, skipped = collect_publishable(cfg, job, result_dir)
        stamp = now.astimezone(KST).strftime("%Y-%m-%d %H:%M KST")
        publish_started = _time.monotonic()
        try:
            result = publish(files, f"Research job results: {job.id} ({stamp})")
        except Exception as exc:  # noqa: BLE001 — 반영 실패가 결과 보관을 막으면 안 된다
            result = {"status": "failed", "detail": f"{type(exc).__name__}", "sha": None}
        publish_seconds = _time.monotonic() - publish_started  # 다른 슬롯의 반영을 기다린 시간 포함
        if skipped:
            result = {**result, "detail": (result.get("detail") or "") + f" (제외: {', '.join(skipped)})"}
        if result.get("status") == "pushed":
            # 회차 시작이 아니라 실제로 push 한 시점 기준
            finished = now + timedelta(seconds=outcome.duration + publish_seconds)
            runner["last_publish_at"] = finished.isoformat()
            runner["cooldown_until"] = (finished + timedelta(seconds=POST_PUBLISH_COOLDOWN_SECONDS)).isoformat()
        entry.update(status="done", summary=summary, publish=result, result_dir=str(result_dir),
                     last_reason=None, notified_signature=None, solo_retry=False)
        shutil.rmtree(cfg.work_dir(job.id), ignore_errors=True)
        notify(_finish_message(cfg, job, summary, result, entry.get("peak_rss_mb")))
        return "done"
    if code == 3:
        if entry["runs"] >= job.max_runs:
            return fail(f"진행 중(3) 종료가 {entry['runs']}번 — max_runs 도달")
        entry.update(status="in_progress", last_reason="체크포인트 저장 후 정상 중단 — 다음 회차에 이어서")
        return "in_progress"
    stop = outcome.stopped_by
    if stop == "cancel":
        entry.update(status="cancelled", cancel_requested=False, last_reason="사용자 취소")
        return "cancelled"
    if stop == "job_memory" and job.resumable and not entry.get("solo_retry"):
        # 첫 초과: 스크립트에 물어볼 수 없으므로 체크포인트 그대로 두고 다른 작업 없이 상한을 올려 한 번 더(실패로 세지 않음)
        entry.update(status="in_progress", solo_retry=True,
                     last_reason="메모리 상한 초과 — 같은 작업이 단독으로 다시 시도됨")
        peak = entry.get("last_peak_rss_mb")
        notify(redact(f"[검증 연구 결과] {job.title} — 메모리 상한 초과, 다른 작업 없이 단독으로 다시 시도"
                      + (f"\n최대 메모리 {int(round(peak)):,}MB" if peak else ""))[:1000])
        return "solo_retry"
    if stop in ("system_memory", "system_disk"):
        entry.update(status="in_progress" if job.resumable else "pending", last_reason=_STOP_TEXT[stop])
        return "yielded"
    if stop == "budget" and job.resumable and budget_shortened:
        if entry["runs"] >= job.max_runs:
            return fail(f"창 시간 부족으로 {entry['runs']}번 중단 — max_runs 도달")
        entry.update(status="in_progress", last_reason="실행 창이 끝나 중단(체크포인트로 이어서) — 스크립트가 시간 예산을 먼저 지키면 더 좋습니다")
        return "in_progress"
    if stop:
        return fail(_STOP_TEXT.get(stop, stop))
    tail = _first_error_line(outcome.log_tail)
    return fail(f"종료 코드 {code}" + (f": {tail}" if tail else ""))


@contextlib.contextmanager
def claim_slot(cfg: Config, slots: int):
    """빈 슬롯 하나를 잡는다(슬롯마다 비차단 파일 락). 모두 차 있으면 None 을 내준다."""
    for slot in range(slots):
        with _flock(slot_lock_path(cfg, slot), blocking=False) as got:
            if got:
                yield slot
                return
    yield None


def serialized_publisher(cfg: Config, publish: Callable[[dict[str, bytes], str], dict]) -> Callable[[dict[str, bytes], str], dict]:
    """결과 push 를 한 번에 하나로 묶는다(state_dir/publish.lock, 차단 대기). 두 슬롯이 동시에 끝나도 커밋이 서로 엇갈리지 않는다."""
    def _publish(files: dict[str, bytes], message: str) -> dict:
        with _flock(cfg.state_dir / "publish.lock"):
            return publish(files, message)
    return _publish


def _busy_other_slots(cfg: Config, state: dict, my_slot: Optional[int]) -> int:
    """지금 다른 슬롯에서 무언가(연구·새틀라이트·코어 계산)를 돌리고 있는 수."""
    count = 0
    for key, record in ((state.get("runner") or {}).get("slots") or {}).items():
        with contextlib.suppress(ValueError, TypeError):
            if int(key) != my_slot and (record or {}).get("job_id") and slot_lock_held(cfg, int(key)):
                count += 1
    return count


def _lab_enabled(cfg: Config) -> bool:
    return cfg.satellite_lab and os.environ.get("RESEARCH_SATELLITE_LAB", "1") != "0"


# ---------------------------------------------------------------------------
# 미룬 결과 반영(2026-10-10) — 결과 push 는 자동 배포 → 스케줄러 재시작 → 함께 돌던 연구 자식이 끊긴다.
# 다른 슬롯이 돌고 있을 때 끝난 작업은 보관·색인·텔레그램은 바로 하고 push 만 state.runner.publish_queue 에 미룬다.
# 다른 슬롯이 하나도 돌지 않는 회차(또는 가장 오래된 항목이 12시간을 넘은 회차)에 모아서 커밋 하나로 push 한다.
# N=1 이면 다른 슬롯이 없으니 큐를 쓰지 않는다(예전과 같다).
# ---------------------------------------------------------------------------
def _queue_item(cfg: Config, job: JobDef, files: dict[str, bytes], now: datetime) -> dict:
    prefix = f"{cfg.publish_prefix}/{job.id}/"
    rels = sorted(path[len(prefix):] for path in files if path.startswith(prefix))
    return {"job_id": job.id, "rels": rels, "queued_at": _now_iso(now)}


def _queue_files(cfg: Config, items: list[dict]) -> dict[str, bytes]:
    """큐 항목의 파일을 data/research_results/<id>/ 에서 다시 읽는다(보관본이 원본이다)."""
    files: dict[str, bytes] = {}
    for item in items:
        for rel in item.get("rels") or []:
            if not _safe_rel(rel):
                continue
            with contextlib.suppress(OSError):
                data = (cfg.results_dir / item["job_id"] / rel).read_bytes()
                if not looks_secret(data.decode("utf-8", "replace")):
                    files[f"{cfg.publish_prefix}/{item['job_id']}/{rel}"] = data
    return files


def _queue_message(ids: list[str], now: datetime) -> str:
    stamp = now.astimezone(KST).strftime("%Y-%m-%d %H:%M KST")
    return f"Research job results: {', '.join(ids)} ({stamp})"


def _flush_due(state: dict, busy: int, now: datetime) -> bool:
    queue = (state.get("runner") or {}).get("publish_queue") or []
    if not queue:
        return False
    if busy == 0:
        return True
    oldest = min((_parse_iso(i.get("queued_at")) for i in queue if _parse_iso(i.get("queued_at"))), default=None)
    return oldest is not None and (now - oldest).total_seconds() >= PUBLISH_QUEUE_MAX_AGE_SECONDS


def _apply_flush_result(cfg: Config, state: dict, items: list[dict], result: dict, now: datetime,
                        messages: list[str], set_cooldown: bool) -> None:
    """모아 push 한 결과를 상태에 반영한다(state.lock 안). 실패면 큐에 남겨 다음 회차에 다시(같은 사유는 한 번만 알림)."""
    runner = state["runner"]
    ids = [i["job_id"] for i in items]
    status = result.get("status")
    if status == "failed":
        signature = hashlib.sha1(str(result.get("detail") or "").split(":")[0].encode()).hexdigest()[:12]
        if runner.get("publish_queue_failure") != signature:
            runner["publish_queue_failure"] = signature
            messages.append(redact(f"[검증 연구 결과] 미뤄 둔 저장소 반영 실패({', '.join(ids)}): {result.get('detail') or ''}\n"
                                   "다음 회차에 다시 시도합니다.")[:1000])
        for item in items:
            entry = state["jobs"].get(item["job_id"])
            if entry is not None and (entry.get("publish") or {}).get("status") == "queued":
                entry["publish"] = {**entry["publish"], "detail": f"반영 대기(마지막 시도 실패: {result.get('detail') or ''})"[:300]}
        return
    keys = {(i["job_id"], i.get("queued_at")) for i in items}
    runner["publish_queue"] = [i for i in runner.get("publish_queue") or [] if (i.get("job_id"), i.get("queued_at")) not in keys]
    runner.pop("publish_queue_failure", None)
    for job_id in ids:
        entry = state["jobs"].get(job_id)
        if entry is not None and (entry.get("publish") or {}).get("status") == "queued":
            entry["publish"] = {**result, "detail": f"{result.get('detail') or ''} (모아서 반영)".strip()}
    if status == "pushed":
        if set_cooldown:
            runner["last_publish_at"] = now.isoformat()
            runner["cooldown_until"] = (now + timedelta(seconds=POST_PUBLISH_COOLDOWN_SECONDS)).isoformat()
        messages.append(f"[검증 연구 결과] 미뤄 둔 저장소 반영 완료: {', '.join(ids)} → {cfg.publish_prefix}/")
    elif status == "no-credentials":
        messages.append(f"[검증 연구 결과] VM 에 push 권한이 없어 미뤄 둔 저장소 반영을 건너뜀: {', '.join(ids)}")


def flush_publish_queue(cfg: Config, publish: Callable[[dict[str, bytes], str], dict], now: datetime,
                        notify: Callable[[str], object]) -> Optional[dict]:
    """큐 전체를 커밋 하나로 push 한다. 큐가 비어 있으면 None."""
    items = list((load_state(cfg)["runner"].get("publish_queue") or []))
    if not items:
        return None
    started = _time.monotonic()
    ids = list(dict.fromkeys(i["job_id"] for i in items))
    try:
        result = publish(_queue_files(cfg, items), _queue_message(ids, now))
    except Exception as exc:  # noqa: BLE001
        result = {"status": "failed", "detail": type(exc).__name__, "sha": None}
    finished = now + timedelta(seconds=_time.monotonic() - started)
    messages: list[str] = []
    with edit_state(cfg) as state:
        _apply_flush_result(cfg, state, items, result, finished, messages, set_cooldown=True)
    for message in messages:
        notify(message)
    return result


def run_tick(now: Optional[datetime] = None, *, notify: Optional[Callable[[str], object]] = None,
             publish: Optional[Callable[[dict[str, bytes], str], dict]] = None, cfg: Optional[Config] = None,
             headroom: Optional[Callable[[], bool]] = None, poll_interval: float = 5.0,
             ignore_window: bool = False, slots: Optional[int] = None) -> dict:
    """한 회차: 창 확인 → 빈 슬롯 하나 잡기 → 자원 확인 → 대기 작업 하나 실행 → 결과 처리. 결과 요약 dict 를 돌려준다.

    슬롯 수 N(max_parallel, 기본 3)만큼 회차가 겹쳐 돌 수 있다(스케줄러 max_instances=N). 작업 고르기와 running 표시는
    state.lock 안에서 한 번에 하므로 두 슬롯이 같은 작업을 잡지 않는다. N=1 이면 예전과 같다(runner.lock 하나).
    """
    cfg = cfg or Config()
    now = now or datetime.now(timezone.utc)
    notify = notify or (lambda text: None)
    publish = serialized_publisher(cfg, publish or default_publisher(cfg))
    if headroom is None:
        from core.resource_guard import has_headroom as headroom
    window_end = window_end_for(now)
    if window_end is None and ignore_window:
        window_end = now + timedelta(seconds=longest_window_seconds())
    if window_end is None:
        return {"action": "skipped", "reason": "실행 창 밖"}
    n = max_parallel() if slots is None else max(1, min(MAX_PARALLEL_CAP, int(slots)))

    with claim_slot(cfg, n) as slot:
        if slot is None:
            return {"action": "skipped", "reason": "다른 작업이 실행 중" if n == 1 else f"슬롯 {n}개가 모두 실행 중"}
        token = os.urandom(8).hex()
        jobs, invalid = load_job_definitions(cfg)
        with edit_state(cfg) as state:
            runner = state["runner"]
            runner.setdefault("slots", {})[str(slot)] = {"token": token, "job_id": None, "since": _now_iso(),
                                                          "runner_pid": os.getpid()}
            invalid_notes = sync_definitions(cfg, state, jobs, invalid)
            recovered = recover_stale(state, jobs, live_run_checker(cfg, state, slot))
            runner["last_tick_at"] = _now_iso(now)
            runner["max_parallel"] = n
            cooldown = runner.get("cooldown_until")
            flush_now = _flush_due(state, _busy_other_slots(cfg, state, slot), now)
        for job_id, reason in invalid_notes:
            notify(redact(f"[검증 연구 결과] 작업 정의 오류: {job_id}\n사유: {reason}\n(docs/RESEARCH_JOBS.md 계약 참고)")[:1000])
        if flush_now:  # 다른 슬롯이 모두 쉬는 회차(또는 12시간 안전판) — 미룬 반영을 커밋 하나로
            flush_publish_queue(cfg, publish, now, notify)
            cooldown = load_state(cfg)["runner"].get("cooldown_until")

        def _finish_tick(result: dict) -> dict:
            with edit_state(cfg) as st:
                text = result.get("reason") or result.get("action")
                st["runner"]["last_tick_result"] = text if n == 1 else f"슬롯 {slot}: {text}"
                record = st["runner"].setdefault("slots", {}).get(str(slot))
                if record and record.get("token") == token:
                    record.update(job_id=None, until=_now_iso())
                write_index(cfg, st, jobs)
            result["recovered"] = recovered
            result["slot"] = slot
            return result

        if cooldown:
            with contextlib.suppress(ValueError):
                if datetime.fromisoformat(cooldown) > now:
                    return _finish_tick({"action": "skipped", "reason": "결과 반영 직후 재배포 대기"})
        state = load_state(cfg)
        job, budget, shortened = pick_job(state, jobs, now, window_end, is_live=live_run_checker(cfg, state, slot),
                                          solo_allowed=_busy_other_slots(cfg, state, slot) == 0)
        lab_due = job is not None and _lab_enabled(cfg) and _satellite_lab_due(state, now)
        if lab_due:
            # 긴 사전 등록 연구가 창을 계속 차지해도 새틀라이트 R&D 가 하루 한 번은 돈다(다른 슬롯이 이미 돌리고 있으면 연구로)
            res = _satellite_lab_turn(cfg, now, window_end, notify, headroom, poll_interval, slot=slot, token=token, slots=n)
            if res is not None:
                return _finish_tick(res)
        if job is None:
            if _lab_enabled(cfg):
                res = _satellite_lab_turn(cfg, now, window_end, notify, headroom, poll_interval, slot=slot, token=token, slots=n)
                if res is None:
                    res = {"action": "idle", "reason": "새틀라이트 R&D 는 다른 슬롯에서 실행 중"}
                elif res.get("action") == "idle":
                    res = _core_lab_turn(cfg, now, window_end, notify, headroom, poll_interval, slot=slot, token=token,
                                         slots=n) or res
                return _finish_tick(res)
            return _finish_tick({"action": "idle", "reason": "실행할 작업 없음"})
        if not headroom():
            return _finish_tick({"action": "skipped", "reason": "VM 여유 없음(부하·메모리)"})
        free = free_disk_mb(cfg.state_dir)
        if free is not None and free < MIN_FREE_DISK_MB:
            return _finish_tick({"action": "skipped", "reason": f"여유 디스크 부족({int(free)}MB)"})

        memory_note = ""
        with edit_state(cfg) as state:  # 고르기 + running 표시를 한 락 안에서(두 슬롯이 같은 작업을 잡지 않게)
            job, budget, shortened = pick_job(state, jobs, now, window_end, is_live=live_run_checker(cfg, state, slot),
                                              solo_allowed=_busy_other_slots(cfg, state, slot) == 0)
            solo = False
            if job is not None:
                solo = bool(state["jobs"][job.id].get("solo_retry"))
                ok, memory_note = start_memory_ok(job, _system_available_mb(), _system_total_mb(),
                                                  _busy_other_slots(cfg, state, slot), n)
                if ok:
                    entry = state["jobs"][job.id]
                    if not job.resumable:
                        shutil.rmtree(cfg.work_dir(job.id), ignore_errors=True)  # 재개 불가 작업은 매번 새로
                    entry.update(status="running", last_started_at=_now_iso(now), pid=os.getpid(), cancel_requested=False,
                                 slot=slot, run_token=token, child_pid=None, child_start=None)
                    state["runner"]["slots"][str(slot)]["job_id"] = job.id
        if job is None:
            return _finish_tick({"action": "idle", "reason": "대기 작업을 다른 슬롯이 모두 가져감"})
        if memory_note:
            return _finish_tick({"action": "skipped", "reason": memory_note})

        def _cancel_requested() -> bool:
            return bool(load_state(cfg)["jobs"].get(job.id, {}).get("cancel_requested"))

        def _record_child(proc: subprocess.Popen) -> None:
            with edit_state(cfg) as st:
                entry = st["jobs"].get(job.id) or {}
                if entry.get("run_token") == token:
                    entry.update(child_pid=proc.pid, child_start=_proc_start_ticks(proc.pid))

        extra = {}
        if solo:  # 메모리 초과 뒤 단독 재시도 — 나눈 몫이 아니라 혼자 쓸 수 있는 전체(총 메모리 80%)까지 허용
            extra["memory_limit_mb"] = _effective_job_memory_limit_mb(job, slots=1)
        outcome = run_child(cfg, job, budget, poll_interval=poll_interval, cancel_check=_cancel_requested,
                            on_start=_record_child, guard_key=f"slot-{slot}", **extra)
        with edit_state(cfg) as state:
            entry = state["jobs"].get(job.id) or {}
            if entry.get("run_token") == token:
                entry.update(child_pid=None, child_start=None)  # 자식은 끝났고 슬롯이 결과를 처리하는 중
            snapshot = json.loads(json.dumps(entry, default=str))
            defer = _busy_other_slots(cfg, state, slot) > 0  # 다른 슬롯이 돌고 있으면 push 를 미룬다
            queued = list(state["runner"].get("publish_queue") or [])
        # 결과 보관·저장소 반영(수 분 걸릴 수 있음)은 state.lock 밖에서 사본에 하고, 끝나면 락 안에서 한 번에 합친다 —
        # 그동안 다른 슬롯의 상태 기록·취소 확인이 막히지 않게. 알림은 합친 뒤에 보낸다.
        messages: list[str] = []
        runner_update: dict = {}
        enqueue: list[dict] = []
        flushed: list[dict] = []

        def _job_publish(files: dict[str, bytes], message: str) -> dict:
            if defer:
                enqueue.append(_queue_item(cfg, job, files, now))
                return {"status": "queued", "detail": "다른 연구가 끝난 뒤 함께", "sha": None}
            if queued:  # 혼자 남았으면 미뤄 둔 결과까지 커밋 하나로
                ids = list(dict.fromkeys([i["job_id"] for i in queued] + [job.id]))
                result = publish({**_queue_files(cfg, queued), **files}, _queue_message(ids, now))
                flushed.append(result)
                if result.get("status") == "failed":  # 모은 push 가 실패하면 이 작업도 큐에 넣어 다음 회차에 함께 다시
                    enqueue.append(_queue_item(cfg, job, files, now))
                    return {"status": "queued", "detail": f"반영 실패 — 다음 회차에 다시: {result.get('detail') or ''}"[:300],
                            "sha": None}
                return result
            return publish(files, message)

        result = apply_outcome(cfg, job, snapshot, outcome, shortened, messages.append, _job_publish, now, runner_update)
        with edit_state(cfg) as state:
            current = state["jobs"].get(job.id)
            if current is not None and current.get("run_token") == token:
                snapshot.update(slot=None, run_token=None, child_pid=None, child_start=None, pid=None)
                state["jobs"][job.id] = snapshot
            if enqueue:
                state["runner"].setdefault("publish_queue", []).extend(enqueue)
            if flushed:
                _apply_flush_result(cfg, state, queued, flushed[0], now, messages, set_cooldown=False)
            for key, value in runner_update.items():
                if key in ("cooldown_until", "last_publish_at"):
                    old = _parse_iso(state["runner"].get(key))
                    if old is None or (_parse_iso(value) or old) > old:
                        state["runner"][key] = value
                else:
                    state["runner"][key] = value
        for message in messages:
            notify(message)
        return _finish_tick({"action": "ran", "job_id": job.id, "result": result, "exit_code": outcome.exit_code,
                             "budget": budget, "duration": round(outcome.duration, 1)})


# ---------------------------------------------------------------------------
# 새틀라이트 R&D 센터 (2026-10-02) — 사전 등록 연구가 하나도 대기하지 않는 창에서만 돈다
# ---------------------------------------------------------------------------
SATELLITE_LAB_JOB = JobDef(
    id="satellite-lab", title="새틀라이트 R&D 센터 심판", entrypoint="scripts/satellite_lab_worker.py", args=(),
    timeout_seconds=3 * 3600, max_attempts=3, resumable=True, outputs=("status.json",), summary_from=None,
    priority=1000, max_memory_mb=DEFAULT_MAX_MEMORY_MB, max_disk_mb=1024,
)
SATELLITE_LAB_BULK_NOTICE = 3  # 새 판정이 이보다 많으면 한 통으로 묶는다


def _satellite_lab_due(state: dict, now: datetime) -> bool:
    """대기 연구가 있어도 새틀라이트 R&D 차례를 줄 때인가: 마지막 시작이 SATELLITE_LAB_MIN_GAP_HOURS 보다 오래됐고 할 일이 있다."""
    last = (state.get("satellite_lab") or {}).get("last_started_at")
    if last:
        with contextlib.suppress(ValueError):
            if now - datetime.fromisoformat(last) < timedelta(hours=SATELLITE_LAB_MIN_GAP_HOURS):
                return False
    try:
        from core import satellite_lab as sl

        return sl.has_work()
    except Exception:  # noqa: BLE001
        return False


def _satellite_lab_turn(cfg: Config, now: datetime, window_end: datetime, notify: Callable[[str], object],
                        headroom: Callable[[], bool], poll_interval: float, *, slot: Optional[int] = None,
                        token: Optional[str] = None, slots: int = 1) -> Optional[dict]:
    """빈 창 한 회차: 심판할 후보가 있으면 계산기(scripts/satellite_lab_worker.py)를 같은 보호 장치로 돌린다.

    사전 등록 연구(research/jobs)가 언제나 먼저다 — 이 함수는 시작할 대기 연구가 없을 때(또는 20시간 공정 차례에)만 불린다.
    계산기는 결과를 data/satellite_lab/registry.json 에 직접 쓰고, 여기서는 새 판정을 텔레그램으로 알린다.
    동시 실행에서도 새틀라이트 차례는 한 번에 하나(satellite-lab.lock) — 다른 슬롯이 돌리고 있으면 None.
    """
    with _flock(cfg.state_dir / "satellite-lab.lock", blocking=False) as got:
        if not got:
            return None
        return _satellite_lab_turn_locked(cfg, now, window_end, notify, headroom, poll_interval, slot, token, slots)


def _satellite_lab_turn_locked(cfg: Config, now: datetime, window_end: datetime, notify: Callable[[str], object],
                               headroom: Callable[[], bool], poll_interval: float, slot: Optional[int],
                               token: Optional[str], slots: int) -> dict:
    from core import satellite_lab as sl

    job = SATELLITE_LAB_JOB
    try:
        if not sl.has_work():
            return {"action": "idle", "reason": "실행할 작업 없음(새틀라이트 R&D 대기 없음)"}
    except Exception as exc:  # noqa: BLE001 - 연구실 등록부 문제로 실행기 전체가 죽지 않게
        return {"action": "idle", "reason": f"새틀라이트 R&D 상태 확인 실패: {type(exc).__name__}"}
    budget, _ = budget_for(job, now, window_end)
    if budget < MIN_BUDGET_SECONDS:
        return {"action": "idle", "reason": "새틀라이트 R&D: 창에 남은 시간 부족"}
    if not headroom():
        return {"action": "skipped", "reason": "VM 여유 없음(부하·메모리)"}
    free = free_disk_mb(cfg.state_dir)
    if free is not None and free < MIN_FREE_DISK_MB:
        return {"action": "skipped", "reason": f"여유 디스크 부족({int(free)}MB)"}
    with edit_state(cfg) as state:
        busy = _busy_other_slots(cfg, state, slot)  # 혼자 돌 때는 예전처럼 따로 막지 않는다(실행 중 감시가 양보시킨다)
        ok, memory_note = start_memory_ok(job, _system_available_mb(), _system_total_mb(), busy, slots) if busy else (True, "")
        if ok and solo_running(state, live_run_checker(cfg, state, slot)):
            ok, memory_note = False, "메모리 초과 연구가 단독 재시도 중"
        if ok:
            state.setdefault("satellite_lab", {})["last_started_at"] = _now_iso(now)
            record = state["runner"].setdefault("slots", {}).get(str(slot))
            if record and record.get("token") == token:
                record["job_id"] = job.id
    if not ok:
        return {"action": "skipped", "reason": memory_note}
    outcome = run_child(cfg, job, budget, poll_interval=poll_interval,
                        guard_key=f"slot-{slot}" if slot is not None else None)
    ok = outcome.exit_code in (0, 3) or (outcome.stopped_by == "budget")
    with edit_state(cfg) as state:
        lab = state.setdefault("satellite_lab", {})
        lab.update(last_finished_at=_now_iso(), exit_code=outcome.exit_code, stopped_by=outcome.stopped_by,
                   duration=round(outcome.duration, 1), log_tail=None if ok else outcome.log_tail[-800:])
        signature = None if ok else f"{outcome.exit_code}|{outcome.stopped_by}|{_first_error_line(outcome.log_tail)}"
        repeat = signature is not None and signature == lab.get("failure_signature")
        lab["failure_signature"] = signature
    if not ok and not repeat:
        tail = _first_error_line(outcome.log_tail)
        notify(redact(f"[새틀라이트 R&D] 계산기 실패 (종료 코드 {outcome.exit_code}, {outcome.stopped_by or '-'})"
                      + (f"\n{tail}" if tail else ""))[:1000])
    _notify_satellite_verdicts(notify)
    return {"action": "ran", "job_id": job.id, "result": "ok" if ok else "failed", "exit_code": outcome.exit_code,
            "budget": budget, "duration": round(outcome.duration, 1)}


CORE_LAB_JOB = JobDef(
    id="core-lab", title="코어 분기 연구 심판", entrypoint="scripts/core_lab_worker.py", args=(),
    timeout_seconds=3600, max_attempts=3, resumable=True, outputs=("status.json",), summary_from=None,
    priority=1001, max_memory_mb=DEFAULT_MAX_MEMORY_MB, max_disk_mb=512,
)


def _core_lab_turn(cfg: Config, now: datetime, window_end: datetime, notify: Callable[[str], object],
                   headroom: Callable[[], bool], poll_interval: float, *, slot: Optional[int] = None,
                   token: Optional[str] = None, slots: int = 1) -> Optional[dict]:
    """새틀라이트 R&D 도 할 일이 없을 때 코어 분기 연구 대기열을 판정한다(주제가 꺼져 있거나 다른 슬롯이 돌리는 중이면 None)."""
    with _flock(cfg.state_dir / "core-lab.lock", blocking=False) as got:
        if not got:
            return None
        return _core_lab_turn_locked(cfg, now, window_end, notify, headroom, poll_interval, slot, token, slots)


def _core_lab_turn_locked(cfg: Config, now: datetime, window_end: datetime, notify: Callable[[str], object],
                          headroom: Callable[[], bool], poll_interval: float, slot: Optional[int],
                          token: Optional[str], slots: int) -> Optional[dict]:
    from core import core_rnd

    try:
        if not core_rnd.has_work():
            return None
    except Exception:  # noqa: BLE001
        return None
    budget, _ = budget_for(CORE_LAB_JOB, now, window_end)
    if budget < MIN_BUDGET_SECONDS or not headroom():
        return None
    with edit_state(cfg) as state:
        busy = _busy_other_slots(cfg, state, slot)  # 혼자 돌 때는 예전처럼 따로 막지 않는다(실행 중 감시가 양보시킨다)
        ok, _note = start_memory_ok(CORE_LAB_JOB, _system_available_mb(), _system_total_mb(), busy, slots) if busy else (True, "")
        if ok and solo_running(state, live_run_checker(cfg, state, slot)):
            ok = False
        record = state["runner"].setdefault("slots", {}).get(str(slot))
        if ok and record and record.get("token") == token:
            record["job_id"] = CORE_LAB_JOB.id
    if not ok:
        return None
    outcome = run_child(cfg, CORE_LAB_JOB, budget, poll_interval=poll_interval,
                        guard_key=f"slot-{slot}" if slot is not None else None)
    with edit_state(cfg) as state:
        state.setdefault("core_lab", {}).update(last_finished_at=_now_iso(), exit_code=outcome.exit_code,
                                                duration=round(outcome.duration, 1))
    fresh = []
    with core_rnd.edit_registry() as reg:
        for v in reg["ideas"].values():
            if v.get("status") in (core_rnd.STATUS_PASS, core_rnd.STATUS_FAIL, core_rnd.STATUS_ERROR) and not v.get("notified"):
                v["notified"] = True
                fresh.append(json.loads(json.dumps(v, default=str)))
    for v in fresh[:5]:
        notify(core_rnd.notification_text(v))
    return {"action": "ran", "job_id": CORE_LAB_JOB.id, "exit_code": outcome.exit_code, "duration": round(outcome.duration, 1)}


def _notify_satellite_verdicts(notify: Callable[[str], object], state_dir: Optional[Path] = None) -> int:
    from core import satellite_lab as sl

    fresh = []
    with sl.edit_registry(state_dir) as reg:
        for v in reg["variants"].values():
            if v.get("status") in (sl.STATUS_PASS, sl.STATUS_FAIL, sl.STATUS_ERROR) and not v.get("notified"):
                v["notified"] = True
                fresh.append(json.loads(json.dumps(v, default=str)))
    if not fresh:
        return 0
    passed = [v for v in fresh if v["status"] == sl.STATUS_PASS]
    if len(fresh) > SATELLITE_LAB_BULK_NOTICE:
        lines = [f"[새틀라이트 R&D] 새 판정 {len(fresh)}건 — 통과 {len(passed)}, 탈락·오류 {len(fresh) - len(passed)}"]
        lines += [f"· {v['id']} {v['spec'].get('title')}: {v['status']}" for v in fresh[:12]]
        lines.append("자세한 사유는 관제 센터 '새틀라이트 R&D 센터'에서 봅니다. 통과해도 챔피언에 자동 반영되지 않습니다.")
        notify("\n".join(lines)[:1500])
        for v in passed:
            notify(sl.notification_text(v))
    else:
        for v in fresh:
            notify(sl.notification_text(v))
    return len(fresh)


# ---------------------------------------------------------------------------
# 관리(scripts/research_jobs_admin.py)
# ---------------------------------------------------------------------------
def list_jobs(cfg: Optional[Config] = None) -> list[dict]:
    cfg = cfg or Config()
    jobs, invalid = load_job_definitions(cfg)
    state = load_state(cfg)
    rows = []
    for job_id in sorted(set(jobs) | set(invalid) | set(state["jobs"])):
        entry = state["jobs"].get(job_id, {})
        status = entry.get("status") or ("invalid" if job_id in invalid else "pending")
        if job_id in invalid:
            status = "invalid"
        rows.append({"id": job_id, "status": status, "title": entry.get("title") or (jobs[job_id].title if job_id in jobs else job_id),
                     "priority": jobs[job_id].priority if job_id in jobs else None, "failures": entry.get("failures", 0),
                     "runs": entry.get("runs", 0), "last_finished_at": entry.get("last_finished_at"),
                     "reason": invalid.get(job_id) or entry.get("last_reason"), "defined": job_id in jobs,
                     "peak_rss_mb": entry.get("peak_rss_mb"), "peak_rss_at": entry.get("peak_rss_at"),
                     "solo_retry": bool(entry.get("solo_retry"))})
    return rows


def retry_job(job_id: str, *, fresh: bool = False, cfg: Optional[Config] = None) -> dict:
    cfg = cfg or Config()
    jobs, invalid = load_job_definitions(cfg)
    if job_id not in jobs:
        raise ValueError(invalid.get(job_id) or f"정의된 작업이 아닙니다: {job_id}")
    with edit_state(cfg) as state:
        entry = state["jobs"].get(job_id)
        if entry and entry.get("status") == "running":
            raise ValueError("실행 중인 작업은 재시도할 수 없습니다(먼저 cancel)")
        state["jobs"][job_id] = _new_entry(jobs[job_id])
        if fresh or (entry or {}).get("status") == "done":
            shutil.rmtree(cfg.work_dir(job_id), ignore_errors=True)
        write_index(cfg, state, jobs)
        return state["jobs"][job_id]


def cancel_job(job_id: str, *, cfg: Optional[Config] = None) -> str:
    cfg = cfg or Config()
    with edit_state(cfg) as state:
        entry = state["jobs"].get(job_id)
        if entry is None:
            raise ValueError(f"상태에 없는 작업입니다: {job_id}")
        if entry.get("status") == "running":
            entry["cancel_requested"] = True
            message = "취소 요청 — 실행기가 몇 초 안에 중단합니다"
        else:
            entry["status"] = "cancelled"
            message = "취소됨 — 다시 돌리려면 retry"
        write_index(cfg, state)
        return message
