"""판단 엔진 공용 코드 8판 (desk-engine-lab-v8) — 7판 위에 사건 확률의 동적 모형 평균(잊으면서 섞기).

규칙은 SPEC.md 에 고정되어 있다(결과를 보기 전에 고정 — 바꾸려면 새 id). 6·7판 파일은 고치지 않고 그대로 불러 쓴다:
  1) 걸어 나가기·비교 모형 12개는 6판, 재보정 V7 은 7판 그대로
  2) dma_walk : 기준일마다 그날까지 '결과가 실현된' 점의 로그 점수(기준일 단위 평균, 겹침만큼 줄임)를 잊음 계수로 할인해 쌓고,
                후보(ENS1·HARX6·ENS6·V6·V7) 확률을 softmax 무게로 섞는다. 새 계수를 배우지 않는다. 분위수는 6판 그대로
  3) extend8  : 비교 모형 13개 + EQ8(같은 무게) + V8(동적 무게)
  4) score_layer8, dma_live
numpy·pandas 만 쓴다. 주문·엔진과 연결되어 있지 않다.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Callable, Optional

import numpy as np
import pandas as pd

LAB_VERSION = "desk-engine-lab/v8"
FORGET = 0.99                 # 기준일(월)마다 지난 점수에 곱하는 잊음 계수(Raftery 등 2010 의 0.99) — 반감기 약 69 기준일
OVERLAP_UNIT = 21             # 기간 h 칸의 기준일 점수는 21/h 배(겹치는 기간만큼 정보가 적다)
P_CLIP = 1e-3                 # 로그 점수 전에 확률을 [0.001, 0.999] 로 자른다
_HERE = Path(__file__).resolve().parent


def v7():
    """7판 lab 모듈(고치지 않는다)."""
    name = "desk_engine_lab_v7"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, _HERE.parent / "desk-engine-lab-v7" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


L7 = v7()
L6, L3, L2, V = L7.L6, L7.L3, L7.L2, L7.V
HORIZONS, TAUS, EVENTS, KINDS, H = V.HORIZONS, V.TAUS, V.EVENTS, V.KINDS, V.H
MODELS8 = L7.MODELS7 + ("EQ8", "V8")
M8 = len(MODELS8)
I_EQ8, I_V8 = M8 - 2, M8 - 1
I_CLIM, I_ENS1, I_V3, I_V5, I_HARX6, I_ENS6, I_V6, I_V7 = L7.I_CLIM, L7.I_ENS1, L7.I_V3, L7.I_V5, L7.I_HARX6, L7.I_ENS6, L7.I_V6, L7.I_V7
POOL = (I_ENS1, I_HARX6, I_ENS6, I_V6, I_V7)       # 섞는 후보 — 판단판이 실시간으로 낼 수 있는 모형만
POOL_NAMES = tuple(L7.MODELS7[i] for i in POOL)
walk_one, walk_tags, merge6, variants = L7.walk_one, L7.walk_tags, L7.merge6, L7.variants
static_features, recal_walk, extend7, recal_stats, recal_live, feats_of = (L7.static_features, L7.recal_walk, L7.extend7, L7.recal_stats,
                                                                            L7.recal_live, L7.feats_of)


# ---------------------------------------------------------------- 1) 동적 모형 평균
def log_score(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    """베르누이 로그 우도(클수록 좋다). p 는 [0.001, 0.999] 로 자른다. y 가 nan 이면 nan."""
    p = np.clip(np.asarray(p, float), P_CLIP, 1.0 - P_CLIP)
    return y * np.log(p) + (1.0 - y) * np.log(1.0 - p)


def softmax_rows(S: np.ndarray, ok: np.ndarray) -> np.ndarray:
    """행마다 ok 인 후보만으로 softmax. ok 가 하나도 없으면 0."""
    S = np.where(ok, S, -np.inf)
    m = np.max(S, axis=-1, keepdims=True)
    m = np.where(np.isfinite(m), m, 0.0)
    w = np.where(ok, np.exp(S - m), 0.0)
    tot = w.sum(axis=-1, keepdims=True)
    return np.divide(w, tot, out=np.zeros_like(w), where=tot > 0)


def dma_walk(P: dict, FP: np.ndarray, progress: Optional[Callable[[int, int], None]] = None) -> dict:
    """FP = [점, 모형, 기간, 사건](7판까지). 기준일 D 의 무게는 D 까지 결과가 실현된(END ≤ D) 점의 점수만으로 정한다.
    점 하나의 점수 = 로그 점수 / (그 기준일에 그 칸의 후보가 모두 있고 결과를 아는 점 수) — 같은 날 자산끼리는 한 표.
    S_j = FORGET · S_{j−1} + (기준일 j 까지 새로 실현된 점의 점수 합), 무게 = softmax(S_j × 21/h). 처음(S = 0)은 같은 무게(= EQ8).
    후보 확률을 모르는 점은 아는 후보끼리 무게를 다시 맞춘다."""
    n = len(P["date"])
    E = len(EVENTS)
    K = len(POOL)
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])
    F = np.asarray(FP[:, list(POOL)], float)                       # [n, K, H, E]
    fin = np.isfinite(F)
    udates, di = np.unique(P["date"], return_inverse=True)
    J = len(udates)
    starts = np.searchsorted(di, np.arange(J))
    stops = np.append(starts[1:], n)
    FP8 = np.full((n, H, E), np.nan)
    EQ = np.full((n, H, E), np.nan)
    W = np.full((J, H, E, K), np.nan)
    for hi in range(H):
        end = P["END"][:, hi]
        known = ~np.isnat(end)
        ridx = np.full(n, J, dtype=int)                            # 처음으로 END ≤ udates[j] 인 기준일 j(J = 아직 실현 안 됨)
        ridx[known] = np.searchsorted(udates, end[known], side="left")
        scale = OVERLAP_UNIT / HORIZONS[hi]
        for e in range(E):
            y = truth[:, hi, e]
            ls = log_score(F[:, :, hi, e], y[:, None])
            act = fin[:, :, hi, e].any(axis=0)                      # 이 칸에서 확률을 내는 후보(한 번도 안 내는 후보는 뺀다)
            valid = fin[:, act, hi, e].all(axis=1) & np.isfinite(y)
            cnt = np.bincount(di[valid], minlength=J).astype(float)
            per = np.where(valid, 1.0 / np.maximum(cnt[di], 1.0), 0.0)
            G = np.zeros((J + 1, K))
            np.add.at(G, ridx[valid], np.where(act, ls[valid], 0.0) * per[valid, None])
            S = np.zeros(K)
            for j in range(J):
                S = FORGET * S + G[j]
                a, b = starts[j], stops[j]
                ok = fin[a:b, :, hi, e]
                w = softmax_rows(np.broadcast_to(S * scale, ok.shape), ok)
                if act.any():
                    W[j, hi, e] = softmax_rows(S * scale, act)
                Fx = np.where(ok, F[a:b, :, hi, e], 0.0)
                anyk = ok.any(axis=1)
                FP8[a:b, hi, e] = np.where(anyk, (w * Fx).sum(axis=1), np.nan)
                EQ[a:b, hi, e] = np.where(anyk, Fx.sum(axis=1) / np.maximum(ok.sum(axis=1), 1), np.nan)
        if progress:
            progress(hi + 1, H)
    return {"FP8": FP8.astype(np.float32), "EQ8": EQ.astype(np.float32), "W": W, "dates": udates, "truth": truth}


def extend8(o7: dict, dma: dict) -> dict:
    """비교 모형 13개 + EQ8 + V8(분위수·분위 손실 = V6, 확률 = 섞기)."""
    o = dict(o7)
    I6 = L7.I_V6
    o["FQ"] = np.concatenate([o7["FQ"], o7["FQ"][:, [I6, I6]]], axis=1)
    o["LQ"] = np.concatenate([o7["LQ"], o7["LQ"][:, [I6, I6]]], axis=1)
    fp = np.stack([dma["EQ8"], dma["FP8"]], axis=1)
    o["FP"] = np.concatenate([o7["FP"], fp], axis=1)
    o["LB"] = np.concatenate([o7["LB"], (fp.astype(float) - dma["truth"][:, None]) ** 2], axis=1)
    return o


def dma_stats(dma: dict, eras: list) -> dict:
    """마지막 무게(실시간용), 시대별 평균 무게, 기준일 전체 평균 무게. 키는 'h:사건'."""
    W, dates = dma["W"], dma["dates"]
    r = lambda a: [round(float(x), 4) for x in a]  # noqa: E731
    last, mean, by_era = {}, {}, {}
    for hi, h in enumerate(HORIZONS):
        for e, ev in enumerate(EVENTS):
            k = f"{h}:{ev}"
            w = W[:, hi, e]
            ok = np.isfinite(w).all(axis=1)
            if not ok.any():
                continue
            last[k] = r(w[ok][-1])
            mean[k] = r(w[ok].mean(axis=0))
            by_era[k] = {}
            for nm, a, b in eras:
                m = ok & (dates >= np.datetime64(a)) & (dates <= np.datetime64(b))
                if m.any():
                    by_era[k][nm] = r(w[m].mean(axis=0))
    return {"pool": list(POOL_NAMES), "forget": FORGET, "overlap_unit": OVERLAP_UNIT, "last": last, "mean": mean, "by_era": by_era,
            "last_date": str(dates[-1]) if len(dates) else None}


# ---------------------------------------------------------------- 2) 점수
COMPARES = (("vs_clim", I_V8, I_CLIM), ("vs_v1", I_V8, I_ENS1), ("vs_v6", I_V8, I_V6), ("vs_v7", I_V8, I_V7), ("vs_eq", I_V8, I_EQ8),
            ("vs_v5", I_V8, I_V5), ("eq_vs_v1", I_EQ8, I_ENS1), ("v7_vs_v1", I_V7, I_ENS1), ("v6_vs_v1", I_V6, I_ENS1), ("v5_vs_v1", I_V5, I_ENS1),
            ("v3_vs_v1", I_V3, I_ENS1), ("v1_vs_clim", I_ENS1, I_CLIM), ("v6_vs_clim", I_V6, I_CLIM))
COVERAGE = (I_ENS1, I_V3, I_V5, I_V6)


def score_layer8(P: dict, out: dict, eras: list, judged_end: str, alpha_family: float) -> dict:
    """칸(기간 × 종류)마다: V8 대 CLIM(표시 등급)·대 ENS1(판정)·대 V6·V7·EQ8·V5, EQ8·V7·V6·V5·V3 대 ENS1, 모형별 기량, 구간 적중.
    분위수 칸에서 V8 = EQ8 = V6 이다(섞기는 확률만)."""
    cells = {}
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    for hi, h in enumerate(HORIZONS):
        for k, kind in enumerate(KINDS):
            L = L2.cell_loss(out, hi, k)
            if not np.isfinite(L[:, I_V8]).any():
                continue
            c = {nm: L2.compare(P, L, m, b, hi, eras, judged_end, alpha_family) for nm, m, b in COMPARES}
            ok = np.isfinite(L).all(axis=1) & (P["END"][:, hi] <= np.datetime64(judged_end)) & (P["date"] >= first) & (P["date"] <= last)
            by = pd.DataFrame(L[ok]).groupby(P["date"][ok]).mean().mean() if ok.any() else None
            c["expert_skill"] = {} if by is None else {MODELS8[e]: V._skill(by[0], by[e]) for e in range(1, M8)}
            if k == 0 and ok.any():
                y = P["RET"][ok, hi]
                c["coverage80"] = {MODELS8[e]: float(((y >= out["FQ"][ok, e, hi, 0]) & (y <= out["FQ"][ok, e, hi, 4])).mean()) for e in COVERAGE}
            cells[f"{h}:{kind}"] = c
    return cells


# ---------------------------------------------------------------- 3) 실시간 예측
def dma_live(p_by_model: dict, weights: dict) -> np.ndarray:
    """자산 하나의 후보 확률 {이름: [기간, 사건]} → 8판 확률. 무게가 없는 칸·모르는 후보는 아는 후보끼리 다시 맞춘다."""
    ref = np.asarray(p_by_model["V6"], float)
    out = np.full_like(ref, np.nan)
    for hi, h in enumerate(HORIZONS):
        for e, ev in enumerate(EVENTS):
            w = np.asarray(weights.get(f"{h}:{ev}", [1.0] * len(POOL_NAMES)), float)
            p = np.array([np.asarray(p_by_model[nm], float)[hi, e] if nm in p_by_model else np.nan for nm in POOL_NAMES])
            ok = np.isfinite(p)
            if ok.any() and w[ok].sum() > 0:
                out[hi, e] = float((w[ok] * p[ok]).sum() / w[ok].sum())
    return out
