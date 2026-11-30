"""판단 엔진 공용 코드 10판 (desk-engine-lab-v10) — 6판 분위수에서 '이론으로' 낸 15% 낙폭 확률(배우는 값 없음)을 6판 낙폭 확률과 고정 비율로 섞기.

규칙은 SPEC.md 에 고정되어 있다(결과를 보기 전에 고정 — 바꾸려면 새 id). 6판 파일은 고치지 않고 그대로 불러 쓴다:
  1) 걸어 나가기·비교 모형 12개는 6판 그대로(walk_one·merge6)
  2) barrier_dd : 6판 분위수 → 중앙값 μ·폭 σ(10~90% 구간 / 2·z0.9) → 표류 있는 브라운 운동이 기간 안에 ln 0.85 아래로 내려갈 확률
                  (닫힌 식, 하루 단위 관측 보정 β = 0.5826). 배우는 계수가 없다
  3) v10_dd     : 0.5 · 6판 + 0.5 · BAR10, 그 뒤 기간이 길수록 작아지지 않게(같은 점 21→252일 누적 최댓값)
  4) extend10   : 비교 모형 12개 + BAR10 + V10 (분위수·오를 확률·시장 초과 확률은 6판 그대로)
  5) score_layer10, v10_live
numpy·pandas 만 쓴다. 주문·엔진과 연결되어 있지 않다.
"""

from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

LAB_VERSION = "desk-engine-lab/v10"
Z90 = 1.2815515655446004                                       # 표준 정규 0.9 분위수
BETA_DISCRETE = 0.5826                                         # 하루 단위 관측 보정(Broadie·Glasserman·Kou 1997): 문턱을 β·하루 σ 만큼 더 멀리
MIX = 0.5                                                      # V10 낙폭 = MIX · 6판 + (1 − MIX) · BAR10 (고정, 배우지 않음)
P_CLIP = 1e-3
_HERE = Path(__file__).resolve().parent


def v6():
    """6판 lab 모듈(고치지 않는다)."""
    name = "desk_engine_lab_v6"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, _HERE.parent / "desk-engine-lab-v6" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


L6 = v6()
L3, L2, V = L6.L3, L6.L2, L6.V
HORIZONS, TAUS, EVENTS, KINDS, H = V.HORIZONS, V.TAUS, V.EVENTS, V.KINDS, V.H
MODELS10 = L6.MODELS6 + ("BAR10", "V10")
M10 = len(MODELS10)
I_BAR10, I_V10 = M10 - 2, M10 - 1
(I_CLIM, I_ENS1, I_HAR, I_V3, I_HARX5, I_ENS5, I_V3X5, I_V5, I_HARX6, I_ENS6, I_V3X6, I_V6) = range(L6.M6)
walk_one, walk_tags, merge6, variants, extended_frames6 = L6.walk_one, L6.walk_tags, L6.merge6, L6.variants, L6.extended_frames6
I_DD = EVENTS.index("dd15")
_HD = np.asarray(HORIZONS, float)


def _ncdf(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, float)
    return 0.5 * (1.0 + np.vectorize(math.erf, otypes=[float])(x / math.sqrt(2.0))) if x.size else x


# ---------------------------------------------------------------- 1) 이론 낙폭 확률
def barrier_dd(q: np.ndarray) -> np.ndarray:
    """q[..., 기간, 분위수 5](로그 수익) → [..., 기간] P(기간 안 최저 로그 가격 − 기준일 ≤ ln 0.85).
    μ = 중앙값, σ = (q0.9 − q0.1)/(2·z0.9), 문턱 b = ln 0.85 − β·σ/√h. 표류 μ·분산 σ² 의 브라운 운동 최솟값 식:
    P = Φ((b − μ)/σ) + exp(2μb/σ²) · Φ((b + μ)/σ). 분위수를 모르거나 σ ≤ 0 이면 nan."""
    q = np.asarray(q, float)
    mu = q[..., 2]
    sig = (q[..., 4] - q[..., 0]) / (2.0 * Z90)
    ok = np.isfinite(mu) & np.isfinite(sig) & (sig > 0)
    s = np.where(ok, sig, 1.0)
    m = np.where(ok, mu, 0.0)
    b = V.DD_LOG - BETA_DISCRETE * s / np.sqrt(_HD)
    a = np.clip(2.0 * m * b / s ** 2, -50.0, 50.0)
    p = _ncdf((b - m) / s) + np.exp(a) * _ncdf((b + m) / s)
    return np.where(ok, np.clip(p, 0.0, 1.0), np.nan)


def v10_dd(p6: np.ndarray, pbar: np.ndarray) -> np.ndarray:
    """[..., 기간] → MIX · 6판 + (1 − MIX) · BAR10. 한쪽만 알면 그쪽, 둘 다 모르면 nan.
    그 뒤 기간 축으로 누적 최댓값(같은 기준일에서 63일 안에 빠질 확률은 21일 안에 빠질 확률보다 작을 수 없다 — 모르는 기간은 건너뛴다)."""
    p6 = np.asarray(p6, float)
    pbar = np.asarray(pbar, float)
    mix = np.where(np.isfinite(p6) & np.isfinite(pbar), MIX * p6 + (1.0 - MIX) * pbar, np.where(np.isfinite(p6), p6, pbar))
    run = np.fmax.accumulate(np.where(np.isfinite(mix), mix, -np.inf), axis=-1)
    return np.where(np.isfinite(mix), run, np.nan)


def extend10(out: dict, P: dict) -> dict:
    """비교 모형 12개 + BAR10(낙폭만 이론값, 나머지 6판) + V10(낙폭만 섞은 값, 나머지 6판). 분위수·분위 손실은 6판 그대로."""
    o = dict(out)
    fq6 = out["FQ"][:, I_V6].astype(float)
    fp6 = out["FP"][:, I_V6].astype(float)
    pbar = barrier_dd(fq6)
    known = np.isfinite(fp6[:, :, I_DD])                       # 6판이 낙폭 확률을 낸 점만(같은 점 집합에서 비교)
    pbar = np.where(known, pbar, np.nan)
    fpb, fp10 = fp6.copy(), fp6.copy()
    fpb[:, :, I_DD] = pbar
    fp10[:, :, I_DD] = v10_dd(fp6[:, :, I_DD], pbar)
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])
    o["FQ"] = np.concatenate([out["FQ"], out["FQ"][:, I_V6:I_V6 + 1], out["FQ"][:, I_V6:I_V6 + 1]], axis=1)
    o["LQ"] = np.concatenate([out["LQ"], out["LQ"][:, I_V6:I_V6 + 1], out["LQ"][:, I_V6:I_V6 + 1]], axis=1)
    o["FP"] = np.concatenate([out["FP"], fpb[:, None].astype(np.float32), fp10[:, None].astype(np.float32)], axis=1)
    o["LB"] = np.concatenate([out["LB"], ((fpb - truth) ** 2)[:, None], ((fp10 - truth) ** 2)[:, None]], axis=1)
    return o


def dd_stats(P: dict, out: dict, eras: list, judged_end: str) -> dict:
    """낙폭 칸마다(판정 기간, 결과를 아는 점): 실제 빈도와 6판·BAR10·V10 평균 확률(전체·시대별), 누적 최댓값이 올린 점의 비율."""
    res = {}
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])[:, :, I_DD]
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    fp = out["FP"][:, :, :, I_DD].astype(float)
    mix = np.where(np.isfinite(fp[:, I_V6]) & np.isfinite(fp[:, I_BAR10]), MIX * fp[:, I_V6] + (1 - MIX) * fp[:, I_BAR10], np.nan)
    r = lambda x: None if not np.isfinite(x) else round(float(x), 4)  # noqa: E731
    for hi, h in enumerate(HORIZONS):
        ok = (np.isfinite(truth[:, hi]) & np.isfinite(fp[:, I_V10, hi]) & (P["END"][:, hi] <= np.datetime64(judged_end))
              & (P["date"] >= first) & (P["date"] <= last))
        if not ok.any():
            continue

        def means(sel):
            return {"rate": r(truth[sel, hi].mean()), "V6": r(fp[sel, I_V6, hi].mean()), "BAR10": r(fp[sel, I_BAR10, hi].mean()),
                    "V10": r(fp[sel, I_V10, hi].mean()), "n": int(sel.sum())}

        d = means(ok)
        d["by_era"] = {nm: means(ok & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))) for nm, lo, hi_ in eras
                       if (ok & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))).any()}
        d["raised_by_monotone"] = r(np.mean(fp[ok, I_V10, hi] > mix[ok, hi] + 1e-9))
        res[str(h)] = d
    return res


# ---------------------------------------------------------------- 2) 점수
COMPARES = (("vs_clim", I_V10, I_CLIM), ("vs_v1", I_V10, I_ENS1), ("vs_v6", I_V10, I_V6), ("vs_bar", I_V10, I_BAR10), ("vs_v5", I_V10, I_V5),
            ("vs_v3", I_V10, I_V3), ("bar_vs_v6", I_BAR10, I_V6), ("bar_vs_v1", I_BAR10, I_ENS1),
            ("v6_vs_v1", I_V6, I_ENS1), ("v5_vs_v1", I_V5, I_ENS1), ("v3_vs_v1", I_V3, I_ENS1), ("v1_vs_clim", I_ENS1, I_CLIM),
            ("v6_vs_clim", I_V6, I_CLIM))


def score_layer10(P: dict, out: dict, eras: list, judged_end: str, alpha_family: float) -> dict:
    """칸(기간 × 종류)마다: V10 대 CLIM(표시 등급)·대 ENS1(판정)·대 V6·BAR10·V5·V3, BAR10 대 V6·ENS1, V6·V5·V3 대 ENS1(같은 실행 재현), 모형별 기량."""
    cells = {}
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    for hi, h in enumerate(HORIZONS):
        for k, kind in enumerate(KINDS):
            L = L2.cell_loss(out, hi, k)
            if not np.isfinite(L[:, I_V10]).any():
                continue
            c = {nm: L2.compare(P, L, m, b, hi, eras, judged_end, alpha_family) for nm, m, b in COMPARES}
            ok = np.isfinite(L).all(axis=1) & (P["END"][:, hi] <= np.datetime64(judged_end)) & (P["date"] >= first) & (P["date"] <= last)
            by = pd.DataFrame(L[ok]).groupby(P["date"][ok]).mean().mean() if ok.any() else None
            c["expert_skill"] = {} if by is None else {MODELS10[e]: V._skill(by[0], by[e]) for e in range(1, M10)}
            cells[f"{h}:{kind}"] = c
    return cells


# ---------------------------------------------------------------- 3) 실시간 예측
def v10_live(q6: np.ndarray, p6: np.ndarray) -> tuple:
    """자산 하나의 6판 분위수 [기간, 분위수]·확률 [기간, 사건] → (BAR10 낙폭 [기간], V10 확률 [기간, 사건]). 분위수는 6판 그대로."""
    q6 = np.asarray(q6, float)
    p10 = np.asarray(p6, float).copy()
    pbar = barrier_dd(q6)
    pbar = np.where(np.isfinite(p10[:, I_DD]), pbar, np.nan)
    p10[:, I_DD] = v10_dd(p10[:, I_DD], pbar)
    return pbar, p10
