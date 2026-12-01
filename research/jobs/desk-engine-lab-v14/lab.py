"""판단 엔진 공용 코드 14판 (desk-engine-lab-v14) — 10판 확률의 낙폭·시장 초과 확률을 '그 날짜까지 결과가 난 점들'의 실제 빈도에 맞게
로짓 절편 하나로 걸어 나가며 다시 맞춘다(층·기간·사건마다 절편 하나, 결과가 난 점만, 확장 창).

규칙은 SPEC.md 에 고정되어 있다(결과를 보기 전에 고정 — 바꾸려면 새 id). 6·10·11·12·13판 파일은 고치지 않고 그대로 불러 쓴다:
  1) 걸어 나가기·비교 모형은 6판, BAR10·V10 은 10판, BAR11·V11 은 11판, V12 는 12판, V13 은 13판 그대로(extend13)
  2) recal_intercepts : 기준일마다 '결과 날짜 < 기준일'인 점들로 Σ(σ(logit p + a) − y) = 0 을 푸는 절편 a(점이 N_MIN 미만이면 0, |a| ≤ A_MAX)
  3) V14 = V10 확률에서 낙폭(dd15)·시장 초과(beat) 확률만 σ(logit p + a). 오를 확률·분위수는 10판(6판) 그대로. 시장 층은 다시 맞추지 않는다
  4) extend14, score_layer14, calib_stats14, v14_live
numpy·pandas 만 쓴다. 주문·엔진과 연결되어 있지 않다.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

LAB_VERSION = "desk-engine-lab/v14"
RECAL_LAYERS = ("industry", "stock")                  # 시장 층은 점이 적고(월 1개) 낙폭 사건이 드물어 다시 맞추지 않는다
N_MIN = {"industry": 1000, "stock": 2000}             # 결과가 난 점이 이보다 적으면 절편 0
A_MAX = 0.5                                           # 로짓 절편의 한계(확률 50% 근처에서 약 ±12%p)
P_EPS = 1e-4                                          # 로짓을 취하기 전에 자르는 끝
NEWTON_STEPS = 8
_HERE = Path(__file__).resolve().parent


def v13():
    """13판 lab 모듈(고치지 않는다)."""
    name = "desk_engine_lab_v13"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, _HERE.parent / "desk-engine-lab-v13" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


L13 = v13()
L12, L11, L10, L6, L3, L2, V = L13.L12, L13.L11, L13.L10, L13.L6, L13.L3, L13.L2, L13.V
HORIZONS, TAUS, EVENTS, KINDS, H = V.HORIZONS, V.TAUS, V.EVENTS, V.KINDS, V.H
MODELS14 = L13.MODELS13 + ("V14",)
M14 = len(MODELS14)
I_V14 = M14 - 1
(I_CLIM, I_ENS1, I_HAR, I_V3, I_HARX5, I_ENS5, I_V3X5, I_V5, I_HARX6, I_ENS6, I_V3X6, I_V6) = range(L6.M6)
I_BAR10, I_V10, I_BAR11, I_V11, I_V12, I_V13 = L13.I_BAR10, L13.I_V10, L13.I_BAR11, L13.I_V11, L13.I_V12, L13.I_V13
walk_one, walk_tags, merge6, variants, extended_frames6 = L6.walk_one, L6.walk_tags, L6.merge6, L6.variants, L6.extended_frames6
I_DD, I_BEAT = L13.I_DD, L13.I_BEAT
RECAL_EVENTS = (I_DD, I_BEAT)


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, P_EPS, 1 - P_EPS)
    return np.log(p / (1 - p))


def _sig(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-x))


def solve_intercept(z: np.ndarray, y: np.ndarray, a0: float = 0.0) -> float:
    """Σ(σ(z + a) − y) = 0 의 a(뉴턴, a0 에서 시작, 걸음이 1e-7 보다 작으면 멈춤), [−A_MAX, A_MAX] 로 자른다."""
    a = float(np.clip(a0, -A_MAX, A_MAX))
    for _ in range(NEWTON_STEPS):
        s = _sig(z + a)
        g, h = float((s - y).sum()), float((s * (1 - s)).sum())
        if h <= 0:
            break
        nxt = float(np.clip(a - g / h, -A_MAX, A_MAX))
        if abs(nxt - a) < 1e-7:
            return nxt
        a = nxt
    return a


# ---------------------------------------------------------------- 1) 걸어 나가는 절편
def recal_intercepts(p: np.ndarray, y: np.ndarray, date: np.ndarray, end: np.ndarray, n_min: int) -> np.ndarray:
    """점마다 절편 a: 같은 기준일의 점은 같은 a. 기준일 d 에서는 결과 날짜 < d 이고 p·y 를 아는 점만 쓴다. 그런 점이 n_min 미만이면 0."""
    ok = np.isfinite(p) & np.isfinite(y) & ~np.isnat(end)
    z_all, y_all, e_all = _logit(p[ok]), y[ok], end[ok]
    order = np.argsort(e_all, kind="stable")
    z_all, y_all, e_all = z_all[order], y_all[order], e_all[order]
    days, inv = np.unique(date, return_inverse=True)
    vals = np.zeros(len(days))
    last, a_last = -1, 0.0
    for i, d in enumerate(days):
        k = int(np.searchsorted(e_all, d, side="left"))       # 결과 날짜 < d 인 점의 수
        if k != last:
            a_last = solve_intercept(z_all[:k], y_all[:k], a_last) if k >= n_min else 0.0
            last = k
        vals[i] = a_last
    return vals[inv]


def recal(p: np.ndarray, a: np.ndarray) -> np.ndarray:
    """σ(logit p + a). a = 0 이면 p 그대로(끝을 자르지 않는다), p 를 모르면 nan."""
    with np.errstate(invalid="ignore"):
        out = _sig(_logit(p) + a)
    return np.where(np.asarray(a) == 0, p, np.where(np.isfinite(p), out, np.nan))


# ---------------------------------------------------------------- 2) 비교 모형 + V14
def extend14(out: dict, P: dict, layer: str) -> dict:
    """13판 extend13(BAR10·V10·BAR11·V11·V12·V13) + V14(V10 확률의 낙폭·시장 초과만 걸어 나가는 절편으로 다시 맞춤, 분위수는 6판).
    o['A14'] = 절편 [점, 기간, 사건](다시 맞추지 않은 칸은 0)."""
    o = L13.extend13(out, P, layer)
    fp14 = o["FP"][:, I_V10].astype(float)
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])
    A = np.zeros_like(fp14)
    if layer in RECAL_LAYERS:
        for hi in range(H):
            for e in RECAL_EVENTS:
                A[:, hi, e] = recal_intercepts(fp14[:, hi, e], truth[:, hi, e], P["date"], P["END"][:, hi], N_MIN[layer])
                fp14[:, hi, e] = recal(fp14[:, hi, e], A[:, hi, e])
    six = slice(I_V6, I_V6 + 1)
    o["FQ"] = np.concatenate([o["FQ"], out["FQ"][:, six]], axis=1)
    o["LQ"] = np.concatenate([o["LQ"], out["LQ"][:, six]], axis=1)
    o["FP"] = np.concatenate([o["FP"], fp14[:, None].astype(np.float32)], axis=1)
    o["LB"] = np.concatenate([o["LB"], ((fp14 - truth) ** 2)[:, None]], axis=1)
    o["A14"] = A
    return o


def calib_stats14(P: dict, out: dict, eras: list, judged_end: str) -> dict:
    """낙폭·시장 초과 칸마다(판정 기간, 결과를 아는 점), 시대별: 실제 빈도와 6판·V10·V14 평균 확률, 평균 절편. 마지막 기준일의 절편(실시간 예측용)."""
    res = {}
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])
    r = lambda x: None if not np.isfinite(x) else round(float(x), 4)  # noqa: E731
    A = out.get("A14")
    for hi, h in enumerate(HORIZONS):
        for e in RECAL_EVENTS:
            fp = out["FP"][:, :, hi, e].astype(float)
            base = np.isfinite(truth[:, hi, e]) & np.isfinite(fp[:, I_V14]) & (P["END"][:, hi] <= np.datetime64(judged_end))
            rows = {}
            for nm, lo, hi_ in eras:
                s = base & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))
                if s.any():
                    rows[nm] = {"rate": r(truth[s, hi, e].mean()), "V6": r(fp[s, I_V6].mean()), "V10": r(fp[s, I_V10].mean()),
                                "V14": r(fp[s, I_V14].mean()), "a": None if A is None else r(A[s, hi, e].mean()), "n": int(s.sum())}
            if rows:
                res[f"{h}:{EVENTS[e]}"] = {"eras": rows, "a_last": None if A is None or not len(A) else r(A[-1, hi, e])}
    return res


# ---------------------------------------------------------------- 3) 점수
COMPARES = (("vs_clim", I_V14, I_CLIM), ("vs_v1", I_V14, I_ENS1), ("vs_v10", I_V14, I_V10), ("vs_v6", I_V14, I_V6), ("vs_v5", I_V14, I_V5),
            ("v10_vs_v1", I_V10, I_ENS1), ("v10_vs_v6", I_V10, I_V6), ("v13_vs_v10", I_V13, I_V10),
            ("v6_vs_v1", I_V6, I_ENS1), ("v5_vs_v1", I_V5, I_ENS1), ("v3_vs_v1", I_V3, I_ENS1), ("v1_vs_clim", I_ENS1, I_CLIM),
            ("v6_vs_clim", I_V6, I_CLIM))


def score_layer14(P: dict, out: dict, eras: list, judged_end: str, alpha_family: float) -> dict:
    """칸(기간 × 종류)마다: V14 대 CLIM(표시 등급)·대 ENS1(판정)·대 V10·V6·V5, V10·V6·V5·V3 대 ENS1(같은 실행 재현), V13 대 V10, 모형별 기량."""
    cells = {}
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    for hi, h in enumerate(HORIZONS):
        for k, kind in enumerate(KINDS):
            L = L2.cell_loss(out, hi, k)
            if not np.isfinite(L[:, I_V14]).any():
                continue
            c = {nm: L2.compare(P, L, m, b, hi, eras, judged_end, alpha_family) for nm, m, b in COMPARES}
            ok = np.isfinite(L).all(axis=1) & (P["END"][:, hi] <= np.datetime64(judged_end)) & (P["date"] >= first) & (P["date"] <= last)
            by = pd.DataFrame(L[ok]).groupby(P["date"][ok]).mean().mean() if ok.any() else None
            c["expert_skill"] = {} if by is None else {MODELS14[e]: V._skill(by[0], by[e]) for e in range(1, M14)}
            cells[f"{h}:{kind}"] = c
    return cells


# ---------------------------------------------------------------- 4) 실시간 예측
def v14_live(q6: np.ndarray, p6: np.ndarray, a: np.ndarray) -> np.ndarray:
    """자산 하나의 6판 분위수 [기간, 분위수]·확률 [기간, 사건], 층의 마지막 절편 a [기간, 사건](calib_stats14 의 a_last, 시장 층은 0) → V14 확률 [기간, 사건]."""
    _, p10 = L10.v10_live(np.asarray(q6, float), np.asarray(p6, float))
    p14 = p10.copy()
    a = np.asarray(a, float)
    for e in RECAL_EVENTS:
        p14[:, e] = recal(p10[:, e], a[:, e])
    return p14
