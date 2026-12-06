"""판단 엔진 공용 코드 23판 (desk-engine-lab-v23) — 종목 층 낙폭 이론값의 폭을 아래쪽 반폭으로(배우는 값 없음).

22판: 21판의 국면 배율 σ = σ_6·√(w·k̃² + 1 − w) 를 종목 층에도 써서 10판보다 낫다는 기준을 채웠다(종목 낙폭 63일 10판 대비 +0.002).
그러나 종목 층 이론값(BAR10·REG23)은 모든 기간에서 낙폭 확률을 낮게 본다(63일 15.0%·14.6% 대 실제 18.8%). 6판 대칭 폭(14.0%)이 실현 크기(18.6%)보다 좁다.
23판은 종목 층에서만 폭의 바탕을 대칭 폭 (q0.9 − q0.1)/(2·z0.9) 대신 **아래쪽 반폭 (q0.5 − q0.1)/z0.9** 로 바꾼다. 15% 낙폭은 아래 꼬리의 사건이다.
국면 배율·w·k̃·업종 층·시장 층은 22판 그대로다.

규칙은 SPEC.md 에 고정되어 있다(결과를 보기 전에 고정 — 바꾸려면 새 id). 6·10·20·21·22판 파일은 고치지 않는다:
  1) share_inputs  : 자산 일 수익(단순) · 시장 로그 가격 → 점마다 w (21판과 같은 식)
  2) market_ratio  : 시장 층 6판 분위수·시장 로그 가격 → 기준일마다 k̃ (21판과 같은 식); ratio_at(같은 날, 업종) · ratio_asof(31일 안 가장 최근, 종목)
  3) sigma_down    : 6판 분위수 → 아래쪽 반폭 (q0.5 − q0.1)/z0.9 (종목 층)
  4) extend23      : 10판 extend10 + REG23(낙폭만 σ_23 이론값, 모르면 BAR10) + V23(낙폭 = 10판 v10_dd(6판, REG23)). 시장 층은 REG23 = BAR10, V23 = V10
  5) score_layer23, regime_stats23, dd_stats23, reg_live
numpy·pandas 만 쓴다. 주문·엔진과 연결되어 있지 않다.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

LAB_VERSION = "desk-engine-lab/v23"
ASOF_DAYS = 31                                         # 종목: 기준일 이전(같은 날 포함) 31일 안의 가장 최근 시장 기준일 k̃
BETA_WIN, BETA_MIN = 252, 200                          # w: 기준일까지 252일(최소 200일) 일 로그 수익
HIST_SHORT, HIST_SHORT_MIN = 21, 15                    # σ_hist = exp((ln s21 + ln s252)/2), 시장 일 로그 수익 표준편차
HIST_LONG, HIST_LONG_MIN = 252, 200
NORM_WIN, NORM_MIN = 60, 24                            # k̃ = k / 직전 시장 기준일 60개(최소 24개)의 k 중앙값
K_LO, K_HI = 0.5, 2.0                                  # k̃ 자르기
_HERE = Path(__file__).resolve().parent


def _load(name: str, rel: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, _HERE.parent / rel / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


L10 = _load("desk_engine_lab_v10", "desk-engine-lab-v10")
L20 = _load("desk_engine_lab_v20", "desk-engine-lab-v20")
L21 = _load("desk_engine_lab_v21", "desk-engine-lab-v21")
L22 = _load("desk_engine_lab_v22", "desk-engine-lab-v22")
L6, L3, L2, V = L10.L6, L10.L3, L10.L2, L10.V
HORIZONS, TAUS, EVENTS, KINDS, H = L10.HORIZONS, L10.TAUS, L10.EVENTS, L10.KINDS, L10.H
MODELS23 = L10.MODELS10 + ("REG23", "V23")
M23 = len(MODELS23)
I_REG23, I_V23 = M23 - 2, M23 - 1
I_CLIM, I_ENS1, I_V3, I_V5, I_V6 = L10.I_CLIM, L10.I_ENS1, L10.I_V3, L10.I_V5, L10.I_V6
I_BAR10, I_V10 = L10.I_BAR10, L10.I_V10
I_DD = L10.I_DD
walk_one, merge6 = L6.walk_one, L6.merge6
sigma_of, factor_dd = L20.sigma_of, L20.factor_dd
_HD = np.asarray(HORIZONS, float)


# ---------------------------------------------------------------- 1) 시장 민감 몫
def share_inputs(ind: pd.DataFrame, mlp: pd.Series, names: list, asset: np.ndarray, date: np.ndarray) -> np.ndarray:
    """업종 일 단순 수익 표(열 = 업종 이름)·시장 로그 가격 → 점마다 w = cov252(a, m)²/(var252(m)·var252(a)), 0~1. 기준일 종가까지. 모르면 nan."""
    n = len(date)
    w_out = np.full(n, np.nan)
    if ind is None or mlp is None or n == 0:
        return w_out
    rm = mlp.astype(float).diff()
    ra = np.log1p(ind.astype(float)).reindex(rm.index)
    d = pd.DatetimeIndex(pd.to_datetime(np.asarray(date)))
    for k, nm in enumerate(names):
        sel = np.asarray(asset) == k
        if not sel.any() or nm not in ra.columns:
            continue
        ok = ra[nm].notna() & rm.notna()
        a_, m_ = ra[nm].where(ok), rm.where(ok)
        c = a_.rolling(BETA_WIN, min_periods=BETA_MIN).cov(m_)
        w = c ** 2 / (m_.rolling(BETA_WIN, min_periods=BETA_MIN).var() * a_.rolling(BETA_WIN, min_periods=BETA_MIN).var())
        w_out[sel] = w.reindex(d[sel]).to_numpy(dtype=float)
    return np.where(np.isfinite(w_out), np.clip(w_out, 0.0, 1.0), np.nan)


# ---------------------------------------------------------------- 2) 시장 국면 배율
def market_hist_sigma(mlp: pd.Series, mdate: np.ndarray) -> np.ndarray:
    """시장 기준일마다 σ_hist = exp((ln s21 + ln s252)/2) (일 로그 수익 표준편차, 기준일 종가까지). 모르면 nan."""
    if mlp is None or len(mdate) == 0:
        return np.full(len(mdate), np.nan)
    rm = mlp.astype(float).diff()
    s1 = rm.rolling(HIST_SHORT, min_periods=HIST_SHORT_MIN).std()
    s2 = rm.rolling(HIST_LONG, min_periods=HIST_LONG_MIN).std()
    sh = np.exp((np.log(s1.where(s1 > 0)) + np.log(s2.where(s2 > 0))) / 2.0)
    return sh.reindex(pd.DatetimeIndex(pd.to_datetime(np.asarray(mdate)))).to_numpy(dtype=float)


def market_ratio(mdate: np.ndarray, mq: np.ndarray, mlp: pd.Series) -> tuple:
    """시장 층 6판 분위수 mq[기준일, 기간, 분위수]·시장 로그 가격 → (정렬된 기준일, k̃ [기준일, 기간]).
    k = σ_M6(h)/(√h·σ_hist), k̃ = k / 직전 기준일 NORM_WIN 개(최소 NORM_MIN 개, 그날 제외)의 k 중앙값, [K_LO, K_HI] 로 자름. 모르면 nan."""
    mdate = np.asarray(mdate)
    order = np.argsort(mdate, kind="stable")
    md = mdate[order]
    if len(md) == 0:
        return md, np.full((0, H), np.nan)
    sm = sigma_of(np.asarray(mq, float)[order])
    sh = market_hist_sigma(mlp, md)
    k = sm / (np.sqrt(_HD)[None, :] * sh[:, None])
    k = np.where(np.isfinite(k) & (k > 0), k, np.nan)
    base = pd.DataFrame(k).rolling(NORM_WIN, min_periods=NORM_MIN).median().shift(1).to_numpy(dtype=float)
    kt = k / base
    kt = np.where(np.isfinite(kt), np.clip(kt, K_LO, K_HI), np.nan)
    return md, kt


def ratio_at(date: np.ndarray, md: np.ndarray, kt: np.ndarray) -> np.ndarray:
    """점의 기준일과 **같은 날** 시장 기준일의 k̃ → [점, 기간]. 같은 날이 없으면 nan. md 는 정렬되어 있어야 한다."""
    out = np.full((len(date), H), np.nan)
    if len(md) == 0:
        return out
    i = np.searchsorted(md, np.asarray(date))
    i_ = np.minimum(i, len(md) - 1)
    hit = (i < len(md)) & (md[i_] == np.asarray(date))
    out[hit] = kt[i_[hit]]
    return out


def ratio_asof(date: np.ndarray, md: np.ndarray, kt: np.ndarray, max_days: int = ASOF_DAYS) -> np.ndarray:
    """점의 기준일 이전(같은 날 포함) max_days 일 안의 가장 최근 시장 기준일 k̃ → [점, 기간]. 없으면 nan. md 는 정렬되어 있어야 한다."""
    out = np.full((len(date), H), np.nan)
    if len(md) == 0:
        return out
    d = np.asarray(date).astype("datetime64[ns]")
    m = np.asarray(md).astype("datetime64[ns]")
    i = np.searchsorted(m, d, side="right") - 1
    i_ = np.maximum(i, 0)
    hit = (i >= 0) & ((d - m[i_]) <= np.timedelta64(max_days, "D"))
    out[hit] = kt[i_[hit]]
    return out


def sigma_down(q: np.ndarray) -> np.ndarray:
    """q[..., 기간, 분위수 5](로그 수익) → [..., 기간] 아래쪽 반폭 (q0.5 − q0.1)/z0.9. 모르거나 ≤ 0 이면 nan."""
    q = np.asarray(q, float)
    s = (q[..., 2] - q[..., 0]) / L10.Z90
    return np.where(np.isfinite(s) & (s > 0), s, np.nan)


def regime_sigma(s6: np.ndarray, w: np.ndarray, kt: np.ndarray) -> np.ndarray:
    """[점, 기간] σ_23 = σ_바탕 · √(w·k̃² + 1 − w) (바탕 = 6판 대칭 폭, 종목 층은 아래쪽 반폭). 하나라도 모르면 nan."""
    w = np.asarray(w, float)[:, None]
    s = np.asarray(s6, float) * np.sqrt(w * np.asarray(kt, float) ** 2 + 1.0 - w)
    return np.where(np.isfinite(s) & (s > 0), s, np.nan)


# ---------------------------------------------------------------- 3) REG23 · V23
def extend23(out: dict, P: dict, ctx: Optional[dict] = None) -> dict:
    """10판 extend10(MODELS10) + REG23 + V23. ctx = {"w": [n], "kt": [n, 기간], "down": bool} (업종·종목 층, down = 폭의 바탕을 아래쪽 반폭으로 — 종목 층). 없으면 REG23 = BAR10, V23 = V10.
    out['sigma_r'] = 점마다 σ_23 [n, 기간] (모르면 nan), out['regime'] = {"w", "kt"}."""
    o = L10.extend10(out, P)
    fp6 = o["FP"][:, I_V6].astype(float)
    q6 = o["FQ"][:, I_V6].astype(float)
    pbar = L10.barrier_dd(q6)                                       # extend10 과 같은 계산(float32 로 저장하기 전 값)
    n = len(P["date"])
    sr = np.full((n, H), np.nan) if ctx is None else regime_sigma(sigma_down(q6) if ctx.get("down") else sigma_of(q6), ctx["w"], ctx["kt"])
    pr = factor_dd(q6[:, :, 2], sr)
    known = np.isfinite(fp6[:, :, I_DD])
    preg = np.where(known, np.where(np.isfinite(pr), pr, pbar), np.nan)
    fpr, fp23 = fp6.copy(), fp6.copy()
    fpr[:, :, I_DD] = preg
    fp23[:, :, I_DD] = L10.v10_dd(fp6[:, :, I_DD], preg)
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])
    o["FQ"] = np.concatenate([o["FQ"], o["FQ"][:, I_V6:I_V6 + 1], o["FQ"][:, I_V6:I_V6 + 1]], axis=1)
    o["LQ"] = np.concatenate([o["LQ"], o["LQ"][:, I_V6:I_V6 + 1], o["LQ"][:, I_V6:I_V6 + 1]], axis=1)
    o["FP"] = np.concatenate([o["FP"], fpr[:, None].astype(np.float32), fp23[:, None].astype(np.float32)], axis=1)
    o["LB"] = np.concatenate([o["LB"], ((fpr - truth) ** 2)[:, None], ((fp23 - truth) ** 2)[:, None]], axis=1)
    o["sigma_r"] = np.where(known, sr, np.nan)
    o["regime"] = None if ctx is None else {"w": np.asarray(ctx["w"], float), "kt": np.asarray(ctx["kt"], float), "down": bool(ctx.get("down"))}
    return o


# ---------------------------------------------------------------- 4) 보고
def _r(x):
    return None if x is None or not np.isfinite(x) else round(float(x), 4)


def regime_stats23(P: dict, out: dict, eras: list, judged_end: str) -> dict:
    """기간마다(판정 기간, 낙폭 결과를 아는 점): σ_23 을 낸 점의 비율, w·k̃ 평균, k̃ 가 1.2 이상·0.8 이하인 점의 비율,
    σ_23·6판 σ·실현 로그 수익 크기(√평균 제곱) 평균, 아래쪽 반폭 / 대칭 폭 평균(down_ratio) — 전체·시대별."""
    res = {}
    if out.get("regime") is None:
        return res
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    s6 = sigma_of(out["FQ"][:, I_V6].astype(float))
    sd = sigma_down(out["FQ"][:, I_V6].astype(float))
    w, kt = out["regime"]["w"], out["regime"]["kt"]
    for hi, h in enumerate(HORIZONS):
        base = (np.isfinite(out["FP"][:, I_V23, hi, I_DD]) & np.isfinite(P["MN"][:, hi]) & (P["END"][:, hi] <= np.datetime64(judged_end))
                & (P["date"] >= first) & (P["date"] <= last))
        if not base.any():
            continue

        def st(sel):
            f = sel & np.isfinite(out["sigma_r"][:, hi])
            if not f.any():
                return {"n": int(sel.sum()), "regime_share": 0.0}
            return {"n": int(sel.sum()), "regime_share": _r(f.sum() / max(sel.sum(), 1)), "w": _r(np.mean(w[f])), "kt": _r(np.mean(kt[f, hi])),
                    "kt_hi": _r(np.mean(kt[f, hi] >= 1.2)), "kt_lo": _r(np.mean(kt[f, hi] <= 0.8)),
                    "sigma_r": _r(np.mean(out["sigma_r"][f, hi])), "sigma_v6": _r(np.nanmean(s6[f, hi])),
                    "realized": _r(np.sqrt(np.nanmean(P["RET"][f, hi] ** 2))), "down_ratio": _r(np.nanmean(sd[f, hi] / s6[f, hi]))}

        d = st(base)
        d["by_era"] = {nm: st(base & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))) for nm, lo, hi_ in eras
                       if (base & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))).any()}
        res[str(h)] = d
    return res


def dd_stats23(P: dict, out: dict, eras: list, judged_end: str) -> dict:
    """낙폭 칸마다(판정 기간, 결과를 아는 점): 실제 빈도와 6판·BAR10·REG23·V10·V23 평균 확률(전체·시대별)."""
    res = {}
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])[:, :, I_DD]
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    fp = out["FP"][:, :, :, I_DD].astype(float)
    cols = (("V6", I_V6), ("BAR10", I_BAR10), ("REG23", I_REG23), ("V10", I_V10), ("V23", I_V23))
    for hi, h in enumerate(HORIZONS):
        ok = (np.isfinite(truth[:, hi]) & np.isfinite(fp[:, I_V23, hi]) & (P["END"][:, hi] <= np.datetime64(judged_end))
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


# ---------------------------------------------------------------- 5) 점수
COMPARES = (("vs_clim", I_V23, I_CLIM), ("vs_v1", I_V23, I_ENS1), ("vs_v10", I_V23, I_V10), ("vs_v6", I_V23, I_V6), ("vs_bar", I_V23, I_BAR10),
            ("vs_reg", I_V23, I_REG23), ("vs_v5", I_V23, I_V5), ("reg_vs_bar", I_REG23, I_BAR10), ("reg_vs_v1", I_REG23, I_ENS1),
            ("v10_vs_v1", I_V10, I_ENS1), ("v6_vs_v1", I_V6, I_ENS1), ("v5_vs_v1", I_V5, I_ENS1), ("v3_vs_v1", I_V3, I_ENS1),
            ("v1_vs_clim", I_ENS1, I_CLIM), ("v6_vs_clim", I_V6, I_CLIM))


def score_layer23(P: dict, out: dict, eras: list, judged_end: str, alpha_family: float) -> dict:
    """칸(기간 × 종류)마다: V23 대 CLIM(표시 등급)·대 ENS1(판정)·대 V10·V6·BAR10·REG23·V5, REG23 대 BAR10·ENS1, V10·V6·V5·V3 대 ENS1, 모형별 기량."""
    cells = {}
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    for hi, h in enumerate(HORIZONS):
        for k, kind in enumerate(KINDS):
            L = L2.cell_loss(out, hi, k)
            if not np.isfinite(L[:, I_V23]).any():
                continue
            c = {nm: L2.compare(P, L, m, b, hi, eras, judged_end, alpha_family) for nm, m, b in COMPARES}
            ok = np.isfinite(L).all(axis=1) & (P["END"][:, hi] <= np.datetime64(judged_end)) & (P["date"] >= first) & (P["date"] <= last)
            by = pd.DataFrame(L[ok]).groupby(P["date"][ok]).mean().mean() if ok.any() else None
            c["expert_skill"] = {} if by is None else {MODELS23[e]: V._skill(by[0], by[e]) for e in range(1, M23)}
            cells[f"{h}:{kind}"] = c
    return cells


# ---------------------------------------------------------------- 6) 실시간 예측
def reg_live(q6: np.ndarray, p6: np.ndarray, w: float, kt: np.ndarray, down: bool = False) -> tuple:
    """자산 하나의 6판 분위수 [기간, 분위수]·확률 [기간, 사건], 그날 w, 시장 k̃ [기간], down(종목 = True) → (REG23 낙폭 [기간], V23 확률 [기간, 사건]).
    입력을 모르면 10판과 같다."""
    q6 = np.asarray(q6, float)
    p23 = np.asarray(p6, float).copy()
    pbar = L10.barrier_dd(q6)
    sr = regime_sigma((sigma_down(q6) if down else sigma_of(q6))[None, :], np.array([w], float), np.asarray(kt, float)[None, :])[0]
    pr = factor_dd(q6[:, 2], sr)
    pr = np.where(np.isfinite(pr), pr, pbar)
    pr = np.where(np.isfinite(p23[:, I_DD]), pr, np.nan)
    p23[:, I_DD] = L10.v10_dd(p23[:, I_DD], pr)
    return pr, p23
