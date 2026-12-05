"""판단 엔진 공용 코드 17판 (desk-engine-lab-v17) — 10판 낙폭 규칙의 고정 섞기 비율(0.5)을 층·기간마다 걸어 나가며 배운 비율로 바꾼다.

규칙은 SPEC.md 에 고정되어 있다(결과를 보기 전에 고정 — 바꾸려면 새 id). 6·10판 파일은 고치지 않고 그대로 불러 쓴다:
  1) learn_mix : 기간마다, 기준일 d 의 섞기 비율 w(d) = 결과 날짜 < d 인 기준일들의 '날짜별 평균 Brier' 누적 합이 가장 작은 GRID 값.
                 끝난 기준일이 MIN_DATES 개보다 적으면 W0(= 10판 0.5). 확장 창, 가중 없음. 섞기 전 값(누적 최댓값 전)으로 배운다
  2) extend17  : 10판 extend10(BAR10·V10) 위에 V17 = 6판 + 낙폭만 w·6판 + (1 − w)·BAR10(그 뒤 기간 누적 최댓값, 10판과 같은 방식)
  3) score_layer17, dd_stats17, mix_stats(w 의 시대별 평균·마지막 값)
  4) v17_live  : 마지막 w(끝난 기준일 전부로 배운 값)로 10판 v10_dd 와 같은 계산
numpy·pandas 만 쓴다. 주문·엔진과 연결되어 있지 않다.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

LAB_VERSION = "desk-engine-lab/v17"
GRID = tuple(round(0.1 * k, 1) for k in range(11))     # w 후보: 0(BAR10 단독) … 1(6판 단독)
W0 = 0.5                                               # 기록이 모자랄 때(= 10판 MIX)
MIN_DATES = 120                                        # 결과가 끝난 기준일이 이만큼 모여야 배운 w 를 쓴다
_HERE = Path(__file__).resolve().parent


def v10():
    """10판 lab 모듈(고치지 않는다)."""
    name = "desk_engine_lab_v10"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, _HERE.parent / "desk-engine-lab-v10" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


L10 = v10()
L6, L3, L2, V = L10.L6, L10.L3, L10.L2, L10.V
HORIZONS, TAUS, EVENTS, KINDS, H = V.HORIZONS, V.TAUS, V.EVENTS, V.KINDS, V.H
MODELS17 = L10.MODELS10 + ("V17",)
M17 = len(MODELS17)
I_V17 = M17 - 1
(I_CLIM, I_ENS1, I_HAR, I_V3, I_HARX5, I_ENS5, I_V3X5, I_V5, I_HARX6, I_ENS6, I_V3X6, I_V6) = range(L6.M6)
I_BAR10, I_V10 = L10.I_BAR10, L10.I_V10
I_DD = L10.I_DD
walk_one, merge6 = L6.walk_one, L6.merge6
assert W0 == L10.MIX and W0 in GRID


# ---------------------------------------------------------------- 1) 섞기 비율 배우기
def learn_mix(date: np.ndarray, end: np.ndarray, p6: np.ndarray, pbar: np.ndarray, truth: np.ndarray) -> tuple:
    """기간 하나: 점마다 (기준일, 결과 날짜, 6판 낙폭, BAR10 낙폭, 실제 0/1) → (점마다 w, 마지막 w, 배운 w 를 쓴 점의 비율).
    기준일 d 의 w = 결과 날짜 < d 인 기준일들(셋 다 아는 점만)의 날짜별 평균 Brier 를 GRID 마다 누적한 합이 가장 작은 값(같으면 작은 w).
    그런 기준일이 MIN_DATES 개보다 적으면 W0. 마지막 w 는 끝난 기준일 전부로 배운 값(실시간용)."""
    date = np.asarray(date, "datetime64[D]")
    end = np.asarray(end, "datetime64[D]")
    p6, pbar, truth = (np.asarray(x, float) for x in (p6, pbar, truth))
    w_pt = np.full(len(date), W0)
    ok = np.isfinite(p6) & np.isfinite(pbar) & np.isfinite(truth)
    if not ok.any():
        return w_pt, W0, 0.0
    g = np.asarray(GRID)
    loss = ((g[None, :] * p6[ok, None] + (1.0 - g[None, :]) * pbar[ok, None]) - truth[ok, None]) ** 2
    ud, inv = np.unique(date[ok], return_inverse=True)
    per = np.zeros((len(ud), len(g)))
    np.add.at(per, inv, loss)
    per /= np.bincount(inv, minlength=len(ud))[:, None]
    mature_i = np.full(len(ud), np.iinfo("int64").min)              # 1970 전 날짜는 음수다
    np.maximum.at(mature_i, inv, end[ok].astype("int64"))         # 그 기준일의 마지막 결과 날짜(모든 점의 결과가 끝나야 '끝난 기준일')
    mature = mature_i.astype("datetime64[D]")
    o = np.argsort(mature, kind="stable")
    ms, cum = mature[o], np.cumsum(per[o], axis=0)
    n_done = np.searchsorted(ms, date, side="left")                # 결과 날짜 < 기준일 인 기준일 수
    use = n_done >= MIN_DATES
    if use.any():
        w_pt[use] = g[np.argmin(cum[n_done[use] - 1], axis=1)]
    w_last = float(g[np.argmin(cum[-1])]) if len(ms) >= MIN_DATES else W0
    return w_pt, w_last, float(use.mean())


def mix17(p6: np.ndarray, pbar: np.ndarray, w: np.ndarray) -> np.ndarray:
    """[..., 기간] → w·6판 + (1 − w)·BAR10(w 는 [..., 기간] 또는 [기간]). 한쪽만 알면 그쪽, 둘 다 모르면 nan. 그 뒤 기간 누적 최댓값(10판 v10_dd 와 같음)."""
    p6 = np.asarray(p6, float)
    pbar = np.asarray(pbar, float)
    w = np.broadcast_to(np.asarray(w, float), p6.shape)
    mix = np.where(np.isfinite(p6) & np.isfinite(pbar), w * p6 + (1.0 - w) * pbar, np.where(np.isfinite(p6), p6, pbar))
    run = np.fmax.accumulate(np.where(np.isfinite(mix), mix, -np.inf), axis=-1)
    return np.where(np.isfinite(mix), run, np.nan)


# ---------------------------------------------------------------- 2) V17
def extend17(out: dict, P: dict) -> dict:
    """10판 extend10(MODELS10) + V17(낙폭만 배운 비율로 섞은 값, 나머지 6판). out['mix'] = 기간별 마지막 w·배운 w 를 쓴 비율, out['W'] = 점마다 w."""
    o = L10.extend10(out, P)
    fp6 = o["FP"][:, I_V6].astype(float)
    pbar = o["FP"][:, I_BAR10, :, I_DD].astype(float)
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])
    W = np.full((len(P["date"]), len(HORIZONS)), W0)
    mix = {}
    for hi, h in enumerate(HORIZONS):
        w_pt, w_last, share = learn_mix(P["date"], P["END"][:, hi], fp6[:, hi, I_DD], pbar[:, hi], truth[:, hi, I_DD])
        W[:, hi] = w_pt
        mix[str(h)] = {"w_last": w_last, "learned_share": round(share, 4)}
    fp17 = fp6.copy()
    fp17[:, :, I_DD] = mix17(fp6[:, :, I_DD], pbar, W)
    o["FQ"] = np.concatenate([o["FQ"], o["FQ"][:, I_V6:I_V6 + 1]], axis=1)
    o["LQ"] = np.concatenate([o["LQ"], o["LQ"][:, I_V6:I_V6 + 1]], axis=1)
    o["FP"] = np.concatenate([o["FP"], fp17[:, None].astype(np.float32)], axis=1)
    o["LB"] = np.concatenate([o["LB"], ((fp17 - truth) ** 2)[:, None]], axis=1)
    o["mix"], o["W"] = mix, W
    return o


def mix_stats(P: dict, out: dict, eras: list) -> dict:
    """기간마다 마지막 w, 배운 w 를 쓴 점의 비율, 시대별 평균 w(그 시대 기준일 점)."""
    res = {}
    for hi, h in enumerate(HORIZONS):
        d = dict(out["mix"][str(h)])
        d["by_era"] = {}
        for nm, lo, hi_ in eras:
            sel = (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))
            if sel.any():
                d["by_era"][nm] = round(float(out["W"][sel, hi].mean()), 3)
        res[str(h)] = d
    return res


def dd_stats17(P: dict, out: dict, eras: list, judged_end: str) -> dict:
    """낙폭 칸마다(판정 기간, 결과를 아는 점): 실제 빈도와 6판·BAR10·V10·V17 평균 확률(전체·시대별)."""
    res = {}
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])[:, :, I_DD]
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    fp = out["FP"][:, :, :, I_DD].astype(float)
    r = lambda x: None if not np.isfinite(x) else round(float(x), 4)  # noqa: E731
    for hi, h in enumerate(HORIZONS):
        ok = (np.isfinite(truth[:, hi]) & np.isfinite(fp[:, I_V17, hi]) & np.isfinite(fp[:, I_V10, hi])
              & (P["END"][:, hi] <= np.datetime64(judged_end)) & (P["date"] >= first) & (P["date"] <= last))
        if not ok.any():
            continue

        def means(sel):
            return {"rate": r(truth[sel, hi].mean()), "V6": r(fp[sel, I_V6, hi].mean()), "BAR10": r(fp[sel, I_BAR10, hi].mean()),
                    "V10": r(fp[sel, I_V10, hi].mean()), "V17": r(fp[sel, I_V17, hi].mean()), "n": int(sel.sum())}

        d = means(ok)
        d["by_era"] = {nm: means(ok & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))) for nm, lo, hi_ in eras
                       if (ok & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))).any()}
        res[str(h)] = d
    return res


# ---------------------------------------------------------------- 3) 점수
COMPARES = (("vs_clim", I_V17, I_CLIM), ("vs_v1", I_V17, I_ENS1), ("vs_v10", I_V17, I_V10), ("vs_v6", I_V17, I_V6), ("vs_bar", I_V17, I_BAR10),
            ("vs_v5", I_V17, I_V5), ("v10_vs_v1", I_V10, I_ENS1), ("v10_vs_v6", I_V10, I_V6),
            ("v6_vs_v1", I_V6, I_ENS1), ("v5_vs_v1", I_V5, I_ENS1), ("v3_vs_v1", I_V3, I_ENS1), ("v1_vs_clim", I_ENS1, I_CLIM),
            ("v6_vs_clim", I_V6, I_CLIM))


def score_layer17(P: dict, out: dict, eras: list, judged_end: str, alpha_family: float) -> dict:
    """칸(기간 × 종류)마다: V17 대 CLIM(표시 등급)·대 ENS1(판정)·대 V10·V6·BAR10·V5, V10·V6·V5·V3 대 ENS1(같은 실행 재현), 모형별 기량."""
    cells = {}
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    for hi, h in enumerate(HORIZONS):
        for k, kind in enumerate(KINDS):
            L = L2.cell_loss(out, hi, k)
            if not np.isfinite(L[:, I_V17]).any():
                continue
            c = {nm: L2.compare(P, L, m, b, hi, eras, judged_end, alpha_family) for nm, m, b in COMPARES}
            ok = np.isfinite(L).all(axis=1) & (P["END"][:, hi] <= np.datetime64(judged_end)) & (P["date"] >= first) & (P["date"] <= last)
            by = pd.DataFrame(L[ok]).groupby(P["date"][ok]).mean().mean() if ok.any() else None
            c["expert_skill"] = {} if by is None else {MODELS17[e]: V._skill(by[0], by[e]) for e in range(1, M17)}
            cells[f"{h}:{kind}"] = c
    return cells


# ---------------------------------------------------------------- 4) 실시간 예측
def v17_live(q6: np.ndarray, p6: np.ndarray, w_last) -> tuple:
    """자산 하나의 6판 분위수 [기간, 분위수]·확률 [기간, 사건], 기간별 마지막 w [기간] → (BAR10 낙폭 [기간], V17 확률 [기간, 사건])."""
    q6 = np.asarray(q6, float)
    p17 = np.asarray(p6, float).copy()
    pbar = L10.barrier_dd(q6)
    pbar = np.where(np.isfinite(p17[:, I_DD]), pbar, np.nan)
    p17[:, I_DD] = mix17(p17[:, I_DD], pbar, np.asarray(w_last, float))
    return pbar, p17
