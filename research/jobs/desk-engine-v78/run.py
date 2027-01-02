"""desk-engine-v78 — 판단 엔진 78판: 77판(지금 판단판) 위에서 종목 분위수 아래쪽 좁히기 세기를 2.0 으로(s_아래 = min(r ** 2, 1), 위쪽은 좁히지 않음) 한 V78, 업종은 77판 그대로, 대 1판 앙상블.
배우는 값이 없다. 낙폭·오를·시장 초과 확률은 65판 = 77판 그대로다. 권할지는 10판과 견주고, 바꿀지는 같은 실행 안에서 다시 계산한 지금 판단판(77판)과 견준다 — 표본 밖 멈춤(66판부터). 시장 층은 V78 = V10.

사전 등록(SPEC.md, research/jobs/desk-engine-lab-v78/SPEC.md): 판정 규칙·상수는 결과를 보기 전에 고정했다. 바꾸려면 새 id.
자료·점 집합·판정 열쇠 8개·유의수준은 1~77판과 같다(신용 스프레드·금리차·산업 생산은 VM 의 FRED 캐시만 읽는다 — 네트워크 없음). 6판 걸어 나가기를 같은 실행 안에서 그대로 다시 돌고(66판 공용 걸음 캐시가 있으면 다시 쓴다),
시장 층을 먼저 끝내 그 6판 분위수·V10 낙폭 확률(→ k̃·k̃*)을 업종·종목 층에 넘긴다(걸음이 늘지 않는다). 걸음마다·층마다 체크포인트에 저장하고 다시 실행되면 건너뛴다.
종목 판정 점의 종목별 개수(data.stock_points, 69판부터), 63일 핀볼 거친 때·잔잔한 때 기량(layers.<층>.qloss, 71판부터), 63일 핀볼 아래쪽·위쪽 기량(layers.<층>.qside, 75판부터)을 남긴다(보고만).
"""

from __future__ import annotations

import argparse
import gc
import hashlib
import importlib.util
import json
import math
import sys
import time
from pathlib import Path
from typing import Optional

if __name__ == "__main__" and "--smoke" not in sys.argv[1:]:
    # 코어·수치 계산 스레드 수는 numpy 를 읽기 전에 정해야 듣는다(늘 1개, KST 0~8시 2개까지 — desk-night/night.py)
    _spec = importlib.util.spec_from_file_location("desk_night", Path(__file__).resolve().parents[1] / "desk-night" / "night.py")
    sys.modules["desk_night"] = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(sys.modules["desk_night"])
    sys.modules["desk_night"].setup(time.time())

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# --- 사전 등록 상수 (바꾸지 않는다) ------------------------------------------------------------------
STUDY = "desk-engine-v78"
RULES_VERSION = "desk-engine/v78"
WREG_MIN_SMOKE = 50    # 67판: 스모크 전용 온라인 무게 최소 점 수(68판은 쓰지 않음)
HOLDOUT_STOP = 0.002   # 66판: 표본 밖 멈춤 — 2024-10 이후 판정 칸 10판 대비가 같은 실행의 판단판보다 이만큼 넘게 나쁜 층이 있으면 자동 교체 안 함(결과 전에 고정)
DATA_END = "2026-11-20"
CS_SERIES = "BAA10Y"                          # 66판: 신용 스프레드(무디스 BAA − 10년 국채, %p, 일, FRED 캐시)
SAHM_SERIES = "SAHMREALTIME"                  # 66판: 실시간 삼 법칙(월, %p, FRED 캐시)
IP_SERIES = "INDPRO"                          # 66판: 산업 생산 지수(월, FRED 캐시)
TS_SERIES = "T10Y3M"                          # 66판: 장단기 금리차(10년 − 3개월 국채, %p, 일, FRED 캐시)
JUDGED_END = "2024-09-30"
LAYERS = ("market", "industry", "stock")
FAMILY = (("MKT_Q63", "market", "63:q"), ("MKT_DD63", "market", "63:dd15"), ("IND_Q63", "industry", "63:q"),
          ("IND_DD63", "industry", "63:dd15"), ("IND_BEAT63", "industry", "63:beat"), ("STK_Q63", "stock", "63:q"),
          ("STK_DD63", "stock", "63:dd15"), ("STK_BEAT63", "stock", "63:beat"))
ALPHA = 0.05 / len(FAMILY)
LABELS = ("BEATS_V1", "FAIL", "NOT_EVALUABLE")
SWITCH_MIN_PASS, SWITCH_WORST = 3, -0.005     # 판단판 교체를 '제안'할 기준(3~8판과 같다, 자동 반영 아님)
DESK_STUDY, DESK_STOP = "desk-engine-v77", 0.0003   # 66판: 같은 실행 안에서 다시 계산하는 지금 판단판, 층 멈춤 폭(판정 칸이 판단판보다 이만큼 넘게 나쁘면)
PREFER_WORST_VS_V6 = -0.005                   # (10판까지의 이름 그대로) 10판보다 78판을 권할 기준: 통과 수가 10판 이상, 10판 대비 기량 평균 > 0, 가장 나쁜 열쇠가 이 값 이상
LIMITS = [
    "78판의 설계는 1~77판 결과(같은 자료)를 보고 정했다. 같은 자료를 일흔여덟 번째 쓴다. 종목 아래쪽 세기를 한 번 더 올리는 것은 77판(1.0 → 1.5 에 종목 칸 +0.0009)을 보고 정했다 — 용량 반응은 보통 줄어들므로 이번 늘어남은 더 작을 수 있다. 지수 2.0 은 돌려 보지 않았다. 업종은 77판 그대로라 바뀌는 판정 칸은 STK_Q63 하나다. 표본 밖(2024-10 이후) 종목은 76·77판에서 좁힐수록 조금씩 나빠졌다 — 자동 교체에 표본 밖 멈춤을 둔다. 80% 구간 적중은 77판 79.5% 로 더 좁히면 더 내려간다(판정은 핀볼).",
    "폭 배율은 분위수 다섯 개를 중앙값 둘레로 같은 배율로 늘인다 — 아래·위 비대칭, 중앙값(표류)은 바꾸지 않는다. 6판 분위수가 이미 시장 상태(mdd·mvolr)를 입력으로 쓰므로 국면을 두 번 셀 수 있다. 낙폭 칸과 달리 종목 층 63일 바탕(아래쪽 반폭)은 쓰지 않고 배율 r 만 쓴다. 실시간 판단판(교체될 때)은 그날 w·κ_78 로 같은 식을 쓰면 된다(새 외부 자료 없음).",
    "실시간 삼 법칙 SAHMREALTIME 은 1959-12 부터라 1960 이전 업종 점(시대 A 전체·B 앞쪽)은 바뀌지 않는다. 이름은 실시간이지만 FRED 캐시의 값이 그날 처음 발표된 값과 같은지는 확인하지 않았다. 경기 후퇴가 시작된 뒤 몇 달 늦게 걸리고(2020-04 값은 06-01 부터 안다 — 2020 봄 폭락은 놓친다), 걸리는 구간은 후퇴 여덟 번과 2024 여름(판정 기간 밖) 정도라 사건 수가 작다. 2024-07~09 는 2024-10 이후 보고값에서 s = 1.2 가 걸린 헛경보일 수 있다.",
    "산업 생산 INDPRO 는 FRED 캐시의 지금 값(나중 수정·기준 개편 반영)이라 그날 알던 값과 다를 수 있다 — 특히 1년 변화의 부호가 0 근처인 달은 처음 발표와 달랐을 수 있다(앞을 본 오차). m 월 값을 m+2 월 1일부터 안다고 둔 것은 실제 발표(m+1 월 중순)보다 늦다. 12개월 변화 < 0 은 경기 후퇴보다 자주(1951·1967·1986·1998·2015~16·2019·2023 같은 제조업 둔화) 걸려 헛경보가 있을 수 있고, 후퇴가 시작된 뒤 몇 달 늦게 걸린다. 시대 A(1927~)의 대공황 구간은 몇 년 내내 h = 1.2 다. h 는 c̃ 를 모르는 점(1986 이전)에도 걸린다(1 · h).",
    "장단기 금리차 T10Y3M 은 1982 년부터만 있고 c̃ 를 모르는 점(1986 이전)에서는 쓰지 않는다. 역전 뒤 다시 가팔라진 구간은 몇 번 안 된다(1989~90·1998~99·2001·2007~08·2019~20) — 사건 수가 작아 우연이 크다. 2022-11~2024-12 는 역전 중이라 판정 기간 끝(2024-09)까지 g = 1, 2024-12 에 다시 0 위로 올라와 2024-10 이후 보고값 일부는 g = 1.2 다. 하루 이틀 0 위로 튀는 날도 g 가 걸린다(평활 없음). FRED 캐시는 나중 수정값일 수 있다. 판단판(48판) 비교는 같은 6판 걸음·같은 점에서 국면 입력만 바꿔 다시 계산한 값이다.",
    "혼합 정규는 경로 전체에서 폭이 일정한 두 국면의 섞임이다. 경로 중간에 폭이 바뀌는 실제 변동성 군집, 하락 쪽만 두꺼운 꼬리(비대칭)는 담지 못한다.",
    "신용 스프레드는 1986 년부터만 있어 업종 시대 A 와 시대 B 앞쪽(1967~1986)은 바뀌지 않는다. 스프레드가 오르는 위기에는 시장 k̃·k̃* 도 이미 오르므로 같은 국면을 두 번 셀 수 있다(과대 예측). 66판 업종 층은 직전 756일(3년) 중앙값과의 비라 1~2년 이어진 높은 스프레드도 높게 보고, 종목 층은 직전 252일(1년) 중앙값과의 비라 1년 넘게 이어진 높은 스프레드는 보통으로 본다. 업종의 회복기(2009 년 봄 뒤, 2002~03)에도 c̃ 가 오래 높게 남아 낙폭을 과대 예측할 수 있고, 스프레드 수준이 몇 년에 걸쳐 바뀌면(2000 년대 초 높아진 바탕) 3년 바탕도 늦게 따라간다. 업종 c̃ 를 아는 첫날이 약 1988 년으로 늦어진다(600일; 종목은 1987 년, 종목 점은 그 뒤만 있어 상관없다). FRED 캐시는 나중 수정값이라 그날 알던 값과 조금 다를 수 있다.",
    "로짓 무게는 국면 입력을 아는 점에만 쓴다(업종 약 86%, 종목 100%). REG 쪽 무게를 키우면 6판의 자산별 회귀 정보가 줄어, 이론값이 틀리는 국면(업종 시대 B)에서 더 잃을 수 있다. 종목 무게 0.9 는 사실상 REG 하나에 가깝다.",
    "κ 를 모르는 점에 1 을 쓰는 것은 그때 시장 국면이 보통이었다고 보는 것이다. 1937~1950 년쯤 업종 점의 국면 배율은 알 수 없다.",
    "업종 ρ_rel 은 같은 날 업종끼리의 상대값이라 그날 업종 전체가 함께 비대칭해지는 것(국면)은 담지 않는다. 6판 분위수의 비대칭이 잡음이면 가려내는 힘을 오히려 깎는다.",
    "첨도가 1/√h 로 준다는 것은 변동성 군집을 거칠게 흉내 낸 고정 지수다(독립 일 수익이면 1/h). 실제 감소 속도는 시대·자산마다 다르고, 경로 중간의 군집 자체는 여전히 담지 못한다.",
    "로짓 평균은 두 예측이 서로 다른 정보를 담을 때 날카로움을 살린다. 둘이 같은 정보(6판 분위수)에서 나왔다면 확률 평균과 거의 같고, 둘이 크게 다르면 작은 쪽으로 끌린다.",
    "분위수 맞춤은 6판 폭이 정규의 10~90% 분위수 폭이라고 본다. 6판 분위수 자체가 이미 꼬리를 담았다면 꼬리를 두 번 센다.",
    "REG78 의 나머지 가정은 27판 그대로다: √(h/63) 확산, κ = k̃·k̃* 를 독립처럼 곱함(0.5~2 로 자름, k̃* 는 정규 식으로 구함), 국면 배율은 시장 몫(w)만큼만 옮김. 업종은 같은 기준일, 종목은 31일 안의 시장 값.",
    "낙폭 사건은 위기에 몰려 있다. 시대마다 위기 몇 개가 기량을 정한다.",
    "겹치는 기간의 예측은 독립이 아니다. 달력 구획 검정은 이를 줄일 뿐 없애지 못한다.",
    "분포·확률을 맞히는 것과 돈을 버는 것은 다르다. 이 연구는 수익률 개선을 주장하지 않는다.",
]


def _load(name: str, rel: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def L78():
    return _load("desk_engine_lab_v78", "research/jobs/desk-engine-lab-v78/lab.py")


def R6():
    """6판 run.py — 자료·점 만들기(VIX 포함)·체크포인트 도구를 그대로 쓴다."""
    return _load("desk_engine_v6", "research/jobs/desk-engine-v6/run.py")


def R1():
    return R6().R1()


def NIGHT():
    """계산 자원·마감 규칙(늘 코어 1개, KST 0~8시 2개까지 — 2026-11-30 사용자 지시) — 판정·계산과 무관."""
    return _load("desk_night", "research/jobs/desk-night/night.py")


WALK_DEFAULT_SECONDS = {"market": 180, "industry": 1800, "stock": 2400}   # 걸음 하나의 예상 시간(기록이 없을 때, 넉넉히)
MERGE_DEFAULT_SECONDS = {"market": 60, "industry": 300, "stock": 600}     # 합치기·낙폭 확률·채점 예상 시간
LOAD_SECONDS = 420                                                        # 자료 읽기·점 만들기 예상 시간
CLOCK = None                                                              # main 이 정한다(None 이면 마감을 보지 않는다)


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def _fp(*parts, Q: Optional[dict] = None) -> str:
    return R6()._fingerprint(STUDY, RULES_VERSION, L78().LAB_VERSION, *parts, Q=Q)


def _check(need: float, what: str) -> None:
    if CLOCK is not None:
        CLOCK.check(need, what)


def holdout_cells(P: dict, out: dict) -> dict:
    """2024-10 이후 기준일 예측(보고만): V78 의 기량(대 CLIM·대 ENS1·대 V6·대 V5·대 V10)."""
    lab = L78()
    res = {}
    late = P["date"] > np.datetime64(JUDGED_END)
    for hi, h in enumerate(lab.HORIZONS):
        for k, kind in enumerate(lab.KINDS):
            Lm = lab.L2.cell_loss(out, hi, k)
            ok = late & np.isfinite(Lm).all(axis=1)
            if ok.any():
                m = Lm[ok].mean(axis=0)
                res[f"{h}:{kind}"] = {"n_points": int(ok.sum()), "skill_vs_clim": lab.V._skill(m[0], m[lab.I_V78]),
                                      "skill_vs_v1": lab.V._skill(m[lab.I_ENS1], m[lab.I_V78]), "skill_vs_v6": lab.V._skill(m[lab.I_V6], m[lab.I_V78]),
                                      "skill_vs_v5": lab.V._skill(m[lab.I_V5], m[lab.I_V78]),
                                      "skill_vs_v10": lab.V._skill(m[lab.I_V10], m[lab.I_V78])}
    return res


def _w(x) -> str:
    return "—" if x is None else f"{x:.2f}"


def qscale_summary(P: dict, qs: Optional[np.ndarray], fq6: Optional[np.ndarray], fq: Optional[np.ndarray], eras: list) -> Optional[dict]:
    """78판: 분위수 폭 배율 요약 — 기간마다 마지막 기준일의 배율 중앙값, 판정 기간 평균·시대별 평균, 배율이 1 이 아닌 점의 비율, 1.1 넘음·0.9 아래 비율,
    80% 구간(q0.1~q0.9) 적중을 6판·78판으로 — 판정 기간 전체와 배율 > 1(거친 때)·< 1(잔잔한 때)로 나눠서(결과를 아는 점만)."""
    if qs is None:
        return None
    lab = L78()
    last = P["date"] == P["date"].max()
    judged = P["date"] <= np.datetime64(JUDGED_END)
    res = {"last_date": str(P["date"].max())[:10], "last": {}, "mean": {}, "moved": {}, "wide": {}, "narrow": {}, "by_era": {}, "cover80": {}}
    for hi, h in enumerate(lab.HORIZONS):
        s = qs[:, hi]
        res["last"][str(h)] = round(float(np.median(s[last])), 6)
        res["mean"][str(h)] = lab._r(float(np.mean(s[judged]))) if judged.any() else None
        res["moved"][str(h)] = lab._r(float(np.mean(s != 1.0)))
        res["wide"][str(h)] = lab._r(float(np.mean(s > 1.1)))
        res["narrow"][str(h)] = lab._r(float(np.mean(s < 0.9)))
        res["by_era"][str(h)] = {nm: lab._r(float(np.mean(s[(P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))])))
                                 for nm, lo, hi_ in eras if ((P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))).any()}
        y = P["RET"][:, hi]
        ok = judged & np.isfinite(y) & np.isfinite(fq6[:, hi]).all(axis=1) & (P["END"][:, hi] <= np.datetime64(JUDGED_END))
        cov = {}
        for part, m in (("all", ok), ("wide", ok & (s > 1.0)), ("narrow", ok & (s < 1.0))):
            if m.any():
                c6 = float(np.mean((y[m] >= fq6[m, hi, 0]) & (y[m] <= fq6[m, hi, -1])))
                c8 = float(np.mean((y[m] >= fq[m, hi, 0]) & (y[m] <= fq[m, hi, -1])))
                cov[part] = {"n": int(m.sum()), "v6": lab._r(c6), "v78": lab._r(c8)}
        res["cover80"][str(h)] = cov
    return res


def qside_summary(P: dict, y: np.ndarray, fc: np.ndarray, fd: np.ndarray, f10: np.ndarray, r: np.ndarray, known: np.ndarray) -> dict:
    """75판(보고만): 63일 분위수 핀볼을 아래쪽(τ 0.1·0.25)·위쪽(τ 0.75·0.9)으로 나눠, 판정 기간 전체·잔잔한 때(r < 1)·거친 때(r > 1)에서
    후보 대 10판, 판단판 대 10판, 후보 대 판단판(기량 = 1 − 손실/손실(비교 대상), 결과를 아는 점만). fc·fd·f10 은 [n, 분위수 5]."""
    lab = L78()
    hi = lab.HORIZONS.index(63)
    taus = np.asarray(lab.TAUS, float)

    def pb(yv: np.ndarray, f: np.ndarray, idx: list) -> float:
        u = yv[:, None] - f[:, idx]
        return float(np.mean(u * (taus[idx] - (u < 0))))

    ok = (P["date"] <= np.datetime64(JUDGED_END)) & (P["END"][:, hi] <= np.datetime64(JUDGED_END)) & np.isfinite(y) \
        & np.isfinite(fc).all(axis=1) & np.isfinite(fd).all(axis=1) & np.isfinite(f10).all(axis=1)
    res = {}
    for nm, m in (("all", ok), ("calm", ok & known & (r < 1.0)), ("rough", ok & known & (r > 1.0))):
        if not m.any():
            continue
        part = {"n": int(m.sum())}
        for side, idx in (("lower", [0, 1]), ("upper", [3, 4])):
            a, b, d = pb(y[m], fc[m], idx), pb(y[m], f10[m], idx), pb(y[m], fd[m], idx)
            part[side] = {"cand_vs_v10": lab.V._skill(b, a), "desk_vs_v10": lab.V._skill(b, d), "cand_vs_desk": lab.V._skill(d, a)}
        res[nm] = part
    return res


def qloss_summary(P: dict, lc: np.ndarray, l10: np.ndarray, ld: np.ndarray, r: np.ndarray, known: np.ndarray) -> dict:
    """71판(보고만): 63일 수익 분포 핀볼 기량을 판정 기간에서 전체·거친 때(국면 배율 r > 1)·잔잔한 때(r < 1)·국면 모름으로 나눠 —
    후보 대 10판, 판단판 대 10판, 후보 대 판단판(기량 = 1 − 손실/손실(비교 대상), 결과를 아는 점만)."""
    lab = L78()
    hi = lab.HORIZONS.index(63)
    ok = (P["date"] <= np.datetime64(JUDGED_END)) & (P["END"][:, hi] <= np.datetime64(JUDGED_END)) & np.isfinite(lc) & np.isfinite(l10) & np.isfinite(ld)
    parts = {"all": ok, "rough": ok & known & (r > 1.0), "calm": ok & known & (r < 1.0), "unknown": ok & ~known}
    res = {}
    for nm, m in parts.items():
        if m.any():
            a, b, d = float(lc[m].mean()), float(l10[m].mean()), float(ld[m].mean())
            res[nm] = {"n": int(m.sum()), "cand_vs_v10": lab.V._skill(b, a), "desk_vs_v10": lab.V._skill(b, d), "cand_vs_desk": lab.V._skill(d, a)}
    return res


def wreg_summary(P: dict, wr: Optional[np.ndarray], eras: list) -> Optional[dict]:
    """67판: 고른 무게 요약 — 기간마다 마지막 기준일의 무게(실시간 model.json), 판정 기간 평균·시대별 평균, 격자 무게별 점 비율, 고정값이 아닌(창이 찬) 점의 비율."""
    if wr is None:
        return None
    lab = L78()
    last = P["date"] == P["date"].max()
    res = {"last_date": str(P["date"].max())[:10], "last": {}, "mean": {}, "share": {}, "by_era": {}}
    for hi, h in enumerate(lab.HORIZONS):
        w = wr[:, hi]
        res["last"][str(h)] = round(float(np.median(w[last])), 6)
        res["mean"][str(h)] = lab._r(float(np.mean(w)))
        res["share"][str(h)] = {f"{g:g}": lab._r(float(np.mean(w == g))) for g in lab.WREG_GRID}
        res["by_era"][str(h)] = {nm: lab._r(float(np.mean(w[(P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))])))
                                 for nm, lo, hi_ in eras if ((P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))).any()}
    return res


def recal_summary(P: dict, rc: Optional[np.ndarray], eras: list) -> Optional[dict]:
    """66판: 눈금 맞춤 절편 요약 — 기간마다 마지막 기준일의 절편(실시간 model.json), 판정 기간 평균·시대별 평균, 절편을 낸 점의 비율."""
    if rc is None:
        return None
    lab = L78()
    last = P["date"] == P["date"].max()
    res = {"last_date": str(P["date"].max())[:10], "offset": {}, "mean": {}, "known": {}, "by_era": {}}
    for hi, h in enumerate(lab.HORIZONS):
        d = rc[:, hi]
        res["offset"][str(h)] = round(float(np.median(d[last])), 6)
        res["mean"][str(h)] = lab._r(float(np.mean(d)))
        res["known"][str(h)] = lab._r(float(np.mean(d != 0.0)))
        res["by_era"][str(h)] = {nm: lab._r(float(np.mean(d[(P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))])))
                                 for nm, lo, hi_ in eras if ((P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))).any()}
    return res


WALK_CACHE = "_desk_walk_cache"   # 66판: 작업 폴더들 옆의 공용 6판 걸음(판 사이 재사용 — 지문이 같을 때만)
WALK_CODE = ("desk-engine-lab", "desk-engine-lab-v2", "desk-engine-lab-v3", "desk-engine-lab-v4", "desk-engine-lab-v5", "desk-engine-lab-v6")


def _walk_code_fp() -> str:
    """6판 걸음을 내는 코드(1~6판 공용 모듈 — 고치지 않는 파일)의 지문."""
    h = hashlib.sha1()
    for rel in WALK_CODE:
        p = Path(__file__).resolve().parents[1] / rel / "lab.py"
        h.update(rel.encode() + b"|" + (p.read_bytes() if p.exists() else b"-"))
    return h.hexdigest()


def walk_cache_key(name: str, tag: str, smoke: bool, Q: dict) -> str:
    """판과 무관한 걸음 지문: 6판 코드 + 층·묶음·스모크 + 걸음 입력 Q 의 모든 배열·목록(날짜·자산·입력·결과)."""
    h = hashlib.sha1()
    h.update(f"desk-walk-cache/v1|{_walk_code_fp()}|{name}|{tag}|{int(smoke)}".encode())
    for k in sorted(Q):
        v = Q[k]
        if isinstance(v, np.ndarray):
            a = np.ascontiguousarray(v)
            h.update(f"|{k}|{a.dtype}|{a.shape}|".encode())
            h.update(np.nan_to_num(a, nan=-99.0).tobytes() if a.dtype.kind == "f" else a.view(np.uint8).tobytes() if a.dtype.kind in "iuMmb" else str(a.tolist()).encode())
        else:
            h.update(f"|{k}|{v!r}".encode())
    return h.hexdigest()


def walk_cache_path(ck: Optional[Path], name: str, tag: str) -> Optional[Path]:
    return None if ck is None else ck.parent.parent / WALK_CACHE / f"walk_{name}_{tag}.pkl"


def run_layer(name: str, Ps: Optional[dict], ckpt: Optional[Path] = None, smoke: bool = False, ctx: Optional[dict] = None) -> Optional[dict]:
    """한 층: 6판 걸음(체크포인트) → merge6 → extend78(BAR10·V10·REG78·V78, ctx = 업종·종목 층의 국면 입력) → 채점. 시장 층은 6판 분위수(mq)도 남긴다."""
    lab, r6 = L78(), R6()
    if Ps is None or len(Ps["base"]["date"]) == 0:
        return None
    P = Ps["base"]
    ck = None if ckpt is None else Path(ckpt)
    tags = lab.L6.walk_tags(name)
    wkey = {t: _fp(name, t, int(smoke), Q=Ps[t]) for t in tags}
    cfp = "" if ctx is None else hashlib.sha1(b"".join(np.ascontiguousarray(np.nan_to_num(np.asarray(ctx[k], float), nan=-99.0)).tobytes()
                                                       for k in ("w", "kt"))).hexdigest()
    lkey = _fp(name, int(smoke), cfp, *wkey.values())
    lpath = None if ck is None else ck / f"layer_{name}.pkl"
    saved = r6._load_pickle(lpath, lkey)
    if saved is not None:
        log(f"{name} 체크포인트에서 이어받음")
        return {"P": P, "Ps": Ps, **saved}
    t0 = time.time()
    wpath = {t: None if ck is None else ck / f"walk_{name}_{t}.pkl" for t in tags}
    dpath = None if ck is None else ck / "walk_seconds.json"
    secs = json.loads(dpath.read_text(encoding="utf-8")) if dpath is not None and dpath.exists() else {}
    done = {}
    progress = lambda tag, i, n: log(f"{name} {tag} 걸어 나가기 {i}/{n}")  # noqa: E731
    for t in tags:
        w = r6._load_pickle(wpath[t], wkey[t])
        if w is not None:
            done[t] = w
            log(f"{name} {t} 걸음을 체크포인트에서 이어받음")
            continue
        ckey, cpath = walk_cache_key(name, t, smoke, Ps[t]), walk_cache_path(ck, name, t)
        w = r6._load_pickle(cpath, ckey) if cpath is not None else None
        if w is not None:                                                        # 66판: 이전 판이 같은 자료·같은 6판 코드로 낸 걸음
            done[t] = w
            log(f"{name} {t} 걸음을 공용 걸음 캐시에서 씀(지문 같음)")
            continue
        _check(1.2 * max([v for k, v in secs.items() if k.startswith(f"{name}:")], default=WALK_DEFAULT_SECONDS[name]), f"{name} {t} 걸음")
        t1 = time.time()
        done[t] = lab.walk_one(Ps[t], t, progress)
        secs[f"{name}:{t}"] = round(time.time() - t1, 1)
        if dpath is not None:
            dpath.write_text(json.dumps(secs), encoding="utf-8")
        if wpath[t] is not None:
            r6._save_pickle(wpath[t], wkey[t], done[t])
        if cpath is not None:
            cpath.parent.mkdir(parents=True, exist_ok=True)
            r6._save_pickle(cpath, ckey, done[t])                                  # 66판: 다음 판이 다시 쓰게 남긴다(같은 층·묶음은 덮어씀)
        log(f"{name} {t} 걸음 끝: {time.time() - t0:.0f}초")
    _check(1.2 * secs.get(f"{name}:merge", MERGE_DEFAULT_SECONDS[name]), f"{name} 합치기·채점")
    t1 = time.time()
    m6 = lab.merge6(name, done)
    del done
    if smoke and ctx is not None:
        ctx = dict(ctx, wreg_min=WREG_MIN_SMOKE)                               # 67판: 스모크는 점이 적어 온라인 무게 최소 점 수만 낮춘다(전체 실행은 lab.WREG_MIN)
    o78 = lab.extend78(m6, P, ctx)
    eras = R1().ERAS[name]
    layer = {"cells": lab.score_layer78(P, o78, eras, JUDGED_END, ALPHA), "holdout": holdout_cells(P, o78),
             "regime": lab.regime_stats78(P, o78, eras, JUDGED_END), "dd": lab.dd_stats78(P, o78, eras, JUDGED_END)}
    if name == "market":
        layer["mq"] = {"date": P["date"].copy(), "q": o78["FQ"][:, lab.I_V6].astype(np.float32), "p": o78["FP"][:, lab.I_V10, :, lab.I_DD].astype(np.float32)}
    layer["out"] = {k: v for k, v in o78.items() if k in ("calibrate", "dd_harx", "stats_short", "stats_long", "stats_v5")}
    layer["wreg"] = wreg_summary(P, o78.get("wreg"), eras)                       # 67판: 고른 무게 요약(68판은 고르지 않음 → None)
    layer["qscale"] = qscale_summary(P, o78.get("qscale"), o78["FQ"][:, lab.I_V6].astype(float), o78["FQ"][:, lab.I_V78].astype(float), eras)   # 78판: 분위수 폭 배율 요약·80% 구간 적중
    qd = None
    if ctx is not None and ctx.get("q_regime"):                                 # 71판: 수익 분포 핀볼 진단용(63일, 보고만)
        hq, kq = lab.HORIZONS.index(63), lab.KINDS.index("q")
        Lc = lab.L2.cell_loss(o78, hq, kq)
        kap = lab.credit_kappa(lab.fill_kappa(ctx["kt"]), ctx["cs"], ctx.get("cs_pow", lab.CS_POW))
        qd = {"lc": Lc[:, lab.I_V78].astype(float), "l10": Lc[:, lab.I_V10].astype(float), "r": np.asarray(lab.q_ratio(ctx["w"], kap), float)[:, hq],
              "y": np.asarray(P["RET"][:, hq], float), "fc": np.asarray(o78["FQ"][:, lab.I_V78, hq], float), "f10": np.asarray(o78["FQ"][:, lab.I_V10, hq], float),
              "known": np.isfinite(np.asarray(o78["sigma_r"], float)[:, hq])}
    del o78
    if ctx is not None and ctx.get("cs_desk") is not None:                      # 66판: 같은 걸음·같은 점에서 지금 판단판(63판 = 업종 c̃·종목 c̃·g·h·q, h 는 SPY 추세가 꺾인 날만, q 는 평온한 날만)의 판정 칸
        od = lab.extend78(m6, P, dict(ctx, wreg_online=False, q_pow=lab.QW_POW_IND_NARROW if name == "industry" else lab.QW_POW_STK_LO))  # 78판: 판단판 = 77판(같은 국면 입력·44판 고정 무게·업종 min(r ** 1.5, 1) 대칭·종목 아래쪽 min(r ** 1.5, 1)·위쪽 1, cs_desk 는 쓰지 않음)
        layer["desk"] = lab.desk_cells78(P, od, eras, JUDGED_END, ALPHA, [c for _, ln, c in FAMILY if ln == name])
        layer["desk_holdout"] = holdout_cells(P, od)                             # 66판: 표본 밖 멈춤용
        if qd is not None:                                                       # 71판: 거친 때·잔잔한 때 핀볼 기량(보고만)
            layer["qloss"] = qloss_summary(P, qd["lc"], qd["l10"], lab.L2.cell_loss(od, lab.HORIZONS.index(63), lab.KINDS.index("q"))[:, lab.I_V78].astype(float), qd["r"], qd["known"])
            layer["qside"] = qside_summary(P, qd["y"], qd["fc"], np.asarray(od["FQ"][:, lab.I_V78, lab.HORIZONS.index(63)], float), qd["f10"], qd["r"], qd["known"])   # 75판: 아래쪽·위쪽 핀볼(보고만)
        del od
    del m6
    secs[f"{name}:merge"] = round(time.time() - t1, 1)
    if dpath is not None:
        dpath.write_text(json.dumps(secs), encoding="utf-8")
    gc.collect()
    if lpath is not None:
        r6._save_pickle(lpath, lkey, layer)
        for p in wpath.values():
            if p is not None and p.exists():
                p.unlink()
    log(f"{name} 완료: 점 {len(P['date'])}개, {time.time() - t0:.0f}초")
    return {"P": P, "Ps": Ps, **layer}


# ---------------------------------------------------------------- 판정
def _passes(d: dict) -> bool:
    """판정 규칙: 한쪽 p < ALPHA 이고 모든 시대의 기량 > 0."""
    return bool(d["p"] is not None and d["p"] < ALPHA and all(e["skill"] is not None and e["skill"] > 0 for e in d["eras"].values()))


def verdicts_of(layers: dict) -> dict:
    v = {}
    for key, layer, cell in FAMILY:
        c = (layers.get(layer) or {}).get("cells", {}).get(cell)
        if c is None or not c["vs_v1"]["evaluable"]:
            v[key] = {"label": "NOT_EVALUABLE", "layer": layer, "cell": cell, "grade": "없음"}
            continue
        d = c["vs_v1"]
        v[key] = {"label": "BEATS_V1" if _passes(d) else "FAIL", "layer": layer, "cell": cell, "skill": d["skill"], "p": d["p"],
                  "eras": {n: e["skill"] for n, e in d["eras"].items()}, "grade": d["grade"],
                  "skill_vs_v6": c["vs_v6"]["skill"], "p_vs_v6": c["vs_v6"]["p"], "grade_vs_v6": c["vs_v6"]["grade"],
                  "skill_vs_v10": c["vs_v10"]["skill"], "p_vs_v10": c["vs_v10"]["p"], "grade_vs_v10": c["vs_v10"]["grade"],
                  "v10_label": "BEATS_V1" if _passes(c["v10_vs_v1"]) else "FAIL", "v10_skill_vs_v1": c["v10_vs_v1"]["skill"],
                  "skill_vs_bar": c["vs_bar"]["skill"], "skill_vs_reg": c["vs_reg"]["skill"], "reg_skill_vs_bar": c["reg_vs_bar"]["skill"],
                  "v6_label": "BEATS_V1" if _passes(c["v6_vs_v1"]) else "FAIL", "v6_skill_vs_v1": c["v6_vs_v1"]["skill"], "v6_p_vs_v1": c["v6_vs_v1"]["p"],
                  "skill_vs_v5": c["vs_v5"]["skill"], "v5_label": "BEATS_V1" if _passes(c["v5_vs_v1"]) else "FAIL",
                  "v3_label": "BEATS_V1" if _passes(c["v3_vs_v1"]) else "FAIL",
                  "skill_vs_clim": c["vs_clim"]["skill"], "grade_vs_clim": c["vs_clim"]["grade"],
                  "v6_skill_vs_clim": c["v6_vs_clim"]["skill"], "v1_skill_vs_clim": c["v1_vs_clim"]["skill"], "v1_grade_vs_clim": c["v1_vs_clim"]["grade"]}
    return v


def switch_advice(verdicts: dict, desk: Optional[dict] = None, holdout: Optional[dict] = None) -> dict:
    """판단판을 78판으로 바꾸기를 제안할 만한가, 지금 판단판인 10판보다 78판을 권할 만한가(미리 고정한 기준, 자동 반영 아님 — 사용자 확인이 필요하다).
    6판과의 비교는 보고만 한다. desk = {층: {칸: {"vs_v10": ...}}} — 같은 실행 안에서 다시 계산한 지금 판단판(78판: 자동 교체 기준, 없는 칸은 그 열쇠의 V78 값 = 판단판과 같음)."""
    judged = [v for v in verdicts.values() if v["label"] != "NOT_EVALUABLE"]
    n_pass = sum(v["label"] == "BEATS_V1" for v in judged)
    n_pass10 = sum(v.get("v10_label") == "BEATS_V1" for v in judged)
    n_pass6 = sum(v.get("v6_label") == "BEATS_V1" for v in judged)
    n_pass5 = sum(v.get("v5_label") == "BEATS_V1" for v in judged)
    n_pass3 = sum(v.get("v3_label") == "BEATS_V1" for v in judged)
    worst = min((v["skill"] for v in judged if v.get("skill") is not None), default=None)
    vs10 = [v["skill_vs_v10"] for v in judged if v.get("skill_vs_v10") is not None]
    vs6 = [v["skill_vs_v6"] for v in judged if v.get("skill_vs_v6") is not None]
    ok = bool(n_pass >= SWITCH_MIN_PASS and worst is not None and worst >= SWITCH_WORST)
    prefer = bool(ok and vs10 and n_pass >= n_pass10 and float(np.mean(vs10)) > 0 and min(vs10) >= PREFER_WORST_VS_V6)
    dv, stop = [], set()
    for v in judged:
        c = ((desk or {}).get(v.get("layer")) or {}).get(v.get("cell"))
        d = c["vs_v10"]["skill"] if c and c.get("vs_v10") and c["vs_v10"].get("skill") is not None else v.get("skill_vs_v10")
        dv.append(d)
        if d is not None and v.get("skill_vs_v10") is not None and v["skill_vs_v10"] < d - DESK_STOP:
            stop.add(v.get("layer"))
    dmean = float(np.mean([x for x in dv if x is not None])) if desk is not None and any(x is not None for x in dv) else None
    beats = bool(prefer and dmean is not None and float(np.mean(vs10)) > dmean)
    hstop = set()                                                              # 66판: 표본 밖 멈춤 — holdout = {층: (후보 holdout_cells, 판단판 holdout_cells)}
    for v in judged:
        hc, hd = (holdout or {}).get(v.get("layer")) or (None, None)
        a, b = ((hc or {}).get(v.get("cell")) or {}).get("skill_vs_v10"), ((hd or {}).get(v.get("cell")) or {}).get("skill_vs_v10")
        if a is not None and b is not None and a < b - HOLDOUT_STOP:
            hstop.add(v.get("layer"))
    return {"propose_switch": ok, "prefer_v78_over_v10": prefer, "n_pass": int(n_pass), "n_pass_v10": int(n_pass10), "n_pass_v6": int(n_pass6),
            "n_pass_v5": int(n_pass5), "n_pass_v3": int(n_pass3), "n_judged": len(judged), "worst_skill_vs_v1": worst,
            "mean_skill_vs_v10": float(np.mean(vs10)) if vs10 else None, "worst_skill_vs_v10": min(vs10) if vs10 else None,
            "mean_skill_vs_v6": float(np.mean(vs6)) if vs6 else None, "worst_skill_vs_v6": min(vs6) if vs6 else None,
            "rule": f"BEATS_V1 {SWITCH_MIN_PASS}개 이상이고 1판 대비 기량이 {SWITCH_WORST} 아래인 열쇠가 없음",
            "rule_prefer": f"위 기준을 채우고, 통과 수가 10판(같은 실행에서 다시 계산) 이상, 10판 대비 기량 평균 > 0, 10판 대비 기량이 {PREFER_WORST_VS_V6} 아래인 열쇠가 없음",
            "desk_study": DESK_STUDY, "mean_skill_vs_v10_desk": dmean, "beats_desk": beats, "stop_layers": sorted(x for x in stop if x), "holdout_stop_layers": sorted(x for x in hstop if x), "auto_switch": bool(beats and not stop and not hstop),
            "rule_desk": f"권함을 채우고, 10판 대비 기량 평균이 같은 실행에서 다시 계산한 지금 판단판({DESK_STUDY})의 것보다 크고, 판정 칸이 판단판보다 {DESK_STOP} 넘게 나쁜 층이 없음",
            "rule_holdout": f"66판부터: 2024-10 이후 판정 칸 10판 대비가 같은 실행의 판단판보다 {HOLDOUT_STOP} 넘게 나쁜 층이 없음(둘 다 채워야 자동 교체)"}


# ---------------------------------------------------------------- 모형
def model_of(layers: dict, data_info: dict, smoke: bool) -> dict:
    """V78 을 실시간으로 낼 수 있는 모형: 층 설정·서고(6판 그대로) + 10판 낙폭 규칙 + 업종 요인 규칙(그날 b·σ_e², 같은 날 시장 층 6판 σ_M 이 필요)."""
    lab, r6 = L78(), R6()
    m = {"study": STUDY, "lab_version": lab.LAB_VERSION, "base_model": "desk-engine-v6 (같은 실행에서 다시 계산)",
         "data_end": DATA_END, "smoke": smoke, "horizons": list(lab.HORIZONS), "taus": list(lab.TAUS), "events": list(lab.EVENTS),
         "kinds": list(lab.KINDS), "alpha_family": ALPHA,
         "dd_rule": {"mix": lab.L10.MIX, "pool": "logit average where regime inputs are known, else linear (v10)", "reg_weight": {"industry": lab.W_REG_IND, "stock": lab.W_REG_STK}, "pool_rule": "sigmoid((1 - w_reg) * logit(v6) + w_reg * logit(REG)) where regime inputs are known", "pool_eps": lab.POOL_EPS, "z90": lab.L10.Z90, "beta_discrete": lab.L10.BETA_DISCRETE, "dd_log": lab.V.DD_LOG,
                     "monotone_over_horizons": True, "kind": "v10: 0.5 * v6 + 0.5 * normal barrier; v31 industry and stock: barrier width scaled by market regime ratio x market tail ratio, width base = 63-day base x sqrt(h / 63), 63-day base = symmetric width (industry) or downside half-width (stock); v30 barrier = two-variance normal mixture (fat tails); v31 = mixture scaled so its 10-90% quantile width equals the v6 width; v32 = logit average of v6 and REG where regime inputs are known; v33 = excess kurtosis decays as sqrt(21/h) instead of 21/h"},
         "regime_rule": {"layers": ["industry", "stock"], "match": {"industry": "same origin", "stock": f"latest market origin within {lab.ASOF_DAYS} days"},
                         "stock_market": "SPY", "width_base": {"industry": "((q0.9 - q0.1) / (2 * z0.9))(63) * rho_rel * sqrt(h / 63), rho_rel = clip(rho / same-origin industry median rho, 0.5, 2), rho = ((q0.5 - q0.1) / z0.9) / ((q0.9 - q0.1) / (2 * z0.9)) at 63d", "stock": "((q0.5 - q0.1) / z0.9)(63) * sqrt(h / 63)"}, "anchor_h": lab.ANCHOR_H, "rel_min": lab.REL_MIN, "share_window": [lab.BETA_WIN, lab.BETA_MIN],
                         "hist_windows": [[lab.HIST_SHORT, lab.HIST_SHORT_MIN], [lab.HIST_LONG, lab.HIST_LONG_MIN]],
                         "norm_window": [lab.NORM_WIN, lab.NORM_MIN], "k_clip": [lab.K_LO, lab.K_HI],
                         "tail_ratio": "ks = k* / median(k* over previous market origins), k* = implied barrier sigma of market V10 drawdown prob / sigma_M6, clip like kt",
                         "implied_bisection": [lab.IMPLIED_LO, lab.IMPLIED_HI, lab.IMPLIED_ITERS],
                         "sigma_r": "sigma_base * sqrt(w * kappa^2 + 1 - w), kappa = clip(kt * ks, 0.5, 2) (ks unknown -> kt), w = corr252(a, m)^2, kt = k / median(k over previous market origins), "
                                    "k = sigma_M6(h) / (sqrt(h) * exp((ln s21 + ln s252) / 2))",
                         "kappa_unknown": 1.0, "drift": "industry m + 2 * (own - m), stock own; m = same-origin median of 6판 q0.5 per horizon in the layer (>= rel_min assets, else own)", "drift_lam": {"industry": lab.IND_LAM, "stock": 1.0}, "credit": "kappa_78 = clip(kappa * cs ** credit_pow, 0.5, 2), cs = clip(BAA10Y / median(previous window, industry 756 days (min 600), stock 252 days (min 200)), 0.5, 2), latest value within 10 days, unknown -> kappa", "credit_pow": {"industry": lab.CS_POW_IND, "stock": lab.CS_POW_STK}, "credit_series": CS_SERIES, "credit_window": {"industry": [lab.CS_WIN, lab.CS_MIN], "stock": [lab.CS_WIN_STK, lab.CS_MIN_STK]}, "term": "cs_eff = cs * g, g = mult if min(T10Y3M over the trailing window, same day included) < 0 and that day T10Y3M >= 0 (re-steepened after an inversion) else 1, latest value within 10 days, unknown -> 1; cs unknown -> kappa", "term_series": TS_SERIES, "industrial": "cs_eff = cs * g * h (h = 1: cs_eff = cs * g, unknown stays unknown; h > 1: unknown cs * g -> 1), h = mult if log(INDPRO[m] / INDPRO[m - 12]) < 0 for the latest month m known on the origin (month m known from the 1st of m + 2, within 62 days) else 1, unknown -> 1", "industrial_series": IP_SERIES, "industrial_rule": {"yoy": lab.IP_YOY, "lag_months": lab.IP_LAG, "asof": lab.IP_ASOF, "mult": {"industry": lab.IP_MULT_IND, "stock": lab.IP_MULT_STK}, "trend_win": [lab.TREND_WIN, lab.TREND_MIN], "trend_asof": lab.TREND_ASOF, "term_trend_stock": lab.TS_TREND_STK, "own_trend_stock": None, "market_trend_stock": lab.MKT_TREND_STK, "market_calm_stock": lab.MKT_CALM_STK, "market_calm_industry": lab.MKT_CALM_IND}, "market_calm": "industry and stock: cs times market_calm_<layer> where the latest SPY log close (within trend_asof days) >= mean of the trailing trend_win SPY log closes, else 1 (unknown 1)", "trend_confirm": "stock: h only (g always) where the latest SPY log close (within trend_asof days) < mean of the trailing trend_win SPY log closes (same day included, min trend_min), else 1; unknown -> 1. industry: no h (v56)", "sahm": "industry: cs_eff = cs * g * s (same unknown handling as h), s = mult if SAHMREALTIME[m] >= thr and SAHMREALTIME[m] > SAHMREALTIME[m - rise] for the latest month m known on the origin (month m known from the 1st of m + 2, within 62 days) else 1, unknown -> 1; stock uses h", "sahm_series": SAHM_SERIES, "sahm_rule": {"thr": lab.SAHM_THR, "rise": lab.SAHM_RISE, "lag_months": lab.SAHM_LAG, "asof": lab.SAHM_ASOF, "mult": {"industry": lab.SAHM_MULT_IND, "stock": 1.0}}, "term_rule": {"win": [lab.TS_WIN, lab.TS_MIN], "mult": {"industry": lab.TS_MULT_IND, "stock": lab.TS_MULT_STK}, "asof": lab.TS_ASOF, "steep": lab.TS_STEEP}, "vol_rel": "not used (v39 rho_v dropped)", "fallback": "BAR10 (w or width unknown)"},
         "tail_rule": {"layers": ["industry", "stock"], "weight_high": lab.TAIL_PI, "excess_kurtosis_21d": lab.TAIL_K21,
                       "kurtosis": "K_h = k21 * sqrt(21 / h)", "scales": "c_high^2 = 1 + d, c_low^2 = 1 - d * w / (1 - w), d = sqrt(K_h * (1 - w) / (3 w))",
                       "c_low": [round(float(x), 6) for x in lab.tail_scales()[0]], "c_high": [round(float(x), 6) for x in lab.tail_scales()[1]],
                       "match": [round(float(x), 6) for x in lab.match_scale()], "match_rule": "a_h solves (1 - w) * Phi(z0.9 / (a c_low)) + w * Phi(z0.9 / (a c_high)) = 0.9; widths sigma * a_h * c",
                       "prob": "(1 - w) * barrier(mu, sigma * a * c_low) + w * barrier(mu, sigma * a * c_high)"},
         "q_rule": {"layers": ["industry", "stock"], "pow": {"industry": lab.QW_POW_IND_NARROW, "stock": lab.QW_POW_STK_LO2}, "cap": {"industry": lab.QW_CAP_IND, "stock": lab.QW_CAP_STK}, "hi_frac": {"industry": None, "stock": lab.QW_HI_FRAC_STK}, "median": "v6 q0.5 unchanged",
                    "rule": "industry and stock: every v6 quantile q -> q0.5 + s * (q - q0.5), s = min(r ** pow, cap) per layer (both layers narrow only), r = sqrt(w * kappa_78 ** 2 + 1 - w) (the regime_rule width ratio sigma_78 / base, same w and kappa_78 as the drawdown theory value), only where the regime width is known, else s = 1; live uses the same inputs (no learned values)"},
         "layers": {}}
    for name, r in layers.items():
        if r is None:
            continue
        lm = r6.layer_model(r["Ps"], r["out"])
        lm.update(library=f"library_{name}.csv", borrow_library="library_industry.csv" if r["P"].get("borrow") is not None else None,
                  cells={k: {"grade": c["vs_clim"]["grade"], "skill": c["vs_clim"]["skill"], "p": c["vs_clim"]["p"],
                             "evaluable": c["vs_clim"]["evaluable"], "grade_vs_v1": c["vs_v1"]["grade"], "skill_vs_v1": c["vs_v1"]["skill"],
                             "grade_vs_v6": c["vs_v6"]["grade"], "skill_vs_v6": c["vs_v6"]["skill"],
                             "grade_vs_v10": c["vs_v10"]["grade"], "skill_vs_v10": c["vs_v10"]["skill"]} for k, c in r["cells"].items()})
        lm["qscale"] = None if r.get("qscale") is None else {"last": r["qscale"]["last"], "last_date": r["qscale"]["last_date"]}   # 78판: 마지막 기준일 분위수 폭 배율(보고 — 실시간은 그날 입력으로 다시 낸다)
        m["layers"][name] = lm
    m["data"] = data_info
    return m


def now_reading(layers: dict, fr: dict) -> Optional[dict]:
    """시장의 마지막 날 읽기(보고용): 6판 실시간 경로 → BAR10·V10. 시장 층은 V78 = V10 이다."""
    lab, r6 = L78(), R6()
    r = layers.get("market")
    st = None if r is None else lab.L6.latest_state6(fr["mlp"], None, fr.get("lvix"))
    if st is None:
        return None
    libs, blibs = r6.live_libs(r, layers.get("industry"))
    f = lab.L6.forecast_live6(libs, r6.layer_model(r["Ps"], r["out"]), st, blibs)
    pbar, p10 = lab.L10.v10_live(f["q"]["V6"], f["p"]["V6"])
    num = lambda a: [None if not np.isfinite(v) else float(v) for v in a]  # noqa: E731
    return {"date": str(st["date"].date()), "dd": float(math.expm1(st["x"][0])),
            "rows": [{"h": h, "p_v10": num(p10[hi]), "dd_bar": num([pbar[hi]])[0], "p_v6": num(f["p"]["V6"][hi]), "p_v1": num(f["p"]["ENS1"][hi]),
                      "p_clim": num(f["p"]["CLIM"][hi]), "q_v6": num(f["q"]["V6"][hi])} for hi, h in enumerate(lab.HORIZONS)]}


def market_ratios(market: dict, fr: dict) -> tuple:
    """시장 층 → (정렬된 기준일, k̃, k̃*). 두 배율의 기준일 순서는 같다."""
    lab = L78()
    md, kt = lab.market_ratio(market["mq"]["date"], market["mq"]["q"], fr["mlp"])
    md2, ks = lab.market_tail_ratio(market["mq"]["date"], market["mq"]["q"], market["mq"]["p"])
    assert np.array_equal(md, md2)
    return md, kt, ks


def industry_ctx(Ps: Optional[dict], fr: dict, market: Optional[dict]) -> Optional[dict]:
    """업종 층의 국면 입력: 점마다 w(업종 일 수익·시장 로그 가격, 기준일까지)와 같은 기준일 시장 k̃(시장 층 6판 분위수·시장 과거 변동성). 하나라도 없으면 None."""
    lab = L78()
    if Ps is None or market is None or market.get("mq") is None or fr.get("ind") is None:
        return None
    P = Ps["base"]
    w = lab.share_inputs(fr["ind"], fr["mlp"], list(P["names"]), P["asset"], P["date"])
    md, kt, ks = market_ratios(market, fr)
    kr, kss = lab.ratio_at(P["date"], md, kt), lab.ratio_at(P["date"], md, ks)
    c = lab.credit_ratio(fr.get("cs"), P["date"], lab.CS_WIN, lab.CS_MIN) * lab.term_mult(fr.get("ts"), P["date"], mult=lab.TS_MULT_IND, steep=lab.TS_STEEP)   # 56판 업종 c̃
    tdi = lab.trend_down(fr["mlp"], P["date"])
    ci = lab.ip_cs(c, lab.calm_mult(tdi, lab.MKT_CALM_IND))                                     # 66판: 평온한 날 업종 c̃ 에 q = 1/1.1
    cd = lab.ip_cs(c, lab.calm_mult(tdi, lab.L64.MKT_CALM_IND))                                 # 64판(지금 판단판): 1/1.05
    return {"w": w, "kt": lab.combine_ratio(kr, kss), "kr": kr, "ks": kss, "down": "rel", "mu": "spread", "lam": lab.IND_LAM, "cs": ci, "cs_desk": cd, "cs_pow": lab.CS_POW_IND, "wreg": lab.W_REG_IND, "q_regime": True, "q_pow": lab.QW_POW_IND_NARROW, "q_cap": lab.QW_CAP_IND}


def credit_spread(smoke: bool, fr: dict) -> Optional[pd.Series]:
    """신용 스프레드 일 시계열(%p, DATA_END 까지). VM 의 FRED 캐시 data/cache/fred_BAA10Y.csv 만 읽는다(네트워크 없음). 스모크는 시장 가격의 21일 변동성으로 만든 가짜. 없으면 None."""
    if smoke:
        rm = fr["mlp"].astype(float).diff()
        return (1.5 + 60.0 * rm.rolling(21, min_periods=15).std()).dropna()
    p = PROJECT_ROOT / "data" / "cache" / f"fred_{CS_SERIES}.csv"
    if not p.exists():
        return None
    c = pd.read_csv(p, index_col=0, parse_dates=True).iloc[:, 0]
    c = pd.to_numeric(c, errors="coerce").dropna()
    c = c[c.index <= pd.Timestamp(DATA_END)]
    return c if len(c) else None


def term_spread(smoke: bool, fr: dict) -> Optional[pd.Series]:
    """장단기 금리차 일 시계열(%p, DATA_END 까지). VM 의 FRED 캐시 data/cache/fred_T10Y3M.csv 만 읽는다(네트워크 없음). 스모크는 시장 가격의 63일 변동성으로 만든 가짜(위기에 0 아래). 없으면 None."""
    if smoke:
        rm = fr["mlp"].astype(float).diff()
        v = rm.rolling(63, min_periods=40).std()
        return (0.5 - 2.0 * (v / v.median() - 1.0)).dropna()                   # 63일 변동성이 전체 중앙값의 1.25배를 넘으면 역전
    p = PROJECT_ROOT / "data" / "cache" / f"fred_{TS_SERIES}.csv"
    if not p.exists():
        return None
    t = pd.read_csv(p, index_col=0, parse_dates=True).iloc[:, 0]
    t = pd.to_numeric(t, errors="coerce").dropna()
    t = t[t.index <= pd.Timestamp(DATA_END)]
    return t if len(t) else None



def industrial_production(smoke: bool, fr: dict) -> Optional[pd.Series]:
    """산업 생산 월 시계열(INDPRO 지수, DATA_END 까지). VM 의 FRED 캐시 data/cache/fred_INDPRO.csv 만 읽는다(네트워크 없음). 스모크는 시장 가격의 달 끝 값으로 만든 가짜(시장이 1년 전보다 낮으면 h). 없으면 None."""
    if smoke:
        p = np.exp(fr["mlp"].astype(float))
        p.index = pd.DatetimeIndex(p.index)
        return p.groupby(p.index.to_period("M")).last().to_timestamp(how="start")
    p = PROJECT_ROOT / "data" / "cache" / f"fred_{IP_SERIES}.csv"
    if not p.exists():
        return None
    v = pd.read_csv(p, index_col=0, parse_dates=True).iloc[:, 0]
    v = pd.to_numeric(v, errors="coerce").dropna()
    v = v[v.index <= pd.Timestamp(DATA_END)]
    return v if len(v) else None



def sahm_rule(smoke: bool, fr: dict) -> Optional[pd.Series]:
    """실시간 삼 법칙 월 시계열(SAHMREALTIME, %p, DATA_END 까지). VM 의 FRED 캐시 data/cache/fred_SAHMREALTIME.csv 만 읽는다(네트워크 없음). 스모크는 3 × (시장 63일 변동성 / 중앙값 − 1)의 달 끝 값으로 만든 가짜. 없으면 None."""
    if smoke:
        rm = fr["mlp"].astype(float).diff()
        v = rm.rolling(63, min_periods=40).std()
        v = (3.0 * (v / v.median() - 1.0)).dropna()                              # 63일 변동성이 중앙값의 1.17배를 넘으면 0.5
        v.index = pd.DatetimeIndex(v.index)
        return v.groupby(v.index.to_period("M")).last().to_timestamp(how="start")
    p = PROJECT_ROOT / "data" / "cache" / f"fred_{SAHM_SERIES}.csv"
    if not p.exists():
        return None
    v = pd.read_csv(p, index_col=0, parse_dates=True).iloc[:, 0]
    v = pd.to_numeric(v, errors="coerce").dropna()
    v = v[v.index <= pd.Timestamp(DATA_END)]
    return v if len(v) else None


def stock_returns(smoke: bool, names: list) -> tuple:
    """종목 일 단순 수익 표(열 = 종목)와 종목 층 시장(SPY) 로그 가격 — 2판 stock_points 와 같은 자료·같은 달력·같은 채움(국면 입력 w 에만 쓴다)."""
    lab, r1 = L78(), R1()
    if smoke:
        m, assets = lab.V.synthetic_panel(n_assets=14, n_days=6400, seed=11)
        return pd.DataFrame({k: np.expm1(assets[k].diff()) for k in names if k in assets}), m
    from core import market_data as md

    spy = r1._adj(md._load_store(md._store_path("SPY", "1d")))
    if spy is None or spy.dropna().empty:
        return None, None
    spy = spy.dropna()
    spy = spy[spy.index <= DATA_END]
    cal = spy.index[spy.index >= "1995-01-01"]
    mlp = np.log(spy.reindex(cal))
    cols = {}
    for t in names:
        st = r1._adj(md._load_store(md._store_path(t, "1d")))
        if st is None or st.dropna().empty:
            continue
        cols[t] = np.expm1(np.log(st.reindex(cal).ffill(limit=r1.STOCK_FFILL)).diff()).astype(np.float32)
    return pd.DataFrame(cols, index=cal), mlp


def stock_ctx(Ps: Optional[dict], smoke: bool, market: Optional[dict], fr: dict) -> Optional[dict]:
    """종목 층의 국면 입력: 점마다 w(종목·SPY 일 수익, 기준일까지)와 기준일 이전 31일 안의 가장 최근 시장 기준일 k̃, down = True(63일 바탕 = 아래쪽 반폭). 하나라도 없으면 None."""
    lab = L78()
    if Ps is None or market is None or market.get("mq") is None:
        return None
    P = Ps["base"]
    ret, smlp = stock_returns(smoke, list(P["names"]))
    if ret is None or smlp is None:
        return None
    w = lab.share_inputs(ret, smlp, list(P["names"]), P["asset"], P["date"])
    tau = lab.own_mult(lab.own_trend(ret, list(P["names"]), P["asset"], P["date"]), lab.OWN_MULT_STK) if lab.OWN_TREND_ON else None   # 61판(멈춤): 종목 자기 추세 배율 — 66판은 끔
    del ret
    md, kt, ks = market_ratios(market, fr)
    kr, kss = lab.ratio_asof(P["date"], md, kt), lab.ratio_asof(P["date"], md, ks)
    c0 = lab.credit_ratio(fr.get("cs"), P["date"], lab.CS_WIN_STK, lab.CS_MIN_STK)
    g = lab.term_mult(fr.get("ts"), P["date"], mult=lab.TS_MULT_STK, steep=lab.TS_STEEP)       # 53판 g
    h = lab.ip_mult(fr.get("ip"), P["date"], mult=lab.IP_MULT_STK)
    td = lab.trend_down(smlp, P["date"])                                                         # 59판: SPY 추세가 꺾였나
    gt = lab.trend_confirm(g, td) if lab.TS_TREND_STK else g                                     # 60판(멈춤): g 도 추세가 꺾인 날만 — 66판은 끔
    c59 = lab.ip_cs(c0 * g, lab.trend_confirm(h, td))                                            # 59판
    cg = lab.ip_cs(c0 * gt, lab.trend_confirm(h, td)) if tau is None else lab.ip_cs(lab.ip_cs(c0 * gt, lab.trend_confirm(h, td)), tau)   # 59판 c̃·g·h(τ 는 끔)
    cg = lab.ip_cs(cg, lab.trend_confirm(np.full(len(td), lab.MKT_TREND_STK), td))                  # 62판(멈춤): 꺾인 날 m — 66판은 1
    return {"w": w, "kt": lab.combine_ratio(kr, kss), "kr": kr, "ks": kss, "down": True, "mu": "own", "cs": lab.ip_cs(cg, lab.calm_mult(td, lab.MKT_CALM_STK)), "cs_desk": lab.ip_cs(c59, lab.calm_mult(td, lab.L64.MKT_CALM_STK)), "cs_pow": lab.CS_POW_STK, "wreg": lab.W_REG_STK, "q_regime": True, "q_pow": lab.QW_POW_STK_LO2, "q_cap": lab.QW_CAP_STK, "q_hi_frac": lab.QW_HI_FRAC_STK}


def run(smoke: bool, ckpt: Optional[Path] = None) -> tuple:
    lab = L78()
    fr, sets, data_info = R6().build_points(smoke)
    sp = (sets.get("stock") or {}).get("base")
    if sp is not None:                                                        # 69판: 종목 판정 점의 종목별 개수(보고 — 재현 어긋남을 가리려고)
        cnt = np.bincount(np.asarray(sp["asset"], dtype=np.int64), minlength=len(sp["names"]))
        data_info = dict(data_info, stock_points={"n": int(cnt.sum()), "n_assets": int((cnt > 0).sum()), "by_asset": {str(n): int(c) for n, c in zip(sp["names"], cnt) if c}})
    fr["cs"] = credit_spread(smoke, fr)                                       # 66판
    cs = fr["cs"]
    fr["ts"] = term_spread(smoke, fr)                                         # 66판
    ts = fr["ts"]
    fr["ip"] = industrial_production(smoke, fr)                               # 66판(종목)
    ip = fr["ip"]
    fr["sahm"] = sahm_rule(smoke, fr)                                         # 55판(업종 — 56판부터 쓰지 않음, 자료 정보에만)
    sm = fr["sahm"]
    data_info = dict(data_info, sahm={"series": SAHM_SERIES, "source": "FRED (VM cache)" if not smoke else "synthetic", "n": 0 if sm is None else int(len(sm)),
                                      "first": None if sm is None else str(sm.index[0].date()), "last": None if sm is None else str(sm.index[-1].date())})
    data_info = dict(data_info, industrial={"series": IP_SERIES, "source": "FRED (VM cache)" if not smoke else "synthetic", "n": 0 if ip is None else int(len(ip)),
                                            "first": None if ip is None else str(ip.index[0].date()), "last": None if ip is None else str(ip.index[-1].date())})
    data_info = dict(data_info, term={"series": TS_SERIES, "source": "FRED (VM cache)" if not smoke else "synthetic", "n": 0 if ts is None else int(len(ts)),
                                      "first": None if ts is None else str(ts.index[0].date()), "last": None if ts is None else str(ts.index[-1].date())})
    data_info = dict(data_info, credit={"series": CS_SERIES, "source": "FRED (VM cache)" if not smoke else "synthetic", "n": 0 if cs is None else int(len(cs)),
                                        "first": None if cs is None else str(cs.index[0].date()), "last": None if cs is None else str(cs.index[-1].date())})
    layers = {}
    for name in LAYERS:
        ctx = (industry_ctx(sets[name], fr, layers.get("market")) if name == "industry" else
               stock_ctx(sets[name], smoke, layers.get("market"), fr) if name == "stock" else None)
        layers[name] = run_layer(name, sets[name], ckpt, smoke, ctx)
    verdicts = verdicts_of(layers)
    summary = {k: (f"{v['label']} · 등급 {v['grade']}" + ("" if v["label"] == "NOT_EVALUABLE" else
                                                         f" · 1판 대비 기량 {v['skill']:+.3f} · p {v['p']:.4f} · 6판 대비 {v['skill_vs_v6']:+.3f}"))
               for k, v in verdicts.items()}
    meta = lambda r: {"n_points": int(len(r["P"]["date"])), "n_assets": len(r["P"]["names"]), "calibrate": bool(r["out"]["calibrate"]),  # noqa: E731
                      "dd_harx": bool(r["out"]["dd_harx"]), "first_origin": str(r["P"]["date"][0]), "last_origin": str(r["P"]["date"][-1]),
                      "dd": r["dd"], "regime": r["regime"], "holdout": r["holdout"], "desk_holdout": r.get("desk_holdout"), "qscale": r.get("qscale"), "qloss": r.get("qloss"), "qside": r.get("qside")}
    for n, r in layers.items():
        if r is not None:
            r["name"] = n
    desk = {n: r["desk"] for n, r in layers.items() if r is not None and r.get("desk") is not None}
    res = {"study": STUDY, "rules_version": RULES_VERSION, "lab_version": lab.LAB_VERSION, "smoke": smoke, "data_end": DATA_END,
           "judged_end": JUDGED_END, "family": {"keys": [k for k, _, _ in FAMILY], "alpha": ALPHA, "alpha_expr": "0.05/8"},
           "verdicts": verdicts, "switch_advice": switch_advice(verdicts, desk or None, {n: (r["holdout"], r.get("desk_holdout")) for n, r in layers.items() if r is not None}), "desk": {"study": DESK_STUDY, "cells": desk}, "summary": summary, "data": data_info, "limits": LIMITS,
           "layers": {n: None if r is None else meta(r) for n, r in layers.items()},
           "cells": {n: None if r is None else {"cells": r["cells"]} for n, r in layers.items()},
           "now": now_reading(layers, fr)}
    return res, layers, model_of(layers, data_info, smoke)


# ---------------------------------------------------------------- 보고서
def report(res: dict) -> str:
    lab, r1 = L78(), R1()
    _f, _pct, KN, LN = r1._f, r1._pct, r1.KIND_NAMES, r1.LAYER_NAMES
    adv = res["switch_advice"]
    yn = lambda b: "제안함" if b else "제안하지 않음"  # noqa: E731
    cmp = lambda d, g=True: f"{_f(d['skill'])} ({_f(d['p'], '{:.3f}')}" + (f", {d['grade']})" if g else ")")  # noqa: E731
    pp = lambda x: _f(x, "{:.1%}")  # noqa: E731
    out = [f"# {STUDY} — 판단 엔진 78판: 77판(지금 판단판) 위에서 종목 아래쪽 좁히기 세기 2.0(위쪽은 좁히지 않음)(V78) 대 1판 앙상블", ""]
    if res["smoke"]:
        out += ["**스모크(가짜 자료) 실행 — 숫자에 뜻이 없다.**", ""]
    out += ["## 한눈에", "",
            f"- 무엇을 했나: 6판을 같은 실행에서 그대로 다시 돌고 10판을 만든 뒤, 업종·종목 층의 15% 낙폭 확률은 65판 = 77판(지금 판단판) 그대로 **로짓 평균 σ((1 − w_r)·logit 6판 + w_r·logit REG78), w_r = 44판 고정 업종 {lab.W_REG_IND:g} · 종목 {lab.W_REG_STK:g}**(국면 입력이 없는 점은 확률 평균, 그 뒤 기간 누적 최댓값)이고, **78판: 종목 아래쪽(q0.1·q0.25) 좁히기 세기를 한 번 더 올렸다(77판 지수 {lab.QW_POW_STK_LO:g} → {lab.QW_POW_STK_LO2:g}), 위쪽(q0.75·q0.9)은 76·77판처럼 좁히지 않는다(s ** {lab.QW_HI_FRAC_STK:g} = 1); 업종은 77판 그대로 대칭 s; s 는 업종 min((w·κ_78² + 1 − w)^{lab.QW_POW_IND_NARROW / 2:g}, {lab.QW_CAP_IND:g}), 종목 min((w·κ_78² + 1 − w)^{lab.QW_POW_STK_LO2 / 2:g}, {lab.QW_CAP_STK:g}) 이다**(q' = q0.5 + s·(q − q0.5), 낙폭 이론값과 같은 w·κ_78, 국면 입력을 아는 점만, 중앙값은 6판 그대로 — V78). "
            f"REG78 은 10판 BAR10 과 같은 닫힌 식을 **분산 두 갈래 혼합 정규로 섞어**(폭 σ·c_저 무게 {1 - lab.TAIL_PI:.1f}, σ·c_고 무게 {lab.TAIL_PI:.1f}, 평균 분산 σ², 초과 첨도 **{lab.TAIL_K21}·√(21/h)**(32판은 21/h), **두 갈래 폭에 a_h 를 곱해 혼합의 10~90% 분위수 폭 = 6판 폭**) 폭 σ_78 = σ_바탕·√(w·κ² + 1 − w), **κ = clip(k̃·k̃*, {lab.K_LO}, {lab.K_HI})** 를 넣는다(κ 를 모르면 κ = 1 — 35판) — k̃* 는 시장 V10 낙폭 확률을 내는 폭 / 시장 6판 폭을 직전 기준일 중앙값으로 나눈 값(모르면 1) — **표류 μ = 업종 m + {lab.IND_LAM:g}·(자기 μ − m), 종목 자기 μ, m = 같은 기준일 같은 층 6판 중앙값들의 중앙값**(기간마다, 그날 아는 자산 {lab.REL_MIN}개 미만이면 자기 μ; 35판은 두 층 자기 μ, 36판은 m, 37판은 두 층 배율 {lab.DRIFT_LAM:g}, 38판은 업종 3; 6판 성분은 자기 μ) — **κ_78 = clip(κ · c̃^p, {lab.K_LO}, {lab.K_HI}), p = 업종 {lab.CS_POW_IND:g} · 종목 {lab.CS_POW_STK:g}(41판 그대로, 42판 1.5·2), c̃ = clip(신용 스프레드 BAA10Y / 직전 창 중앙값, {lab.K_LO}, {lab.K_HI}), 창 = 업종 {lab.CS_WIN}일 · 종목 {lab.CS_WIN_STK}일**(66판, {lab.CS_ASOF}일 안의 가장 최근 값, 모르면 κ 그대로 — 1986 이전; 39판 ρ_v 는 버림) — **56판까지: 업종 층 c̃ 에 실업 배율 s = {lab.SAHM_MULT_IND:g}(쓰지 않음 — 55판 멈춤) 를 곱한다(기준일에 아는 가장 최근 달의 실시간 삼 법칙 SAHMREALTIME ≥ {lab.SAHM_THR:g} 이고 {lab.SAHM_RISE}달 전보다 큼, m 월은 m+2 월 1일부터 안다; 아니면 1, 1960 이전 모름 = 1)** — **65판: 업종·종목 시장 평온 배율 q = {lab.MKT_CALM_IND:.4f}·{lab.MKT_CALM_STK:.4f} — 그날 SPY 로그 종가 ≥ 직전 {lab.TREND_WIN} 거래일 평균이면 q, 아니면 1(모르면 1; 63판은 종목만, 64판은 두 층 1/1.05; 62판 꺾인 날 m 과 61판 종목 자기 추세는 멈춤으로 끔); 종목 실물 배율 h = {lab.IP_MULT_STK:g} 는 59판처럼 시장 추세가 꺾인 날만 — 그날 SPY 로그 종가 < 직전 {lab.TREND_WIN} 거래일 평균, 아니면 1(금리차 배율 g 는 늘 — 60판 추세 확인은 멈춤; 58판은 h 를 신용 스프레드 비율 c̃ ≥ {lab.IP_CONFIRM_CS:g} 인 날만); 업종 h = {lab.IP_MULT_IND:g}(쓰지 않음 — 54·57판 멈춤)(54판 실물 배율 h: 기준일에 아는 가장 최근 달의 산업 생산 INDPRO 12개월 로그 변화 < 0, m 월은 m+2 월 1일부터 안다), 아니면 1(모르면 1; h > 1 이면 c̃ 를 모르는 점도 1·h)** — **53판(지금 판단판): c̃ 에 금리차 배율 g 를 곱한다, g = 업종 {lab.TS_MULT_IND:g}(쓰지 않음 — 52판 멈춤) · 종목 {lab.TS_MULT_STK:g}(장단기 금리차 T10Y3M 이 기준일까지 직전 {lab.TS_WIN}일 안에 한 번이라도 0 아래였고 그날 값은 0 이상 — 역전 뒤 다시 가팔라짐), 아니면 1(모르면 1 — 1982 이전; 50·51판은 역전 중에도 g)** — **바탕은 63일 폭 × √(h/63)** — 63일 폭은 업종 6판 대칭 폭 (q0.9 − q0.1)/(2·z0.9) × **ρ_rel(아래쪽 반폭 / 대칭 폭을 같은 기준일 업종 중앙값으로 나눈 값, 0.5~2)**, 종목 6판 아래쪽 반폭 (q0.5 − q0.1)/z0.9, w 는 기준일까지 {lab.BETA_WIN}일 업종·시장 일 로그 수익의 결정 계수, "
            f"k = 같은 기준일 시장 층 6판 폭 / (√h·시장 과거 변동성 exp((ln s{lab.HIST_SHORT} + ln s{lab.HIST_LONG})/2)), k̃ = k / 직전 시장 기준일 {lab.NORM_WIN}개의 k 중앙값"
            f"({lab.K_LO}~{lab.K_HI} 로 자름). 업종은 같은 기준일 k̃, 종목은 기준일 이전 {lab.ASOF_DAYS}일 안의 가장 최근 시장 기준일 k̃(종목 w 는 SPY 대비). "
            "배우는 값이 없다. 입력을 모르면 BAR10·6판 분위수. 시장 층은 V78 = V10.",
            "- 비교 대상: 1판 앙상블(ENS1, 판정), 10판(권함 기준, 지금 판단판), 6판·BAR10·5판·3판(보고) — 모두 같은 실행 안에서 원래 규칙 그대로 다시 계산.",
            f"- 판정 8개(유의수준 0.05/8 = {ALPHA:.5f}).",
            f"- 판단판 교체 제안 기준(미리 고정, 자동 반영 아님): {adv['rule']} → **{yn(adv['propose_switch'])}** "
            f"(통과 {adv['n_pass']}/{adv['n_judged']}, 가장 나쁜 열쇠 {_f(adv['worst_skill_vs_v1'])}).",
            f"- 10판보다 78판을 권하는 기준(미리 고정): {adv['rule_prefer']} → **{'78판을 권함' if adv['prefer_v78_over_v10'] else '78판을 권하지 않음'}** "
            f"(10판 통과 {adv['n_pass_v10']}/{adv['n_judged']}, 6판 {adv['n_pass_v6']}, 5판 {adv['n_pass_v5']}, 3판 {adv['n_pass_v3']}, "
            f"10판 대비 기량 평균 {_f(adv['mean_skill_vs_v10'])}, 가장 나쁜 열쇠 {_f(adv['worst_skill_vs_v10'])}; 6판 대비 평균 {_f(adv['mean_skill_vs_v6'])}, "
            f"가장 나쁜 {_f(adv['worst_skill_vs_v6'])}).",
            f"- 지금 판단판({adv['desk_study']}, 같은 6판 걸음·같은 점에서 국면 입력만 바꿔 다시 계산)과 견줌(미리 고정): {adv['rule_desk']} → **{'판단판 교체' if adv['auto_switch'] else '교체하지 않음'}** "
            f"(판단판 10판 대비 평균 {_f(adv['mean_skill_vs_v10_desk'])}, 78판 {_f(adv['mean_skill_vs_v10'])}, 멈춤 층 {', '.join(adv['stop_layers']) or '없음'}).",
            f"- 표본 밖 멈춤(66판부터, 미리 고정): {adv.get('rule_holdout', '')} → 멈춤 층 {', '.join(adv.get('holdout_stop_layers') or []) or '없음'}.",
            "- 분위수 폭 배율 s(기간마다 판정 기간 평균 · 시대별 평균 · 1.1 넘음 / 0.9 아래 비율 · 마지막 기준일): " + " / ".join(
                f"{nm} " + ", ".join(f"{h}일 {_w((qc.get('mean') or {}).get(h))} · " + " ".join(f"{e} {_w(x)}" for e, x in ((qc.get('by_era') or {}).get(h) or {}).items()) + f" · {_f((qc.get('wide') or {}).get(h), '{:.0%}')} / {_f((qc.get('narrow') or {}).get(h), '{:.0%}')} · {_w((qc.get('last') or {}).get(h))}" for h in ("21", "63", "126", "252"))
                for nm, qc in (((n, (res["layers"].get(n) or {}).get("qscale")) for n in ("industry", "stock"))) if qc) + ".",
            "- 80% 구간 적중(63일, 판정 기간, 6판 → 78판; 전체 · 거친 때 s > 1 · 잔잔한 때 s < 1): " + " / ".join(
                f"{nm} " + ", ".join(f"{part} {_f(c.get('v6'), '{:.1%}')} → {_f(c.get('v78'), '{:.1%}')} (n {c.get('n')})" for part, c in (((qc.get('cover80') or {}).get("63") or {}).items()))
                for nm, qc in (((n, (res["layers"].get(n) or {}).get("qscale")) for n in ("industry", "stock"))) if qc) + ".", "",
            "- 수익 분포 63일 핀볼 기량(보고만, 판정 기간; 거친 때 r > 1 · 잔잔한 때 r < 1 · 국면 모름): " + " / ".join(
                f"{nm} " + ", ".join(f"{part} n {c.get('n')} 후보 대 10판 {_f(c.get('cand_vs_v10'))} · 판단판 대 10판 {_f(c.get('desk_vs_v10'))} · 후보 대 판단판 {_f(c.get('cand_vs_desk'))}" for part, c in ql.items())
                for nm, ql in (((n, (res["layers"].get(n) or {}).get("qloss")) for n in ("industry", "stock"))) if ql) + ".", "",
            "- 수익 분포 63일 핀볼 아래쪽(q0.1·q0.25)·위쪽(q0.75·q0.9) 기량(보고만, 판정 기간; 후보 대 10판 · 판단판 대 10판 · 후보 대 판단판): " + " / ".join(
                f"{nm} " + ", ".join(f"{part} n {c.get('n')} " + " ".join(f"{sd} {_f((c.get(sd) or {}).get('cand_vs_v10'))} · {_f((c.get(sd) or {}).get('desk_vs_v10'))} · {_f((c.get(sd) or {}).get('cand_vs_desk'))}" for sd in ("lower", "upper")) for part, c in qs_.items())
                for nm, qs_ in (((n, (res["layers"].get(n) or {}).get("qside")) for n in ("industry", "stock"))) if qs_) + ".", "",
            "## 판정 (V78 대 1판)", "",
            "| 열쇠 | 층 | 칸 | 판정 | 1판 대비 기량 | p | 시대별 | 10판 대비 기량 (p, 등급) | 10판 판정 · 1판 대비 | 6판 대비 | 6판 판정 · 1판 대비 (p) | BAR10 대비 | 5판 · 3판 판정 |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, v in res["verdicts"].items():
        h, kind = v["cell"].split(":")
        eras = " · ".join(f"{n} {_f(s)}" for n, s in (v.get("eras") or {}).items()) or "—"
        out.append(f"| {k} | {LN[v['layer']]} | {h}일 {KN[kind]} | {v['label']} | {_f(v.get('skill'))} | {_f(v.get('p'), '{:.4f}')} | {eras} | "
                   f"{_f(v.get('skill_vs_v10'))} ({_f(v.get('p_vs_v10'), '{:.3f}')}, {v.get('grade_vs_v10', '—')}) | "
                   f"{v.get('v10_label', '—')} · {_f(v.get('v10_skill_vs_v1'))} | {_f(v.get('skill_vs_v6'))} | "
                   f"{v.get('v6_label', '—')} · {_f(v.get('v6_skill_vs_v1'))} ({_f(v.get('v6_p_vs_v1'), '{:.4f}')}) | "
                   f"{_f(v.get('skill_vs_bar'))} | {v.get('v5_label', '—')} · {v.get('v3_label', '—')} |")
    out += ["", "기량 = 1 − 손실(78판)/손실(비교 대상). 양수면 78판이 더 잘 맞혔다. 업종·종목 낙폭(65판)과 수익 분포(68·78판 폭 배율)가 아닌 칸은 정의상 10판과 같다.", ""]
    for name in LAYERS:
        r = res["layers"].get(name)
        cs = (res.get("cells") or {}).get(name)
        out += [f"## {LN[name]} 층", ""]
        if r is None or cs is None:
            out += ["평가 불가 — 자료 없음", ""]
            continue
        out += [f"점 {r['n_points']:,}개 · 자산 {r['n_assets']}개 · 기준일 {r['first_origin']} ~ {r['last_origin']}", "",
                "| 기간 | 78판 등급(대 평균) | 기량 | 78판 대 1판 (p, 등급) | 78판 대 10판 (p, 등급) | 78판 대 6판 (p, 등급) | 78판 대 BAR10 | REG78 대 BAR10 (p) | 10판 대 1판 | 2024-10~ 대 1판 / 대 6판 / 대 10판(보고) |",
                "|---|---|---|---|---|---|---|---|---|---|"]
        for key, c in cs["cells"].items():
            h, kind = key.split(":")
            if kind != "dd15":
                continue
            ho = (r["holdout"] or {}).get(key) or {}
            out.append(f"| {h}일 | {c['vs_clim']['grade']} | {_f(c['vs_clim']['skill'])} | {cmp(c['vs_v1'])} | {cmp(c['vs_v10'])} | {cmp(c['vs_v6'])} | "
                       f"{_f(c['vs_bar']['skill'])} | {cmp(c['reg_vs_bar'], False)} | {_f(c['v10_vs_v1']['skill'])} | "
                       f"{_f(ho.get('skill_vs_v1'))} / {_f(ho.get('skill_vs_v6'))} / {_f(ho.get('skill_vs_v10'))} (n {ho.get('n_points', 0)}) |")
        out += ["", "(15% 이상 빠질 확률 칸만 싣는다 — 다른 칸은 10판과 같다. 전체는 cells_<층>.json.)", ""]
        fx = r.get("regime") or {}
        if fx:
            eras_n = list(next(iter(fx.values()))["by_era"])
            cell = lambda x: (f"{pp(x.get('regime_share'))} (κ 앎 {pp(x.get('kt_share'))}) · w {_f(x.get('w'), '{:.2f}')} · κ {_f(x.get('kt'), '{:.2f}')} ({pp(x.get('kt_hi'))}↑ {pp(x.get('kt_lo'))}↓) · "  # noqa: E731
                              f"{pp(x.get('sigma_r'))} / {pp(x.get('sigma_v6'))} / {pp(x.get('realized'))} · 아래/대칭 {_f(x.get('down_ratio'), '{:.2f}')} · 바탕/대칭 {_f(x.get('base_ratio'), '{:.2f}')} · "
                              f"k̃* {pp(x.get('ks_share'))} 앎, 평균 {_f(x.get('ks'), '{:.2f}')} ({pp(x.get('ks_hi'))}↑ {pp(x.get('ks_lo'))}↓), k̃ 평균 {_f(x.get('kr'), '{:.2f}')}, 상관 {_f(x.get('corr_kr_ks'), '{:.2f}')} · "
                              f"μ 바뀐 점 {pp(x.get('mu_moved'))}, |μ − 자기 μ| {pp(x.get('mu_gap'))} · 신용 c̃ {pp(x.get('cs_share'))} 앎, 평균 {_f(x.get('cs'), '{:.2f}')} ({pp(x.get('cs_hi'))}↑ {pp(x.get('cs_lo'))}↓)")
            out += ["국면 입력(판정 기간): 이론값 폭을 낸 점의 비율(κ 를 아는 비율) · w 평균 · κ 평균 (κ ≥ 1.2 · ≤ 0.8 인 점의 비율) · σ_78 / 6판 대칭 σ / 실현 로그 수익 크기(√평균 제곱) · 아래쪽 반폭 / 대칭 폭 평균 · 66판 바탕 / 6판 대칭 폭 평균 · k̃* 를 아는 비율·평균(≥ 1.2 · ≤ 0.8 비율)·k̃ 평균·k̃ 와 k̃* 의 상관 · 이론값 μ 가 자기 μ 와 달라진 점의 비율·자기 μ 와의 차 평균 · 신용 스프레드 배율 c̃ 를 아는 비율·평균(≥ 1.2 · ≤ 0.8 인 점의 비율)", "",
                    "| 기간 | 전체 | " + " | ".join(eras_n) + " |", "|---|---|" + "---|" * len(eras_n)]
            for h, d in fx.items():
                out.append(f"| {h}일 | {cell(d)} | " + " | ".join(cell(d['by_era'][e]) if e in d["by_era"] else "—" for e in eras_n) + " |")
            out.append("")
        dd = r.get("dd") or {}
        if dd:
            eras_n = list(next(iter(dd.values()))["by_era"])
            out += ["낙폭 확률의 눈금(판정 기간, 결과를 아는 점): 실제 빈도 / 6판 / BAR10 / REG78 / V10 / V78", "",
                    "| 기간 | 전체 | " + " | ".join(eras_n) + " |", "|---|---|" + "---|" * len(eras_n)]
            cell = lambda x: " / ".join(pp(x.get(k)) for k in ("rate", "V6", "BAR10", "REG78", "V10", "V78"))  # noqa: E731
            for h, d in dd.items():
                out.append(f"| {h}일 | {cell(d)} | " + " | ".join(cell(d['by_era'][e]) if e in d["by_era"] else "—" for e in eras_n) + " |")
            out.append("")
    now = res.get("now")
    if now:
        out += ["## 시장의 지금 읽기 (설명용, 추천 아님)", "", f"기준일 {now['date']} · 1년 고점 대비 {_pct(now['dd'])}", "",
                "| 기간 | 오를 확률 6판 / 1판 | 15% 이상 빠질 확률 10판(= 78판) / BAR10 / 6판 / 1판 / 평균 | 80% 구간 6판 |", "|---|---|---|---|"]
        for row in now["rows"]:
            band = lambda q: "—" if q[0] is None or q[4] is None else f"{_pct(math.expm1(q[0]))} ~ {_pct(math.expm1(q[4]))}"  # noqa: E731
            out.append(f"| {row['h']}일 | " + " / ".join(_f(row[k][0], "{:.0%}") for k in ("p_v6", "p_v1")) + " | " +
                       " / ".join([_f(row["p_v10"][1], "{:.0%}"), _f(row["dd_bar"], "{:.0%}")] +
                                  [_f(row[k][1], "{:.0%}") for k in ("p_v6", "p_v1", "p_clim")]) + f" | {band(row['q_v6'])} |")
        out.append("")
    out += ["## 한계", ""] + [f"- {x}" for x in res["limits"]] + ["", "## 자료", "", "```", json.dumps(res["data"], ensure_ascii=False, indent=1), "```", ""]
    return "\n".join(out)


def _dump(path: Path, obj) -> None:
    """작은 JSON(실행기는 256KB 넘는 파일을 저장소에 올리지 않는다)."""
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--checkpoint", required=True)
    p.add_argument("--smoke", action="store_true")
    a = p.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    Path(a.checkpoint).mkdir(parents=True, exist_ok=True)
    global CLOCK
    night = NIGHT()
    CLOCK = None if a.smoke else night.Clock()
    if not a.smoke:
        night.govern()
        log(f"코어 {night.cores_at(time.time())}개로 시작(늘 1개, KST 0~8시 2개까지)")
    try:
        _check(LOAD_SECONDS, "자료 읽기")
        res, layers, model = run(a.smoke, Path(a.checkpoint))
    except night.Paused as e:
        log(f"멈춤 — {e}")
        return night.EXIT_PAUSED
    clean = R1()._clean
    res, model = clean(res), clean(model)
    lab = L78()
    for name in LAYERS:
        r = layers.get(name)
        df = pd.DataFrame(columns=["dd"]) if r is None else lab.L6.export_library6(r["Ps"]["short"])
        df.to_csv(out / f"library_{name}.csv", index=False)
    cells = res.pop("cells")
    for name in LAYERS:
        _dump(out / f"cells_{name}.json", cells.get(name))
    (out / "REPORT.md").write_text(report(dict(res, cells=cells)), encoding="utf-8")
    _dump(out / "model.json", model)
    _dump(out / "results.json", res)
    print(json.dumps(res["summary"], ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
