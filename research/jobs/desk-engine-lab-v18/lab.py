"""판단 엔진 공용 코드 18판 (desk-engine-lab-v18) — 10판 낙폭 확률을 (6판, 이론 낙폭 확률 BAR10, 기후 확률 CLIM) 세 성분의 섞기로 바꾸고,
섞기 비율은 층·기간마다 걸어 나가며 배우되 '기본값(10판 0.5·0.5·0)보다 낫다는 근거'가 있을 때만 움직인다.

규칙은 SPEC.md 에 고정되어 있다(결과를 보기 전에 고정 — 바꾸려면 새 id). 6·10판 파일은 고치지 않고 그대로 불러 쓴다:
  1) learn_mix18: 기간마다, 기준일이 속한 달의 첫날 s 에서 결과 날짜 < s 인 기준일들로 COMBOS(0.1 간격 단체 66개) 중 날짜별 평균 Brier 누적 합이 가장 작은 것을 고르고,
                  그것과 기본값의 날짜별 손실 차이를 결과가 끝난 해마다 묶은 t 값이 GATE_T 이상일 때만 쓴다(아니면 기본값). 끝난 기준일 MIN_DATES 개·해 MIN_BLOCKS 개 미만이면 기본값
  2) extend18   : 10판 extend10(BAR10·V10) 위에 V18 = 6판 + 낙폭만 a·6판 + b·BAR10 + c·CLIM(그 뒤 기간 누적 최댓값)
  3) score_layer18, dd_stats18, mix_stats18
  4) v18_live   : 마지막 섞기(끝난 기준일 전부로 같은 규칙)로 같은 계산
numpy·pandas 만 쓴다. 주문·엔진과 연결되어 있지 않다.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

LAB_VERSION = "desk-engine-lab/v18"
COMBOS = tuple((a / 10, b / 10, round((10 - a - b) / 10, 1)) for a in range(11) for b in range(11 - a))   # (6판, BAR10, CLIM)
DEFAULT = (0.5, 0.5, 0.0)                              # = 10판
I_DEFAULT = COMBOS.index(DEFAULT)
GATE_T = 2.0                                           # 배운 섞기를 쓰려면 해마다 묶은 손실 차이의 t 값이 이 이상
MIN_DATES = 120                                        # 결과가 끝난 기준일이 이만큼 모여야 배운다
MIN_BLOCKS = 10                                        # 결과가 끝난 해가 이만큼 모여야 t 값을 잰다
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
MODELS18 = L10.MODELS10 + ("V18",)
M18 = len(MODELS18)
I_V18 = M18 - 1
(I_CLIM, I_ENS1, I_HAR, I_V3, I_HARX5, I_ENS5, I_V3X5, I_V5, I_HARX6, I_ENS6, I_V3X6, I_V6) = range(L6.M6)
I_BAR10, I_V10 = L10.I_BAR10, L10.I_V10
I_DD = L10.I_DD
walk_one, merge6 = L6.walk_one, L6.merge6
assert len(COMBOS) == 66 and abs(sum(DEFAULT) - 1) < 1e-12 and DEFAULT[0] == L10.MIX


# ---------------------------------------------------------------- 1) 섞기 배우기
def _parts(p6, pbar, pclim) -> np.ndarray:
    """[..., 3] = (6판, BAR10, CLIM). BAR10·CLIM 을 모르면 그 자리에 6판(6판을 모르면 모두 nan)."""
    p6, pbar, pclim = (np.asarray(x, float) for x in (p6, pbar, pclim))
    return np.stack([p6, np.where(np.isfinite(pbar), pbar, p6), np.where(np.isfinite(pclim), pclim, p6)], axis=-1)


def _choose(per_o: np.ndarray, cum: np.ndarray, yr: np.ndarray, k: int) -> int:
    """끝난 기준일 앞쪽 k 개로 고른 COMBOS 색인(근거가 없으면 I_DEFAULT)."""
    if k < MIN_DATES:
        return I_DEFAULT
    best = int(np.argmin(cum[k - 1]))
    if best == I_DEFAULT:
        return I_DEFAULT
    diff = per_o[:k, I_DEFAULT] - per_o[:k, best]                  # 양수 = 배운 섞기가 나음
    y = yr[:k] - yr[:k].min()
    cnt = np.bincount(y)
    has = cnt > 0
    if has.sum() < MIN_BLOCKS:
        return I_DEFAULT
    bm = np.bincount(y, weights=diff)[has] / cnt[has]
    sd = bm.std(ddof=1)
    if not np.isfinite(sd) or sd <= 0:                              # 해마다 똑같은 차이: 부호만 본다
        return best if bm.mean() > 0 else I_DEFAULT
    t = bm.mean() / (sd / np.sqrt(len(bm)))
    return best if t >= GATE_T else I_DEFAULT


def learn_mix18(date: np.ndarray, end: np.ndarray, p6: np.ndarray, pbar: np.ndarray, pclim: np.ndarray, truth: np.ndarray) -> tuple:
    """기간 하나: 점마다 (기준일, 결과 날짜, 6판·BAR10·CLIM 낙폭, 실제 0/1) → (점마다 섞기 [n, 3], 마지막 섞기 (3,), 배운 섞기를 쓴 점의 비율).
    기준일이 속한 달의 첫날 s 에서 결과 날짜 < s 인 기준일들(6판·실제를 아는 점)로 고른다. 마지막 섞기는 끝난 기준일 전부로 같은 규칙."""
    date = np.asarray(date, "datetime64[D]")
    end = np.asarray(end, "datetime64[D]")
    C = np.asarray(COMBOS)
    W = np.tile(np.asarray(DEFAULT), (len(date), 1))
    X = _parts(p6, pbar, pclim)
    truth = np.asarray(truth, float)
    ok = np.isfinite(X).all(axis=1) & np.isfinite(truth)
    if not ok.any():
        return W, DEFAULT, 0.0
    loss = (X[ok] @ C.T - truth[ok, None]) ** 2
    ud, inv = np.unique(date[ok], return_inverse=True)
    per = np.zeros((len(ud), len(C)))
    np.add.at(per, inv, loss)
    per /= np.bincount(inv, minlength=len(ud))[:, None]
    mature_i = np.full(len(ud), np.iinfo("int64").min)              # 1970 전 날짜는 음수다
    np.maximum.at(mature_i, inv, end[ok].astype("int64"))
    mature = mature_i.astype("datetime64[D]")
    o = np.argsort(mature, kind="stable")
    ms, per_o = mature[o], per[o]
    cum = np.cumsum(per_o, axis=0)
    yr = ms.astype("datetime64[Y]").astype("int64")
    month = date.astype("datetime64[M]")
    um, minv = np.unique(month, return_inverse=True)
    pick = np.array([_choose(per_o, cum, yr, int(np.searchsorted(ms, m.astype("datetime64[D]"), side="left"))) for m in um])
    W = C[pick[minv]]
    last = COMBOS[_choose(per_o, cum, yr, len(ms))]
    return W, last, float((pick[minv] != I_DEFAULT).mean())


def mix18(p6: np.ndarray, pbar: np.ndarray, pclim: np.ndarray, w: np.ndarray) -> np.ndarray:
    """[..., 기간] → a·6판 + b·BAR10 + c·CLIM(w 는 [..., 기간, 3] 또는 [3]·[기간, 3]; 모르는 성분은 6판으로 채움, 6판을 모르면 BAR10, 둘 다 모르면 nan).
    그 뒤 기간 누적 최댓값(10판 v10_dd 와 같음). w = DEFAULT 면 10판 v10_dd 와 같다."""
    p6 = np.asarray(p6, float)
    pbar = np.asarray(pbar, float)
    X = _parts(p6, pbar, pclim)
    w = np.broadcast_to(np.asarray(w, float), X.shape)
    mix = np.where(np.isfinite(p6), (X * w).sum(axis=-1), pbar)
    run = np.fmax.accumulate(np.where(np.isfinite(mix), mix, -np.inf), axis=-1)
    return np.where(np.isfinite(mix), run, np.nan)


# ---------------------------------------------------------------- 2) V18
def extend18(out: dict, P: dict) -> dict:
    """10판 extend10(MODELS10) + V18(낙폭만 세 성분 섞기, 나머지 6판). out['mix'] = 기간별 마지막 섞기·배운 비율, out['W'] = 점마다 섞기 [n, 기간, 3]."""
    o = L10.extend10(out, P)
    fp6 = o["FP"][:, I_V6].astype(float)
    pbar = o["FP"][:, I_BAR10, :, I_DD].astype(float)
    pclim = o["FP"][:, I_CLIM, :, I_DD].astype(float)
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])
    W = np.tile(np.asarray(DEFAULT), (len(P["date"]), len(HORIZONS), 1))
    mix = {}
    for hi, h in enumerate(HORIZONS):
        w_pt, last, share = learn_mix18(P["date"], P["END"][:, hi], fp6[:, hi, I_DD], pbar[:, hi], pclim[:, hi], truth[:, hi, I_DD])
        W[:, hi] = w_pt
        mix[str(h)] = {"w_last": list(last), "learned_share": round(share, 4)}
    fp18 = fp6.copy()
    fp18[:, :, I_DD] = mix18(fp6[:, :, I_DD], pbar, pclim, W)
    o["FQ"] = np.concatenate([o["FQ"], o["FQ"][:, I_V6:I_V6 + 1]], axis=1)
    o["LQ"] = np.concatenate([o["LQ"], o["LQ"][:, I_V6:I_V6 + 1]], axis=1)
    o["FP"] = np.concatenate([o["FP"], fp18[:, None].astype(np.float32)], axis=1)
    o["LB"] = np.concatenate([o["LB"], ((fp18 - truth) ** 2)[:, None]], axis=1)
    o["mix"], o["W"] = mix, W
    return o


def mix_stats18(P: dict, out: dict, eras: list) -> dict:
    """기간마다 마지막 섞기, 배운 섞기를 쓴 점의 비율, 시대별 평균 섞기(6판·BAR10·CLIM)와 배운 비율."""
    res = {}
    default = np.asarray(DEFAULT)
    for hi, h in enumerate(HORIZONS):
        d = dict(out["mix"][str(h)])
        d["by_era"] = {}
        for nm, lo, hi_ in eras:
            sel = (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))
            if sel.any():
                w = out["W"][sel, hi]
                d["by_era"][nm] = {"w": [round(float(x), 3) for x in w.mean(axis=0)],
                                   "learned": round(float((np.abs(w - default).sum(axis=1) > 1e-9).mean()), 3)}
        res[str(h)] = d
    return res


def dd_stats18(P: dict, out: dict, eras: list, judged_end: str) -> dict:
    """낙폭 칸마다(판정 기간, 결과를 아는 점): 실제 빈도와 6판·BAR10·CLIM·V10·V18 평균 확률(전체·시대별)."""
    res = {}
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])[:, :, I_DD]
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    fp = out["FP"][:, :, :, I_DD].astype(float)
    r = lambda x: None if not np.isfinite(x) else round(float(x), 4)  # noqa: E731
    for hi, h in enumerate(HORIZONS):
        ok = (np.isfinite(truth[:, hi]) & np.isfinite(fp[:, I_V18, hi]) & np.isfinite(fp[:, I_V10, hi])
              & (P["END"][:, hi] <= np.datetime64(judged_end)) & (P["date"] >= first) & (P["date"] <= last))
        if not ok.any():
            continue

        def means(sel):
            return {"rate": r(truth[sel, hi].mean()), "V6": r(fp[sel, I_V6, hi].mean()), "BAR10": r(fp[sel, I_BAR10, hi].mean()),
                    "CLIM": r(np.nanmean(fp[sel, I_CLIM, hi])), "V10": r(fp[sel, I_V10, hi].mean()), "V18": r(fp[sel, I_V18, hi].mean()),
                    "n": int(sel.sum())}

        d = means(ok)
        d["by_era"] = {nm: means(ok & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))) for nm, lo, hi_ in eras
                       if (ok & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))).any()}
        res[str(h)] = d
    return res


# ---------------------------------------------------------------- 3) 점수
COMPARES = (("vs_clim", I_V18, I_CLIM), ("vs_v1", I_V18, I_ENS1), ("vs_v10", I_V18, I_V10), ("vs_v6", I_V18, I_V6), ("vs_bar", I_V18, I_BAR10),
            ("vs_v5", I_V18, I_V5), ("v10_vs_v1", I_V10, I_ENS1), ("v10_vs_v6", I_V10, I_V6),
            ("v6_vs_v1", I_V6, I_ENS1), ("v5_vs_v1", I_V5, I_ENS1), ("v3_vs_v1", I_V3, I_ENS1), ("v1_vs_clim", I_ENS1, I_CLIM),
            ("v6_vs_clim", I_V6, I_CLIM))


def score_layer18(P: dict, out: dict, eras: list, judged_end: str, alpha_family: float) -> dict:
    """칸(기간 × 종류)마다: V18 대 CLIM(표시 등급)·대 ENS1(판정)·대 V10·V6·BAR10·V5, V10·V6·V5·V3 대 ENS1(같은 실행 재현), 모형별 기량."""
    cells = {}
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    for hi, h in enumerate(HORIZONS):
        for k, kind in enumerate(KINDS):
            L = L2.cell_loss(out, hi, k)
            if not np.isfinite(L[:, I_V18]).any():
                continue
            c = {nm: L2.compare(P, L, m, b, hi, eras, judged_end, alpha_family) for nm, m, b in COMPARES}
            ok = np.isfinite(L).all(axis=1) & (P["END"][:, hi] <= np.datetime64(judged_end)) & (P["date"] >= first) & (P["date"] <= last)
            by = pd.DataFrame(L[ok]).groupby(P["date"][ok]).mean().mean() if ok.any() else None
            c["expert_skill"] = {} if by is None else {MODELS18[e]: V._skill(by[0], by[e]) for e in range(1, M18)}
            cells[f"{h}:{kind}"] = c
    return cells


# ---------------------------------------------------------------- 4) 실시간 예측
def v18_live(q6: np.ndarray, p6: np.ndarray, pclim: np.ndarray, w_last) -> tuple:
    """자산 하나의 6판 분위수 [기간, 분위수]·확률 [기간, 사건], CLIM 확률 [기간, 사건], 기간별 마지막 섞기 [기간, 3] → (BAR10 낙폭 [기간], V18 확률 [기간, 사건])."""
    q6 = np.asarray(q6, float)
    p18 = np.asarray(p6, float).copy()
    pbar = L10.barrier_dd(q6)
    pbar = np.where(np.isfinite(p18[:, I_DD]), pbar, np.nan)
    p18[:, I_DD] = mix18(p18[:, I_DD], pbar, np.asarray(pclim, float)[:, I_DD], np.asarray(w_last, float))
    return pbar, p18
