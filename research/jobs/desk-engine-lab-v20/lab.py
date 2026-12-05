"""판단 엔진 공용 코드 20판 (desk-engine-lab-v20) — 업종의 15% 낙폭 확률을 '요인 구조' 변동성으로 낸 이론 낙폭 확률(FAC20)과 6판의 반반으로(배우는 값 없음).

10판 BAR10 은 업종 자기 6판 분위수의 폭을 σ 로 쓴다. 20판은 업종 수익 = b·시장 + 고유 부분으로 나눠 σ_F² = b²·σ_M² + σ_e²·h 를 쓴다.
σ_M 은 같은 기준일 **시장 층** 6판 분위수의 폭이다(시장 층은 범위 보정·VIX 를 쓰고, 낙폭 63일 기량이 1판 대비 +0.05 로 업종 층 +0.012 보다 크다).
b 는 기준일까지 252일 일 로그 수익의 회귀 기울기, σ_e² 는 최근 63일 같은 b 의 잔차 분산(일 단위)이다.

규칙은 SPEC.md 에 고정되어 있다(결과를 보기 전에 고정 — 바꾸려면 새 id). 6·10판 파일은 고치지 않고 그대로 불러 쓴다:
  1) factor_inputs : 업종 일 수익(단순) · 시장 로그 가격 → 점마다 b, σ_e²(기준일 종가까지)
  2) factor_dd     : μ = 업종 6판 중앙값, σ_F → 10판 barrier_dd 와 같은 닫힌 식
  3) extend20      : 10판 extend10(BAR10·V10) + FAC20(낙폭만 요인 이론값, 모르면 BAR10) + V20(낙폭 = 10판 v10_dd(6판, FAC20))
                     요인 입력이 없는 층(시장·종목)은 FAC20 = BAR10, V20 = V10
  4) score_layer20, factor_stats20, dd_stats20, fac_live
numpy·pandas 만 쓴다. 주문·엔진과 연결되어 있지 않다.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

LAB_VERSION = "desk-engine-lab/v20"
BETA_WIN, BETA_MIN = 252, 200                          # b: 기준일까지 252일(최소 200일) 일 로그 수익 회귀
RESID_WIN, RESID_MIN = 63, 45                          # σ_e²: 최근 63일(최소 45일) 같은 b 의 잔차 분산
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
HORIZONS, TAUS, EVENTS, KINDS, H = L10.HORIZONS, L10.TAUS, L10.EVENTS, L10.KINDS, L10.H
MODELS20 = L10.MODELS10 + ("FAC20", "V20")
M20 = len(MODELS20)
I_FAC20, I_V20 = M20 - 2, M20 - 1
I_CLIM, I_ENS1, I_V3, I_V5, I_V6 = L10.I_CLIM, L10.I_ENS1, L10.I_V3, L10.I_V5, L10.I_V6
I_BAR10, I_V10 = L10.I_BAR10, L10.I_V10
I_DD = L10.I_DD
walk_one, merge6 = L6.walk_one, L6.merge6
_HD = np.asarray(HORIZONS, float)


# ---------------------------------------------------------------- 1) 요인 입력
def sigma_of(q: np.ndarray) -> np.ndarray:
    """q[..., 기간, 분위수 5](로그 수익) → [..., 기간] σ = (q0.9 − q0.1)/(2·z0.9). 모르거나 ≤ 0 이면 nan."""
    q = np.asarray(q, float)
    s = (q[..., 4] - q[..., 0]) / (2.0 * L10.Z90)
    return np.where(np.isfinite(s) & (s > 0), s, np.nan)


def factor_inputs(ind: pd.DataFrame, mlp: pd.Series, names: list, asset: np.ndarray, date: np.ndarray) -> tuple:
    """업종 일 단순 수익 표(열 = 업종 이름)·시장 로그 가격 → 점마다 (b, σ_e²). 기준일 종가까지의 자료만 쓴다.
    b = cov252(a, m)/var252(m), σ_e² = var63(a) − 2b·cov63(a, m) + b²·var63(m) (일 단위, 음수면 0). 모르면 nan."""
    n = len(date)
    b_out, e_out = np.full(n, np.nan), np.full(n, np.nan)
    if ind is None or mlp is None or n == 0:
        return b_out, e_out
    rm = mlp.astype(float).diff()
    ra = np.log1p(ind.astype(float)).reindex(rm.index)
    vm_l = rm.rolling(BETA_WIN, min_periods=BETA_MIN).var()
    vm_s = rm.rolling(RESID_WIN, min_periods=RESID_MIN).var()
    d = pd.DatetimeIndex(pd.to_datetime(np.asarray(date)))
    for k, nm in enumerate(names):
        sel = np.asarray(asset) == k
        if not sel.any() or nm not in ra.columns:
            continue
        a = ra[nm]
        ok = a.notna() & rm.notna()
        a_, m_ = a.where(ok), rm.where(ok)
        b = a_.rolling(BETA_WIN, min_periods=BETA_MIN).cov(m_) / vm_l
        ve = (a_.rolling(RESID_WIN, min_periods=RESID_MIN).var() - 2 * b * a_.rolling(RESID_WIN, min_periods=RESID_MIN).cov(m_)
              + b ** 2 * vm_s)
        b_out[sel] = b.reindex(d[sel]).to_numpy(dtype=float)
        e_out[sel] = np.maximum(ve.reindex(d[sel]).to_numpy(dtype=float), 0.0)
    return b_out, e_out


def market_sigma_at(date: np.ndarray, mdate: np.ndarray, mq: np.ndarray) -> np.ndarray:
    """점의 기준일과 **같은 날** 시장 층 6판 분위수 mq[기준일, 기간, 분위수] → [점, 기간] σ_M. 같은 날이 없으면 nan."""
    sm = sigma_of(mq)
    out = np.full((len(date), H), np.nan)
    if len(mdate) == 0:
        return out
    order = np.argsort(mdate, kind="stable")
    md = np.asarray(mdate)[order]
    i = np.searchsorted(md, np.asarray(date))
    i_ = np.minimum(i, len(md) - 1)
    hit = (i < len(md)) & (md[i_] == np.asarray(date))
    out[hit] = sm[order][i_[hit]]
    return out


def factor_sigma(b: np.ndarray, se2: np.ndarray, sig_m: np.ndarray) -> np.ndarray:
    """[점, 기간] σ_F = √(b²·σ_M² + σ_e²·h). 하나라도 모르면 nan."""
    s2 = np.asarray(b, float)[:, None] ** 2 * np.asarray(sig_m, float) ** 2 + np.asarray(se2, float)[:, None] * _HD[None, :]
    return np.where(np.isfinite(s2) & (s2 > 0), np.sqrt(np.where(s2 > 0, s2, 1.0)), np.nan)


# ---------------------------------------------------------------- 2) 요인 이론 낙폭 확률
def factor_dd(mu: np.ndarray, sig: np.ndarray) -> np.ndarray:
    """[..., 기간] 중앙값 μ·퍼짐 σ_F → 10판 barrier_dd 와 같은 닫힌 식(분위수 q0.1·q0.9 = μ ∓ z0.9·σ 로 넘김)."""
    mu, sig = np.asarray(mu, float), np.asarray(sig, float)
    q = np.stack([mu - L10.Z90 * sig, mu, mu, mu, mu + L10.Z90 * sig], axis=-1)
    return L10.barrier_dd(q)


def extend20(out: dict, P: dict, ctx: Optional[dict] = None) -> dict:
    """10판 extend10(MODELS10) + FAC20 + V20. ctx = {"b": [n], "se2": [n], "sig_m": [n, 기간]} (업종 층만). 없으면 FAC20 = BAR10, V20 = V10.
    out['sigma_f'] = 점마다 σ_F [n, 기간] (모르면 nan)."""
    o = L10.extend10(out, P)
    fp6 = o["FP"][:, I_V6].astype(float)
    pbar = L10.barrier_dd(o["FQ"][:, I_V6].astype(float))         # extend10 과 같은 계산(float32 로 저장하기 전 값)
    n = len(P["date"])
    sf = np.full((n, H), np.nan) if ctx is None else factor_sigma(ctx["b"], ctx["se2"], ctx["sig_m"])
    pf = factor_dd(o["FQ"][:, I_V6, :, 2].astype(float), sf)
    known = np.isfinite(fp6[:, :, I_DD])
    pfac = np.where(known, np.where(np.isfinite(pf), pf, pbar), np.nan)
    fpf, fp20 = fp6.copy(), fp6.copy()
    fpf[:, :, I_DD] = pfac
    fp20[:, :, I_DD] = L10.v10_dd(fp6[:, :, I_DD], pfac)
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])
    o["FQ"] = np.concatenate([o["FQ"], o["FQ"][:, I_V6:I_V6 + 1], o["FQ"][:, I_V6:I_V6 + 1]], axis=1)
    o["LQ"] = np.concatenate([o["LQ"], o["LQ"][:, I_V6:I_V6 + 1], o["LQ"][:, I_V6:I_V6 + 1]], axis=1)
    o["FP"] = np.concatenate([o["FP"], fpf[:, None].astype(np.float32), fp20[:, None].astype(np.float32)], axis=1)
    o["LB"] = np.concatenate([o["LB"], ((fpf - truth) ** 2)[:, None], ((fp20 - truth) ** 2)[:, None]], axis=1)
    o["sigma_f"] = np.where(known, sf, np.nan)
    o["factor"] = None if ctx is None else {"b": np.asarray(ctx["b"], float)}
    return o


# ---------------------------------------------------------------- 3) 보고
def _r(x):
    return None if x is None or not np.isfinite(x) else round(float(x), 4)


def factor_stats20(P: dict, out: dict, eras: list, judged_end: str) -> dict:
    """기간마다(판정 기간, 낙폭 결과를 아는 점): 요인 σ 를 낸 점의 비율, b 평균, σ_F·6판 σ·실현 로그 수익 크기(√평균 제곱) 평균 — 전체·시대별."""
    res = {}
    if out.get("factor") is None:
        return res
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    s6 = sigma_of(out["FQ"][:, I_V6].astype(float))
    for hi, h in enumerate(HORIZONS):
        base = (np.isfinite(out["FP"][:, I_V20, hi, I_DD]) & np.isfinite(P["MN"][:, hi]) & (P["END"][:, hi] <= np.datetime64(judged_end))
                & (P["date"] >= first) & (P["date"] <= last))
        if not base.any():
            continue

        def st(sel):
            f = sel & np.isfinite(out["sigma_f"][:, hi])
            return {"n": int(sel.sum()), "factor_share": _r(f.sum() / max(sel.sum(), 1)), "b": _r(np.mean(out["factor"]["b"][f])) if f.any() else None,
                    "sigma_f": _r(np.mean(out["sigma_f"][f, hi])) if f.any() else None, "sigma_v6": _r(np.nanmean(s6[f, hi])) if f.any() else None,
                    "realized": _r(np.sqrt(np.nanmean(P["RET"][f, hi] ** 2))) if f.any() else None}

        d = st(base)
        d["by_era"] = {nm: st(base & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))) for nm, lo, hi_ in eras
                       if (base & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))).any()}
        res[str(h)] = d
    return res


def dd_stats20(P: dict, out: dict, eras: list, judged_end: str) -> dict:
    """낙폭 칸마다(판정 기간, 결과를 아는 점): 실제 빈도와 6판·BAR10·FAC20·V10·V20 평균 확률(전체·시대별)."""
    res = {}
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])[:, :, I_DD]
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    fp = out["FP"][:, :, :, I_DD].astype(float)
    cols = (("V6", I_V6), ("BAR10", I_BAR10), ("FAC20", I_FAC20), ("V10", I_V10), ("V20", I_V20))
    for hi, h in enumerate(HORIZONS):
        ok = (np.isfinite(truth[:, hi]) & np.isfinite(fp[:, I_V20, hi]) & (P["END"][:, hi] <= np.datetime64(judged_end))
              & (P["date"] >= first) & (P["date"] <= last))
        if not ok.any():
            continue

        def means(sel):
            return {"rate": _r(truth[sel, hi].mean()), **{nm: _r(fp[sel, i, hi].mean()) for nm, i in cols}, "n": int(sel.sum())}

        d = means(ok)
        d["by_era"] = {nm: means(ok & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))) for nm, lo, hi_ in eras
                       if (ok & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))).any()}
        res[str(h)] = d
    return res


# ---------------------------------------------------------------- 4) 점수
COMPARES = (("vs_clim", I_V20, I_CLIM), ("vs_v1", I_V20, I_ENS1), ("vs_v10", I_V20, I_V10), ("vs_v6", I_V20, I_V6), ("vs_bar", I_V20, I_BAR10),
            ("vs_fac", I_V20, I_FAC20), ("vs_v5", I_V20, I_V5), ("fac_vs_bar", I_FAC20, I_BAR10), ("fac_vs_v1", I_FAC20, I_ENS1),
            ("v10_vs_v1", I_V10, I_ENS1), ("v6_vs_v1", I_V6, I_ENS1), ("v5_vs_v1", I_V5, I_ENS1), ("v3_vs_v1", I_V3, I_ENS1),
            ("v1_vs_clim", I_ENS1, I_CLIM), ("v6_vs_clim", I_V6, I_CLIM))


def score_layer20(P: dict, out: dict, eras: list, judged_end: str, alpha_family: float) -> dict:
    """칸(기간 × 종류)마다: V20 대 CLIM(표시 등급)·대 ENS1(판정)·대 V10·V6·BAR10·FAC20·V5, FAC20 대 BAR10·ENS1, V10·V6·V5·V3 대 ENS1, 모형별 기량."""
    cells = {}
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    for hi, h in enumerate(HORIZONS):
        for k, kind in enumerate(KINDS):
            L = L2.cell_loss(out, hi, k)
            if not np.isfinite(L[:, I_V20]).any():
                continue
            c = {nm: L2.compare(P, L, m, b, hi, eras, judged_end, alpha_family) for nm, m, b in COMPARES}
            ok = np.isfinite(L).all(axis=1) & (P["END"][:, hi] <= np.datetime64(judged_end)) & (P["date"] >= first) & (P["date"] <= last)
            by = pd.DataFrame(L[ok]).groupby(P["date"][ok]).mean().mean() if ok.any() else None
            c["expert_skill"] = {} if by is None else {MODELS20[e]: V._skill(by[0], by[e]) for e in range(1, M20)}
            cells[f"{h}:{kind}"] = c
    return cells


# ---------------------------------------------------------------- 5) 실시간 예측
def fac_live(q6: np.ndarray, p6: np.ndarray, b: float, se2: float, sig_m: np.ndarray) -> tuple:
    """업종 하나의 6판 분위수 [기간, 분위수]·확률 [기간, 사건], 그날 b·σ_e², 같은 날 시장 층 6판 σ_M [기간] → (FAC20 낙폭 [기간], V20 확률 [기간, 사건]).
    요인 입력을 모르면 10판과 같다."""
    q6 = np.asarray(q6, float)
    p20 = np.asarray(p6, float).copy()
    pbar = L10.barrier_dd(q6)
    sf = factor_sigma(np.array([b], float), np.array([se2], float), np.asarray(sig_m, float)[None, :])[0]
    pf = factor_dd(q6[:, 2], sf)
    pf = np.where(np.isfinite(pf), pf, pbar)
    pf = np.where(np.isfinite(p20[:, I_DD]), pf, np.nan)
    p20[:, I_DD] = L10.v10_dd(p20[:, I_DD], pf)
    return pf, p20
