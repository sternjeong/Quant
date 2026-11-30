"""판단 엔진 공용 코드 7판 (desk-engine-lab-v7) — 6판 위에 사건 확률 재보정 층(걸어 나가는 오프셋 로지스틱).

규칙은 SPEC.md 에 고정되어 있다(결과를 보기 전에 고정 — 바꾸려면 새 id). 6판 파일은 고치지 않고 그대로 불러 쓴다:
  1) 걸어 나가기·비교 모형 12개는 6판 그대로(walk_one·merge6)
  2) recal_walk : 기준일마다 그날까지 '결과가 실현된' 점만으로 사건(오를·15% 낙폭·시장 초과)마다
                  logit p7 = logit p6 + X·β 를 적합한다(β 는 0 쪽으로 능형 — 0 이면 6판 그대로). 분위수는 6판 그대로
  3) extend7    : 비교 모형 12개 + V7
  4) score_layer7, recal_live
numpy·pandas 만 쓴다. 주문·엔진과 연결되어 있지 않다.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Callable, Optional

import numpy as np
import pandas as pd

LAB_VERSION = "desk-engine-lab/v7"
FEATS_MKT = ("z", "ddp", "gap", "vgap")                       # 시장 층: 6판 로짓, 1년 고점 대비 낙폭, ln 21일 − ln 252일 변동성, VIX 차이
FEATS_XS = ("z", "ddp", "gap", "mom", "rev", "trend")         # 업종·종목 층: + 같은 날 자산 간 순위(모멘텀·단기 반전·추세, −0.5~0.5)
XS_USED = ("mom", "rev", "trend")
RIDGE = 50.0                                                  # 표준화한 입력에 대한 능형 세기(절편 포함, 모두 0 쪽으로 = 6판 쪽으로)
RIDGE_PER_H = 21                                              # 겹치는 기간만큼 정보가 적다: 기간 h 의 능형 = RIDGE × h / 21
MIN_ROWS, MIN_CLASS = 240, 20                                 # 실현된 점 수, 사건이 일어난/안 일어난 점 수의 최소 — 모자라면 6판 그대로
P_CLIP, GAP_CLIP = 1e-3, 2.0
MAX_ITER, TOL = 30, 1e-7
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
MODELS7 = L6.MODELS6 + ("V7",)
M7 = len(MODELS7)
I_V7 = M7 - 1
(I_CLIM, I_ENS1, I_HAR, I_V3, I_HARX5, I_ENS5, I_V3X5, I_V5, I_HARX6, I_ENS6, I_V3X6, I_V6) = range(L6.M6)
walk_one, walk_tags, merge6, variants, extended_frames6 = L6.walk_one, L6.walk_tags, L6.merge6, L6.variants, L6.extended_frames6


# ---------------------------------------------------------------- 1) 입력
def feats_of(name: str) -> tuple:
    return FEATS_MKT if name == "market" else FEATS_XS


def logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(p, float), P_CLIP, 1.0 - P_CLIP)
    return np.log(p / (1.0 - p))


def sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30.0, 30.0)))


def static_features(name: str, Pshort: dict) -> np.ndarray:
    """점마다 z 를 뺀 입력 [점, 입력 수 − 1]. 짧은 묶음 점 표(6판 21·63일 입력 전부)에서 읽는다. 모르면 0."""
    hx = list(Pshort["hx"])
    HX = Pshort["HX"]
    fin = lambda a: np.where(np.isfinite(a), a, 0.0)  # noqa: E731
    cols = [fin(HX[:, hx.index("ddp")]), fin(np.clip(HX[:, hx.index("h21")] - HX[:, hx.index("h252")], -GAP_CLIP, GAP_CLIP))]
    if name == "market":
        cols.append(fin(HX[:, hx.index("vgap")]))
    else:
        for c in XS_USED:
            cols.append(fin(Pshort["XR"][:, L2.XS.index(c)] - 0.5))
    return np.column_stack(cols).astype(float)


# ---------------------------------------------------------------- 2) 재보정
def ridge_of(hi: int) -> float:
    return RIDGE * HORIZONS[hi] / RIDGE_PER_H


def fit_offset_logistic(X: np.ndarray, off: np.ndarray, y: np.ndarray, ridge: float = RIDGE, beta0: Optional[np.ndarray] = None) -> dict:
    """logit p = off + [1, (X − mu)/sd]·β, β 에 능형(0 이면 off 그대로). 뉴턴 반복. {'beta','mu','sd','iters'}."""
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    Z = np.column_stack([np.ones(len(X)), (X - mu) / sd])
    k = Z.shape[1]
    b = np.zeros(k) if beta0 is None or len(beta0) != k else np.asarray(beta0, float).copy()
    it = 0
    for it in range(1, MAX_ITER + 1):
        p = sigmoid(off + Z @ b)
        g = Z.T @ (p - y) + ridge * b
        w = p * (1.0 - p)
        Hs = (Z * w[:, None]).T @ Z + ridge * np.eye(k)
        step = np.linalg.solve(Hs, g)
        b -= step
        if np.max(np.abs(step)) < TOL:
            break
    return {"beta": b, "mu": mu, "sd": sd, "iters": it}


def apply_fit(fit: dict, X: np.ndarray, off: np.ndarray) -> np.ndarray:
    Z = np.column_stack([np.ones(len(X)), (X - fit["mu"]) / fit["sd"]])
    return sigmoid(off + Z @ fit["beta"])


def recal_walk(P: dict, FP6: np.ndarray, static: np.ndarray, progress: Optional[Callable[[int, int], None]] = None) -> dict:
    """기준일 D 마다, D 이전 기준일 가운데 결과가 D 까지 실현된(END ≤ D) 점으로 기간·사건마다 적합하고 D 의 점을 예측한다.
    실현된 점이 MIN_ROWS 미만이거나 한쪽 결과가 MIN_CLASS 미만이면 6판 확률 그대로. 6판 확률을 모르는 점은 그대로 둔다."""
    n = len(P["date"])
    E = len(EVENTS)
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])
    FP6 = np.asarray(FP6, float)
    Z6 = logit(FP6)
    FP7 = FP6.copy()
    active = np.zeros((n, H, E), bool)
    last: dict = {}
    udates, starts = np.unique(P["date"], return_index=True)
    stops = np.append(starts[1:], n)
    for i, (D, a, b) in enumerate(zip(udates, starts, stops)):
        for hi in range(H):
            seen = np.where(P["END"][:a, hi] <= D)[0]
            if len(seen) < MIN_ROWS:
                continue
            for e in range(E):
                y = truth[seen, hi, e]
                ok = np.isfinite(y) & np.isfinite(FP6[seen, hi, e])
                if ok.sum() < MIN_ROWS:
                    continue
                rows, yy = seen[ok], y[ok]
                pos = int(yy.sum())
                if pos < MIN_CLASS or len(yy) - pos < MIN_CLASS:
                    continue
                X = np.column_stack([Z6[rows, hi, e], static[rows]])
                prev = last.get((hi, e))
                fit = fit_offset_logistic(X, Z6[rows, hi, e], yy, ridge_of(hi), beta0=None if prev is None else prev["beta"])
                fit["n"], fit["pos"], fit["date"] = int(len(yy)), pos, str(D)
                last[(hi, e)] = fit
                q = np.arange(a, b)
                q = q[np.isfinite(FP6[q, hi, e])]
                if len(q):
                    FP7[q, hi, e] = apply_fit(fit, np.column_stack([Z6[q, hi, e], static[q]]), Z6[q, hi, e])
                    active[q, hi, e] = True
        if progress and (i % 100 == 0 or i == len(udates) - 1):
            progress(i + 1, len(udates))
    return {"FP7": FP7.astype(np.float32), "active": active, "last": last, "truth": truth}


def extend7(out: dict, rec: dict) -> dict:
    """비교 모형 12개 + V7(분위수·분위 손실 = V6, 확률 = 재보정)."""
    o = dict(out)
    fp7 = rec["FP7"]
    lb7 = (fp7.astype(float) - rec["truth"]) ** 2
    o["FQ"] = np.concatenate([out["FQ"], out["FQ"][:, [I_V6]]], axis=1)
    o["LQ"] = np.concatenate([out["LQ"], out["LQ"][:, [I_V6]]], axis=1)
    o["FP"] = np.concatenate([out["FP"], fp7[:, None]], axis=1)
    o["LB"] = np.concatenate([out["LB"], lb7[:, None]], axis=1)
    return o


def recal_stats(name: str, rec: dict) -> dict:
    """마지막 적합(실시간용 계수)과 기간·사건별 재보정이 쓰인 점의 비율."""
    feats = feats_of(name)
    fits = {}
    for (hi, e), f in sorted(rec["last"].items()):
        fits[f"{HORIZONS[hi]}:{EVENTS[e]}"] = {"feats": list(feats), "beta": np.round(f["beta"], 6).tolist(), "mu": np.round(f["mu"], 6).tolist(),
                                              "sd": np.round(f["sd"], 6).tolist(), "n": f["n"], "pos": f["pos"], "date": f["date"], "iters": f["iters"]}
    share = {f"{h}:{ev}": float(rec["active"][:, hi, e].mean()) for hi, h in enumerate(HORIZONS) for e, ev in enumerate(EVENTS)}
    return {"fits": fits, "active_share": share, "ridge": {str(h): ridge_of(hi) for hi, h in enumerate(HORIZONS)}, "min_rows": MIN_ROWS,
            "min_class": MIN_CLASS}


# ---------------------------------------------------------------- 3) 점수
COMPARES = (("vs_clim", I_V7, I_CLIM), ("vs_v1", I_V7, I_ENS1), ("vs_v6", I_V7, I_V6), ("vs_v5", I_V7, I_V5), ("vs_v3", I_V7, I_V3),
            ("v6_vs_v1", I_V6, I_ENS1), ("v5_vs_v1", I_V5, I_ENS1), ("v3_vs_v1", I_V3, I_ENS1), ("v1_vs_clim", I_ENS1, I_CLIM),
            ("v6_vs_clim", I_V6, I_CLIM))
COVERAGE = (I_ENS1, I_V3, I_V5, I_V6)


def score_layer7(P: dict, out: dict, eras: list, judged_end: str, alpha_family: float) -> dict:
    """칸(기간 × 종류)마다: V7 대 CLIM(표시 등급)·V7 대 ENS1(판정)·V7 대 V6·V5·V3, V6·V5·V3 대 ENS1(같은 실행 재현), 모형별 기량, 구간 적중.
    분위수 칸에서 V7 = V6 이다(재보정은 확률만)."""
    cells = {}
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    for hi, h in enumerate(HORIZONS):
        for k, kind in enumerate(KINDS):
            L = L2.cell_loss(out, hi, k)
            if not np.isfinite(L[:, I_V7]).any():
                continue
            c = {nm: L2.compare(P, L, m, b, hi, eras, judged_end, alpha_family) for nm, m, b in COMPARES}
            ok = np.isfinite(L).all(axis=1) & (P["END"][:, hi] <= np.datetime64(judged_end)) & (P["date"] >= first) & (P["date"] <= last)
            by = pd.DataFrame(L[ok]).groupby(P["date"][ok]).mean().mean() if ok.any() else None
            c["expert_skill"] = {} if by is None else {MODELS7[e]: V._skill(by[0], by[e]) for e in range(1, M7)}
            if k == 0 and ok.any():
                y = P["RET"][ok, hi]
                c["coverage80"] = {MODELS7[e]: float(((y >= out["FQ"][ok, e, hi, 0]) & (y <= out["FQ"][ok, e, hi, 4])).mean()) for e in COVERAGE}
            cells[f"{h}:{kind}"] = c
    return cells


# ---------------------------------------------------------------- 4) 실시간 예측
def recal_live(p6: np.ndarray, static_row: np.ndarray, fits: dict) -> np.ndarray:
    """자산 하나의 6판 확률 [기간, 사건] → 7판 확률. 적합이 없는 칸은 6판 그대로. static_row 는 static_features 와 같은 순서."""
    p6 = np.asarray(p6, float)
    out = p6.copy()
    for hi, h in enumerate(HORIZONS):
        for e, ev in enumerate(EVENTS):
            f = fits.get(f"{h}:{ev}")
            if f is None or not np.isfinite(p6[hi, e]):
                continue
            z = logit(p6[hi, e:e + 1])
            fit = {"beta": np.asarray(f["beta"]), "mu": np.asarray(f["mu"]), "sd": np.asarray(f["sd"])}
            out[hi, e] = apply_fit(fit, np.concatenate([z, np.asarray(static_row, float)])[None, :], z)[0]
    return out
