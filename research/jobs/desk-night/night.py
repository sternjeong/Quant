"""판단 엔진 연구의 계산 시간대 — KST 0시~8시에만 계산한다(사용자 지시 2026-11-29).

연구 실행기는 낮에도 창을 열지만, 이 시간대 밖이거나 남은 시간이 다음 걸음에 모자라면 작업이 스스로 체크포인트를 남기고
종료 코드 3(진행 중)으로 끝난다. 실행기가 넘겨 주는 마감(RESEARCH_JOB_DEADLINE_EPOCH)도 함께 지킨다.
스모크(`--smoke`)는 시간대를 보지 않는다(세션에서 기계가 도는지 확인하는 용도).
"""

from __future__ import annotations

import os
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

KST = timezone(timedelta(hours=9))
START_HOUR, END_HOUR = 0, 8                 # KST [0시, 8시)
MARGIN_SECONDS = 90                         # 실행기 마감 전에 이만큼 남기고 멈춘다(체크포인트 저장)
EXIT_PAUSED = 3


class Paused(Exception):
    """시간대·마감 때문에 멈춘다 — 끝난 걸음은 체크포인트에 있다."""


def night_end(now: float) -> Optional[float]:
    """now(epoch)가 KST 0~8시 안이면 그날 8시(epoch), 아니면 None."""
    t = datetime.fromtimestamp(now, KST)
    if not (START_HOUR <= t.hour < END_HOUR):
        return None
    return t.replace(hour=END_HOUR, minute=0, second=0, microsecond=0).timestamp()


class Clock:
    """계산을 계속해도 되는지. ignore=True(스모크)면 언제나 된다."""

    def __init__(self, ignore: bool = False, now=time.time, env: Optional[dict] = None):
        self.ignore, self.now = ignore, now
        env = os.environ if env is None else env
        raw = env.get("RESEARCH_JOB_DEADLINE_EPOCH", "").strip()
        self.deadline = float(raw) - MARGIN_SECONDS if raw else None

    def remaining(self) -> float:
        """지금부터 멈춰야 할 때까지 남은 초(시간대 밖이면 0)."""
        if self.ignore:
            return float("inf")
        t = self.now()
        end = night_end(t)
        if end is None:
            return 0.0
        if self.deadline is not None:
            end = min(end, self.deadline)
        return max(0.0, end - t)

    def check(self, need_seconds: float = 0.0, what: str = "") -> None:
        """남은 시간이 need_seconds 보다 적으면 Paused."""
        left = self.remaining()
        if left <= 0 or left < need_seconds:
            raise Paused(f"{what or '계산'}: 남은 시간 {left:.0f}초 < 필요 {need_seconds:.0f}초 — KST 0~8시 안에서 이어서")
