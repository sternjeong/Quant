"""판단 엔진 연구의 계산 자원 — 늘 CPU 코어 1개, KST 0시~8시에는 2개까지(사용자 지시 2026-11-30).
2027-01-02 사용자 지시("vm 연구 실행기도 2core 쓰는 시간 늘려줘"): 낮(8시~24시)에도 VM 의 다른 일이 한가하면 2개 —
1분 부하 평균에서 이 작업이 쓰는 코어 수를 뺀 나머지(다른 일의 부하)가 DAY_TWO_CORE_MAX_OTHER_LOAD 보다 작을 때만.
감시 스레드가 30초마다 다시 보고, 다른 일이 바빠지면 DAY_ONE_CORE_OTHER_LOAD 넘을 때 곧바로 코어 하나로 되묶는다(오르내림 사이 여유).

2026-11-29 의 'KST 0~8시에만 계산' 규칙을 대신한다. 이제 연구 실행기의 창이면 언제든 계산하되,
  - 낮(8시~24시)에는 프로세스의 모든 스레드를 코어 하나에 묶고(sched_setaffinity) 수치 계산 스레드도 1개로 둔다.
  - 밤(0시~8시)에는 코어 2개를 허용한다. 8시가 되면 감시 스레드가 곧바로 코어 하나로 되묶는다(낮에 한가하면 위 규칙으로 2개).
  - 수치 계산 스레드 수는 numpy 를 읽기 전에 한 번만 정해지므로, 시작할 때 늘 최대(2개)로 두고 실제 코어는 묶기로 맞춘다.
실제로 2코어를 쓰는지는 실행기의 CPU 감시(전체 80% 이상이면 일시 중지)에 달려 있다 — '가능하다면'의 몫.
실행기가 넘겨 주는 마감(RESEARCH_JOB_DEADLINE_EPOCH)이 다음 걸음에 모자라면 작업이 스스로 체크포인트를 남기고
종료 코드 3(진행 중)으로 끝난다. 스모크(`--smoke`)는 마감·코어를 건드리지 않는다.
"""

from __future__ import annotations

import os
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

KST = timezone(timedelta(hours=9))
START_HOUR, END_HOUR = 0, 8                 # KST [0시, 8시) — 코어 2개까지 쓰는 시간대
DAY_CORES, NIGHT_CORES = 1, 2
DAY_TWO_CORE_MAX_OTHER_LOAD = 0.5           # 낮: 다른 일의 1분 부하가 이보다 작으면 2개(2027-01-02)
DAY_ONE_CORE_OTHER_LOAD = 0.9               # 낮에 2개로 도는 중: 다른 일의 부하가 이보다 크면 1개로(그 사이는 그대로)
MARGIN_SECONDS = 90                         # 실행기 마감 전에 이만큼 남기고 멈춘다(체크포인트 저장)
EXIT_PAUSED = 3
THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")
GOVERN_SECONDS = 30
try:
    ALL_CPUS = sorted(os.sched_getaffinity(0))  # 묶기 전에 잡아 둔다(나중에 2개로 다시 풀 때 쓴다)
except (AttributeError, OSError):
    ALL_CPUS = []


class Paused(Exception):
    """마감 때문에 멈춘다 — 끝난 걸음은 체크포인트에 있다."""


def night_end(now: float) -> Optional[float]:
    """now(epoch)가 KST 0~8시 안이면 그날 8시(epoch), 아니면 None."""
    t = datetime.fromtimestamp(now, KST)
    if not (START_HOUR <= t.hour < END_HOUR):
        return None
    return t.replace(hour=END_HOUR, minute=0, second=0, microsecond=0).timestamp()


def other_load(own_cores: int) -> Optional[float]:
    """1분 부하 평균에서 이 작업 몫(묶인 코어 수)을 뺀 다른 일의 부하. 알 수 없으면 None."""
    try:
        return max(0.0, os.getloadavg()[0] - own_cores)
    except (AttributeError, OSError):
        return None


def cores_at(now: float, other: Optional[float] = None, current: int = DAY_CORES) -> int:
    """밤(KST 0~8시)은 2개. 낮은 다른 일의 부하(other)가 작으면 2개, 크면 1개, 그 사이면 지금(current) 그대로. 모르면 1개."""
    if night_end(now) is not None:
        return NIGHT_CORES
    if other is None:
        return DAY_CORES
    if other < DAY_TWO_CORE_MAX_OTHER_LOAD:
        return NIGHT_CORES
    if other > DAY_ONE_CORE_OTHER_LOAD:
        return DAY_CORES
    return current if current in (DAY_CORES, NIGHT_CORES) else DAY_CORES


def limit_threads(n: int, env: Optional[dict] = None) -> None:
    """수치 계산 라이브러리의 스레드 수 — numpy 를 읽기 전에 불러야 듣는다."""
    env = os.environ if env is None else env
    for k in THREAD_VARS:
        env[k] = str(n)


def pin(n: int) -> list:
    """이 프로세스의 모든 스레드를 앞쪽 코어 n 개에 묶는다. 묶은 코어 목록(지원하지 않으면 빈 목록)."""
    if not ALL_CPUS:
        return []
    want = set(ALL_CPUS[:max(1, n)])
    try:
        tids = [int(t) for t in os.listdir("/proc/self/task")]
    except OSError:
        tids = [0]
    for tid in tids:
        try:
            os.sched_setaffinity(tid, want)
        except OSError:
            pass
    return sorted(want)


def govern(now=time.time, interval: float = GOVERN_SECONDS) -> threading.Thread:
    """시각에 맞춰 코어 수를 계속 맞추는 감시 스레드(데몬). 새로 생긴 스레드도 다음 주기에 묶인다."""
    def loop():
        n = DAY_CORES
        while True:
            n = cores_at(now(), other_load(n), n)
            pin(n)
            time.sleep(interval)
    th = threading.Thread(target=loop, name="desk-cores", daemon=True)
    th.start()
    return th


def setup(now: float) -> int:
    """작업 시작 때 한 번: 스레드 수·코어를 시각에 맞춘다(numpy 를 읽기 전). 허용 코어 수를 돌려준다."""
    n = cores_at(now, other_load(0))
    limit_threads(NIGHT_CORES)                # 스레드는 늘 최대 — 낮에 한가해져 2개로 풀리면 곧바로 쓴다
    pin(n)
    return n


class Clock:
    """다음 걸음을 시작해도 되는지(실행기 마감 기준). ignore=True(스모크)면 언제나 된다."""

    def __init__(self, ignore: bool = False, now=time.time, env: Optional[dict] = None):
        self.ignore, self.now = ignore, now
        env = os.environ if env is None else env
        raw = env.get("RESEARCH_JOB_DEADLINE_EPOCH", "").strip()
        self.deadline = float(raw) - MARGIN_SECONDS if raw else None

    def remaining(self) -> float:
        """지금부터 멈춰야 할 때까지 남은 초(마감이 없으면 무한)."""
        if self.ignore or self.deadline is None:
            return float("inf")
        return max(0.0, self.deadline - self.now())

    def check(self, need_seconds: float = 0.0, what: str = "") -> None:
        """남은 시간이 need_seconds 보다 적으면 Paused."""
        left = self.remaining()
        if left <= 0 or left < need_seconds:
            raise Paused(f"{what or '계산'}: 남은 시간 {left:.0f}초 < 필요 {need_seconds:.0f}초 — 다음 실행 창에서 이어서")
