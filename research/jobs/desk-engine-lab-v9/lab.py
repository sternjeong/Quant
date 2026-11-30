"""판단 엔진 공용 코드 9판 (desk-engine-lab-v9) — 6판 하나의 눈금 고치기(분위수 퍼짐·사건 확률 온도, 격자에서 고르고 잊으면서 쌓기).

규칙은 SPEC.md 에 고정되어 있다(결과를 보기 전에 고정 — 바꾸려면 새 id). 6판 파일은 고치지 않고 그대로 불러 쓴다:
  1) 걸어 나가기·비교 모형 12개는 6판 그대로(walk_one·merge6)
  2) calib_walk : 기준일마다 그날까지 '결과가 실현된' 점의 손실을 같은 날 한 표·잊음 계수로 쌓아, 격자에서 가장 작은 값을 고른다
                  — 기간마다 아래쪽·위쪽 퍼짐(s_lo·s_hi), 기간·사건마다 온도(t). 자료가 없으면 1.0 = 6판
  3) extend9  : 비교 모형 12개 + V9
  4) score_layer9, calib_live
numpy·pandas 만 쓴다. 주문·엔진과 연결되어 있지 않다.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Callable, Optional

import numpy as np
import pandas as pd

LAB_VERSION = "desk-engine-lab/v9"
FORGET = 0.99                                                  # 기준일마다 지난 손실에 곱하는 잊음 계수(8판과 같다)
GRID_S = np.round(np.arange(0.70, 1.3001, 0.02), 2)            # 퍼짐 격자(중앙값 기준 배율) 31개
GRID_T = np.round(np.arange(0.50, 1.5001, 0.05), 2)            # 온도 격자(logit 배율) 21개
LOW, HIGH = (0, 1), (3, 4)                                     # TAUS 색인: 0.10·0.25 / 0.75·0.90 (0.50 = 중앙값은 그대로)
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
MODELS9 = L6.MODELS6 + ("V9",)
M9 = len(MODELS9)
I_V9 = M9 - 1
(I_CLIM, I_ENS1, I_HAR, I_V3, I_HARX5, I_ENS5, I_V3X5, I_V5, I_HARX6, I_ENS6, I_V3X6, I_V6) = range(L6.M6)
walk_one, walk_tags, merge6, variants, extended_frames6 = L6.walk_one, L6.walk_tags, L6.merge6, L6.variants, L6.extended_frames6
_TAU = np.asarray(TAUS, float)


def logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(p, float), P_CLIP, 1.0 - P_CLIP)
    return np.log(p / (1.0 - p))


def sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30.0, 30.0)))


def _order(grid: np.ndarray) -> np.ndarray:
    """1.0 에 가까운 순서(동점이면 앞 = 1.0 에 가까운 값을 고른다)."""
    return np.argsort(np.abs(grid - 1.0), kind="stable")


def spread(q: np.ndarray, s_lo, s_hi) -> np.ndarray:
    """q[..., 분위수 5] → 중앙값 기준 아래쪽 s_lo·위쪽 s_hi 배. 순서는 유지된다(배율 > 0)."""
    q = np.asarray(q, float)
    m = q[..., 2:3]
    out = q.copy()
    out[..., list(LOW)] = m + np.asarray(s_lo)[..., None] * (q[..., list(LOW)] - m)
    out[..., list(HIGH)] = m + np.asarray(s_hi)[..., None] * (q[..., list(HIGH)] - m)
    return out


def temper(p: np.ndarray, t) -> np.ndarray:
    """logit p' = t · logit p. 모르는 확률은 그대로(nan)."""
    p = np.asarray(p, float)
    return np.where(np.isfinite(p), sigmoid(np.asarray(t) * logit(p)), np.nan)


# ---------------------------------------------------------------- 1) 격자 고르기
def accumulate(loss: np.ndarray, valid: np.ndarray, di: np.ndarray, ridx: np.ndarray, J: int) -> np.ndarray:
    """loss[점, 격자] → (실현 기준일마다 들어온 손실 합 [J+1, 격자], 들어온 점 수 [J+1]). 점은 실현 기준일 ridx 에 들어오고,
    같은 기준일(di)의 점끼리 한 표. 고르기는 _pick: S_j = FORGET · S_{j−1} + acc_j, argmin(동점이면 1.0 에 가까운 쪽), 들어온 점이 없으면 1.0."""
    G = loss.shape[1]
    cnt = np.bincount(di[valid], minlength=J).astype(float)
    per = np.where(valid, 1.0 / np.maximum(cnt[di], 1.0), 0.0)
    acc = np.zeros((J + 1, G))
    np.add.at(acc, ridx[valid], np.where(valid[:, None], loss, 0.0)[valid] * per[valid, None])
    seen = np.zeros(J + 1)
    np.add.at(seen, ridx[valid], 1.0)
    return acc, seen


def _pick(acc: np.ndarray, seen: np.ndarray, grid: np.ndarray, J: int) -> np.ndarray:
    order = _order(grid)
    one = int(order[0])
    pick = np.full(J, one, dtype=int)
    S = np.zeros(acc.shape[1])
    any_seen = False
    for j in range(J):
        S = FORGET * S + acc[j]
        any_seen = any_seen or seen[j] > 0
        if any_seen:
            pick[j] = int(order[np.argmin(S[order])])
    return pick


def calib_walk(P: dict, FQ6: np.ndarray, FP6: np.ndarray, progress: Optional[Callable[[int, int], None]] = None) -> dict:
    """FQ6[점, 기간, 분위수], FP6[점, 기간, 사건](6판). 기준일 D 의 값은 D 까지 결과가 실현된(END ≤ D) 점의 손실만으로 고른다.
    분위수: 아래쪽 두 분위수의 핀볼 합으로 s_lo, 위쪽 두 분위수로 s_hi(중앙값은 그대로). 사건: 로그 점수로 t."""
    n = len(P["date"])
    E = len(EVENTS)
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])
    FQ6 = np.asarray(FQ6, float)
    FP6 = np.asarray(FP6, float)
    udates, di = np.unique(P["date"], return_inverse=True)
    J = len(udates)
    FQ9 = FQ6.copy()
    FP9 = FP6.copy()
    S_LO = np.ones((J, H))
    S_HI = np.ones((J, H))
    T = np.ones((J, H, E))
    for hi in range(H):
        end = P["END"][:, hi]
        known = ~np.isnat(end)
        ridx = np.full(n, J, dtype=int)
        ridx[known] = np.searchsorted(udates, end[known], side="left")
        y = P["RET"][:, hi]
        q = FQ6[:, hi]
        m = q[:, 2]
        okq = np.isfinite(y) & np.isfinite(q).all(axis=1)
        for idx, store in ((LOW, S_LO), (HIGH, S_HI)):
            d = np.where(okq[:, None], q[:, list(idx)] - m[:, None], 0.0)                      # [n, 2]
            qg = m[:, None, None] + GRID_S[None, :, None] * d[:, None, :]                      # [n, G, 2]
            e = np.where(okq, y, 0.0)[:, None, None] - qg
            tau = _TAU[list(idx)]
            loss = np.maximum(tau * e, (tau - 1.0) * e).sum(axis=-1)
            acc, seen = accumulate(loss, okq, di, ridx, J)
            store[:, hi] = GRID_S[_pick(acc, seen, GRID_S, J)]
        FQ9[:, hi] = np.where(np.isfinite(q), spread(q, S_LO[di, hi], S_HI[di, hi]), q)
        for ev in range(E):
            p = FP6[:, hi, ev]
            yy = truth[:, hi, ev]
            okp = np.isfinite(p) & np.isfinite(yy)
            if not okp.any():
                continue
            z = logit(np.where(okp, p, 0.5))
            pg = np.clip(sigmoid(GRID_T[None, :] * z[:, None]), P_CLIP, 1.0 - P_CLIP)
            yv = np.where(okp, yy, 0.0)[:, None]
            loss = -(yv * np.log(pg) + (1.0 - yv) * np.log(1.0 - pg))
            acc, seen = accumulate(loss, okp, di, ridx, J)
            T[:, hi, ev] = GRID_T[_pick(acc, seen, GRID_T, J)]
            FP9[:, hi, ev] = temper(p, T[di, hi, ev])
        if progress:
            progress(hi + 1, H)
    return {"FQ9": FQ9.astype(np.float32), "FP9": FP9.astype(np.float32), "s_lo": S_LO, "s_hi": S_HI, "t": T, "dates": udates, "truth": truth}


def extend9(out: dict, cal: dict, P: dict) -> dict:
    """비교 모형 12개 + V9(분위수 = 퍼짐을 고친 6판, 확률 = 온도를 고친 6판)."""
    o = dict(out)
    fq9 = cal["FQ9"]
    y = P["RET"]
    lq9 = np.stack([V.pinball(y[:, hi], fq9[:, hi].astype(float)) for hi in range(H)], axis=1)
    o["FQ"] = np.concatenate([out["FQ"], fq9[:, None]], axis=1)
    o["LQ"] = np.concatenate([out["LQ"], lq9[:, None]], axis=1)
    o["FP"] = np.concatenate([out["FP"], cal["FP9"][:, None]], axis=1)
    o["LB"] = np.concatenate([out["LB"], ((cal["FP9"].astype(float) - cal["truth"]) ** 2)[:, None]], axis=1)
    return o


def calib_stats(cal: dict, eras: list, has_event: Optional[np.ndarray] = None) -> dict:
    """마지막 값(실시간용)·시대별 평균·기준일 전체 평균. 분위수 'h' → {s_lo, s_hi}, 사건 'h:사건' → t."""
    dates = cal["dates"]
    r = lambda x: round(float(x), 4)  # noqa: E731
    out = {"grid_s": [float(x) for x in GRID_S], "grid_t": [float(x) for x in GRID_T], "forget": FORGET, "last_date": str(dates[-1]) if len(dates) else None,
           "spread": {}, "temper": {}}

    def summ(a):
        d = {"last": r(a[-1]), "mean": r(a.mean())}
        d["by_era"] = {nm: r(a[(dates >= np.datetime64(lo)) & (dates <= np.datetime64(hi_))].mean()) for nm, lo, hi_ in eras
                       if ((dates >= np.datetime64(lo)) & (dates <= np.datetime64(hi_))).any()}
        return d

    for hi, h in enumerate(HORIZONS):
        if not len(dates):
            break
        out["spread"][str(h)] = {"s_lo": summ(cal["s_lo"][:, hi]), "s_hi": summ(cal["s_hi"][:, hi])}
        for e, ev in enumerate(EVENTS):
            if has_event is not None and not has_event[hi, e]:
                continue
            out["temper"][f"{h}:{ev}"] = summ(cal["t"][:, hi, e])
    return out


# ---------------------------------------------------------------- 2) 점수
COMPARES = (("vs_clim", I_V9, I_CLIM), ("vs_v1", I_V9, I_ENS1), ("vs_v6", I_V9, I_V6), ("vs_v5", I_V9, I_V5), ("vs_v3", I_V9, I_V3),
            ("v6_vs_v1", I_V6, I_ENS1), ("v5_vs_v1", I_V5, I_ENS1), ("v3_vs_v1", I_V3, I_ENS1), ("v1_vs_clim", I_ENS1, I_CLIM),
            ("v6_vs_clim", I_V6, I_CLIM))
COVERAGE = (I_ENS1, I_V6, I_V9)


def score_layer9(P: dict, out: dict, eras: list, judged_end: str, alpha_family: float) -> dict:
    """칸(기간 × 종류)마다: V9 대 CLIM(표시 등급)·대 ENS1(판정)·대 V6·V5·V3, V6·V5·V3 대 ENS1(같은 실행 재현), 모형별 기량,
    80%·50% 구간 적중(ENS1·V6·V9)."""
    cells = {}
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    for hi, h in enumerate(HORIZONS):
        for k, kind in enumerate(KINDS):
            L = L2.cell_loss(out, hi, k)
            if not np.isfinite(L[:, I_V9]).any():
                continue
            c = {nm: L2.compare(P, L, m, b, hi, eras, judged_end, alpha_family) for nm, m, b in COMPARES}
            ok = np.isfinite(L).all(axis=1) & (P["END"][:, hi] <= np.datetime64(judged_end)) & (P["date"] >= first) & (P["date"] <= last)
            by = pd.DataFrame(L[ok]).groupby(P["date"][ok]).mean().mean() if ok.any() else None
            c["expert_skill"] = {} if by is None else {MODELS9[e]: V._skill(by[0], by[e]) for e in range(1, M9)}
            if k == 0 and ok.any():
                y = P["RET"][ok, hi]
                fq = out["FQ"][ok]
                c["coverage80"] = {MODELS9[e]: float(((y >= fq[:, e, hi, 0]) & (y <= fq[:, e, hi, 4])).mean()) for e in COVERAGE}
                c["coverage50"] = {MODELS9[e]: float(((y >= fq[:, e, hi, 1]) & (y <= fq[:, e, hi, 3])).mean()) for e in COVERAGE}
            cells[f"{h}:{kind}"] = c
    return cells


# ---------------------------------------------------------------- 3) 실시간 예측
def calib_live(q6: np.ndarray, p6: np.ndarray, stats: dict) -> tuple:
    """자산 하나의 6판 분위수 [기간, 분위수]·확률 [기간, 사건] → 9판. 값이 없는 칸은 1.0(6판 그대로)."""
    q6 = np.asarray(q6, float)
    p6 = np.asarray(p6, float)
    q9, p9 = q6.copy(), p6.copy()
    for hi, h in enumerate(HORIZONS):
        sp = stats["spread"].get(str(h))
        if sp is not None and np.isfinite(q6[hi]).all():
            q9[hi] = spread(q6[hi], sp["s_lo"]["last"], sp["s_hi"]["last"])
        for e, ev in enumerate(EVENTS):
            tt = stats["temper"].get(f"{h}:{ev}")
            if tt is not None:
                p9[hi, e] = temper(p6[hi, e], tt["last"])
    return q9, p9
