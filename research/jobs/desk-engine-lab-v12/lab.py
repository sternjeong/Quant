"""판단 엔진 공용 코드 12판 (desk-engine-lab-v12) — 10판 낙폭 확률 위에 '같은 날 12-1개월 모멘텀 순위'로 시장 초과 확률을 고정 폭만큼 기울인다(배우는 값 없음).

규칙은 SPEC.md 에 고정되어 있다(결과를 보기 전에 고정 — 바꾸려면 새 id). 6·10·11판 파일은 고치지 않고 그대로 불러 쓴다:
  1) 걸어 나가기·비교 모형은 6판, BAR10·V10 은 10판, BAR11·V11 은 11판 그대로(extend11)
  2) mom_rank   : 점마다 6판 입력 'mom'(12-1개월 수익 / 252일 변동성)의 같은 날 순위 u = (순위 − 0.5)/개수
  3) beat_tilt  : 시장 초과 확률 p → p + K[층] · √(h/63) · (u − 0.5), [0, 1] 로 자른다. K 는 문헌 크기에서 미리 정한 고정값
  4) V12 = 10판(V10) 확률에서 시장 초과 확률만 기울인 것. 분위수·오를 확률·낙폭 확률은 10판 그대로
  5) extend12, score_layer12, beat_stats12, v12_live
numpy·pandas 만 쓴다. 주문·엔진과 연결되어 있지 않다.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

LAB_VERSION = "desk-engine-lab/v12"
K_TILT = {"market": 0.0, "industry": 0.08, "stock": 0.05}     # 63일에서 순위 1 단위당 시장 초과 확률 이동(끝 순위 ±K/2). 문헌 크기에서 정함, 이 자료로 맞추지 않는다
H_REF = 63.0                                                   # 이동 폭은 √(h/63) 배(기대 초과 수익 ∝ h, 퍼짐 ∝ √h)
QUINTILES = 5
_HERE = Path(__file__).resolve().parent


def v11():
    """11판 lab 모듈(고치지 않는다)."""
    name = "desk_engine_lab_v11"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, _HERE.parent / "desk-engine-lab-v11" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


L11 = v11()
L10, L6, L3, L2, V = L11.L10, L11.L6, L11.L3, L11.L2, L11.V
HORIZONS, TAUS, EVENTS, KINDS, H = V.HORIZONS, V.TAUS, V.EVENTS, V.KINDS, V.H
MODELS12 = L11.MODELS11 + ("V12",)
M12 = len(MODELS12)
I_V12 = M12 - 1
(I_CLIM, I_ENS1, I_HAR, I_V3, I_HARX5, I_ENS5, I_V3X5, I_V5, I_HARX6, I_ENS6, I_V3X6, I_V6) = range(L6.M6)
I_BAR10, I_V10, I_BAR11, I_V11 = L11.I_BAR10, L11.I_V10, L11.I_BAR11, L11.I_V11
walk_one, walk_tags, merge6, variants, extended_frames6 = L6.walk_one, L6.walk_tags, L6.merge6, L6.variants, L6.extended_frames6
I_DD = L10.I_DD
I_BEAT = EVENTS.index("beat")
_SCALE = np.sqrt(np.asarray(HORIZONS, float) / H_REF)


# ---------------------------------------------------------------- 1) 모멘텀 순위·기울이기
def mom_rank(P: dict) -> np.ndarray:
    """점마다 같은 날 자산들 사이의 'mom' 순위 (순위 − 0.5)/개수. 입력에 mom 이 없으면 nan."""
    feats = tuple(P.get("feats") or ())
    if "mom" not in feats:
        return np.full(len(P["date"]), np.nan)
    j = feats.index("mom")
    return L3.xs_ranks_nan(P["date"], np.asarray(P["X"], float)[:, j:j + 1])[:, 0]


def beat_tilt(p: np.ndarray, u: np.ndarray, k: float) -> np.ndarray:
    """p[..., 기간] 시장 초과 확률, u[...] 순위 → p + k·√(h/63)·(u − 0.5), [0, 1] 로 자른다. p 나 u 를 모르면 p 그대로."""
    p = np.asarray(p, float)
    u = np.asarray(u, float)[..., None]
    t = np.clip(p + k * _SCALE * (u - 0.5), 0.0, 1.0)
    return np.where(np.isfinite(p) & np.isfinite(u), t, p)


# ---------------------------------------------------------------- 2) 비교 모형 + V12
def extend12(out: dict, P: dict, layer: str) -> dict:
    """11판 extend11(BAR10·V10·BAR11·V11) + V12(10판 확률에서 시장 초과만 기울임, 분위수는 6판)."""
    o = L11.extend11(out, P)
    fp12 = o["FP"][:, I_V10].astype(float)
    k = K_TILT[layer]
    if k:
        fp12[:, :, I_BEAT] = beat_tilt(fp12[:, :, I_BEAT], mom_rank(P), k)
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])
    six = slice(I_V6, I_V6 + 1)
    o["FQ"] = np.concatenate([o["FQ"], out["FQ"][:, six]], axis=1)
    o["LQ"] = np.concatenate([o["LQ"], out["LQ"][:, six]], axis=1)
    o["FP"] = np.concatenate([o["FP"], fp12[:, None].astype(np.float32)], axis=1)
    o["LB"] = np.concatenate([o["LB"], ((fp12 - truth) ** 2)[:, None]], axis=1)
    return o


def beat_stats12(P: dict, out: dict, eras: list, judged_end: str) -> dict:
    """시장 초과 칸마다(판정 기간, 결과를 아는 점): 모멘텀 순위 5분위별 실제 빈도와 6판·V12 평균 확률(전체),
    시대별 위 5분위 − 아래 5분위 실제 빈도 차(모멘텀이 맞았나)."""
    res = {}
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])[:, :, I_BEAT]
    u = mom_rank(P)
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    fp = out["FP"][:, :, :, I_BEAT].astype(float)
    r = lambda x: None if not np.isfinite(x) else round(float(x), 4)  # noqa: E731
    qbin = np.full(len(u), -1)
    fin = np.isfinite(u)
    qbin[fin] = np.minimum((u[fin] * QUINTILES).astype(int), QUINTILES - 1)
    for hi, h in enumerate(HORIZONS):
        ok = (np.isfinite(truth[:, hi]) & np.isfinite(fp[:, I_V12, hi]) & np.isfinite(u) & (P["END"][:, hi] <= np.datetime64(judged_end))
              & (P["date"] >= first) & (P["date"] <= last))
        if not ok.any():
            continue
        bins = []
        for b in range(QUINTILES):
            s = ok & (qbin == b)
            bins.append({"rate": r(truth[s, hi].mean()) if s.any() else None, "V6": r(fp[s, I_V6, hi].mean()) if s.any() else None,
                         "V12": r(fp[s, I_V12, hi].mean()) if s.any() else None, "n": int(s.sum())})
        by_era = {}
        for nm, lo, hi_ in eras:
            e = ok & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))
            top, bot = e & (qbin == QUINTILES - 1), e & (qbin == 0)
            if top.any() and bot.any():
                by_era[nm] = r(truth[top, hi].mean() - truth[bot, hi].mean())
        res[str(h)] = {"bins": bins, "rate": r(truth[ok, hi].mean()), "n": int(ok.sum()), "spread_by_era": by_era}
    return res


# ---------------------------------------------------------------- 3) 점수
COMPARES = (("vs_clim", I_V12, I_CLIM), ("vs_v1", I_V12, I_ENS1), ("vs_v10", I_V12, I_V10), ("vs_v6", I_V12, I_V6), ("vs_v5", I_V12, I_V5),
            ("v10_vs_v1", I_V10, I_ENS1), ("v10_vs_v6", I_V10, I_V6), ("v11_vs_v10", I_V11, I_V10),
            ("v6_vs_v1", I_V6, I_ENS1), ("v5_vs_v1", I_V5, I_ENS1), ("v3_vs_v1", I_V3, I_ENS1), ("v1_vs_clim", I_ENS1, I_CLIM),
            ("v6_vs_clim", I_V6, I_CLIM))


def score_layer12(P: dict, out: dict, eras: list, judged_end: str, alpha_family: float) -> dict:
    """칸(기간 × 종류)마다: V12 대 CLIM(표시 등급)·대 ENS1(판정)·대 V10·V6·V5, V10·V6·V5·V3 대 ENS1(같은 실행 재현), V11 대 V10, 모형별 기량."""
    cells = {}
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    for hi, h in enumerate(HORIZONS):
        for k, kind in enumerate(KINDS):
            L = L2.cell_loss(out, hi, k)
            if not np.isfinite(L[:, I_V12]).any():
                continue
            c = {nm: L2.compare(P, L, m, b, hi, eras, judged_end, alpha_family) for nm, m, b in COMPARES}
            ok = np.isfinite(L).all(axis=1) & (P["END"][:, hi] <= np.datetime64(judged_end)) & (P["date"] >= first) & (P["date"] <= last)
            by = pd.DataFrame(L[ok]).groupby(P["date"][ok]).mean().mean() if ok.any() else None
            c["expert_skill"] = {} if by is None else {MODELS12[e]: V._skill(by[0], by[e]) for e in range(1, M12)}
            cells[f"{h}:{kind}"] = c
    return cells


# ---------------------------------------------------------------- 4) 실시간 예측
def v12_live(q6: np.ndarray, p6: np.ndarray, u: float, layer: str) -> np.ndarray:
    """자산 하나의 6판 분위수 [기간, 분위수]·확률 [기간, 사건], 그날 모멘텀 순위 u → V12 확률 [기간, 사건]. 분위수는 6판 그대로.
    순위 u 는 판단판이 같은 날 같은 층 자산들의 mom 으로 계산해 넘긴다. 저장할 학습값이 없다."""
    _, p10 = L10.v10_live(np.asarray(q6, float), np.asarray(p6, float))
    p12 = p10.copy()
    if K_TILT[layer]:
        p12[:, I_BEAT] = beat_tilt(p10[:, I_BEAT], np.asarray(u, float), K_TILT[layer])
    return p12
