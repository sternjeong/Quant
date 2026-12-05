"""판단 엔진 공용 코드 19판 (desk-engine-lab-v19) — 10판 위에 업종·종목의 시장 초과 확률만 '변동성 끌림'으로 기울이기(배우는 값 없음).

시장 초과 사건은 로그 수익끼리 견준다(ex = ln 자산 − ln 시장 > 0). 단순 기대 수익이 같아도 로그 수익의 중앙은 σ²/2 만큼 낮으므로,
같은 날 다른 자산보다 변동성이 큰 자산은 시장을 이길 확률이 낮고 작은 자산은 높다. 1~18판의 전문가는 자산마다 자기 변동성으로 나눈
초과 수익(zx)을 한 서고로 모아 쓰므로 이 차이를 거의 반영하지 못한다(VOL·CLIM 전문가는 같은 날 모든 자산에 같은 값).

규칙은 SPEC.md 에 고정되어 있다(결과를 보기 전에 고정 — 바꾸려면 새 id). 6·10판 파일은 고치지 않고 그대로 불러 쓴다:
  1) drag_shift : 점마다 σ_i = 6판 분위수 (q0.9 − q0.1)/(2·z0.9), σ_m = exp((m21 + m252)/2)·√h(시장의 ln 21·252일 일 변동성, 그날까지),
                  σ_rel = √max(σ_i² − σ_m², FLOOR²·σ_i²), δ_i = −(σ_i² − 같은 날 같은 층 평균 σ²)/(2·σ_rel)
  2) v19_beat   : p19 = Φ(Φ⁻¹(p10) + δ_i), [P_CLIP, 1 − P_CLIP]. δ 를 모르면 10판 그대로
  3) extend19   : 10판 extend10(BAR10·V10) + V19(시장 초과만 기울임, 나머지 10판)
  4) score_layer19, beat_stats19(변동성 다섯 등분별 실제 빈도와 10판·19판 평균)
numpy·pandas 만 쓴다. 주문·엔진과 연결되어 있지 않다.
"""

from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

LAB_VERSION = "desk-engine-lab/v19"
FLOOR = 0.5                                            # σ_rel 는 σ_i 의 이 배수보다 작지 않게(시장과 거의 같이 움직이는 자산에서 δ 가 커지지 않게)
P_CLIP = 1e-3
N_BINS = 5                                             # beat_stats19: 같은 날 σ 순위 다섯 등분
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
MODELS19 = L10.MODELS10 + ("V19",)
M19 = len(MODELS19)
I_V19 = M19 - 1
I_CLIM, I_ENS1, I_V3, I_V5, I_V6 = L10.I_CLIM, L10.I_ENS1, L10.I_V3, L10.I_V5, L10.I_V6
I_BAR10, I_V10 = L10.I_BAR10, L10.I_V10
I_DD = L10.I_DD
walk_one, merge6 = L6.walk_one, L6.merge6
I_BEAT = EVENTS.index("beat")
_HD = np.asarray(HORIZONS, float)
_SQ2 = math.sqrt(2.0)


def _ncdf(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, float)
    return 0.5 * (1.0 + np.vectorize(math.erf, otypes=[float])(x / _SQ2)) if x.size else x


def _nppf(p: np.ndarray) -> np.ndarray:
    """표준 정규 분위수(Acklam 근사 + 뉴턴 한 번, 오차 < 1e-9). numpy 만 쓴다."""
    p = np.asarray(p, float)
    a = (-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00)
    b = (-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01, -1.328068155288572e+01)
    c = (-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00)
    d = (7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00)
    out = np.full(p.shape, np.nan)
    ok = np.isfinite(p) & (p > 0) & (p < 1)
    x = np.where(ok, p, 0.5)
    lo, hi = x < 0.02425, x > 1 - 0.02425
    q = np.sqrt(-2 * np.log(np.where(lo, x, np.where(hi, 1 - x, 0.5))))
    z_t = (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    r = (x - 0.5) ** 2
    z_c = (x - 0.5) * (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)
    z = np.where(lo, z_t, np.where(hi, -z_t, z_c))
    e = _ncdf(z) - x
    z = z - e * math.sqrt(2 * math.pi) * np.exp(z * z / 2)
    out[ok] = z[ok]
    return out


# ---------------------------------------------------------------- 1) 변동성 끌림
def sigma_of(q: np.ndarray) -> np.ndarray:
    """q[..., 기간, 분위수 5](로그 수익) → [..., 기간] σ = (q0.9 − q0.1)/(2·z0.9). 모르거나 ≤ 0 이면 nan."""
    q = np.asarray(q, float)
    s = (q[..., 4] - q[..., 0]) / (2.0 * L10.Z90)
    return np.where(np.isfinite(s) & (s > 0), s, np.nan)


def market_sigma(P: dict) -> np.ndarray:
    """[점, 기간] σ_m = exp((m21 + m252)/2)·√h — 시장의 ln 21·252일 일 변동성(기준일 종가까지). 열이 없거나 모르면 nan."""
    n = len(P["date"])
    hx = tuple(P.get("hx") or ())
    if "m21" not in hx or "m252" not in hx:
        return np.full((n, H), np.nan)
    HX = np.asarray(P["HX"], float)
    lv = 0.5 * (HX[:, hx.index("m21")] + HX[:, hx.index("m252")])
    return np.exp(lv)[:, None] * np.sqrt(_HD)[None, :]


def drag_shift(date: np.ndarray, sig: np.ndarray, sig_m: np.ndarray) -> np.ndarray:
    """[점, 기간] δ = −(σ² − 같은 날 평균 σ²)/(2·σ_rel), σ_rel = √max(σ² − σ_m², FLOOR²·σ²).
    같은 날 평균은 σ 를 아는 점끼리(그날 σ 를 아는 점이 둘 미만이면 nan). σ 또는 σ_m 을 모르면 nan."""
    sig = np.asarray(sig, float)
    sig_m = np.asarray(sig_m, float)
    out = np.full(sig.shape, np.nan)
    _, inv = np.unique(np.asarray(date), return_inverse=True)
    for hi in range(sig.shape[1]):
        s2 = sig[:, hi] ** 2
        ok = np.isfinite(s2)
        cnt = np.bincount(inv[ok], minlength=inv.max() + 1 if len(inv) else 0)
        tot = np.bincount(inv[ok], weights=s2[ok], minlength=len(cnt))
        with np.errstate(invalid="ignore", divide="ignore"):
            mean = np.where(cnt >= 2, tot / np.maximum(cnt, 1), np.nan)[inv]
            rel = np.sqrt(np.maximum(s2 - sig_m[:, hi] ** 2, FLOOR ** 2 * s2))
            out[:, hi] = -(s2 - mean) / (2.0 * rel)
    return np.where(np.isfinite(out), out, np.nan)


def v19_beat(p10: np.ndarray, delta: np.ndarray) -> np.ndarray:
    """시장 초과 확률 p10 → Φ(Φ⁻¹(p10) + δ), [P_CLIP, 1 − P_CLIP]. δ 를 모르면 p10, p10 을 모르면 nan."""
    p10 = np.asarray(p10, float)
    delta = np.asarray(delta, float)
    z = _nppf(np.clip(p10, P_CLIP, 1 - P_CLIP))
    p = np.clip(_ncdf(z + np.where(np.isfinite(delta), delta, 0.0)), P_CLIP, 1 - P_CLIP)
    return np.where(np.isfinite(p10), np.where(np.isfinite(delta), p, p10), np.nan)


def extend19(out: dict, P: dict) -> dict:
    """10판 extend10(MODELS10) + V19(시장 초과만 기울임, 나머지 V10). out['delta'] = 점마다 δ [n, 기간]."""
    o = L10.extend10(out, P)
    fp10 = o["FP"][:, I_V10].astype(float)
    sig = sigma_of(o["FQ"][:, I_V6].astype(float))
    delta = drag_shift(P["date"], sig, market_sigma(P))
    delta = np.where(np.isfinite(fp10[:, :, I_BEAT]), delta, np.nan)
    fp19 = fp10.copy()
    fp19[:, :, I_BEAT] = v19_beat(fp10[:, :, I_BEAT], delta)
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])
    o["FQ"] = np.concatenate([o["FQ"], o["FQ"][:, I_V10:I_V10 + 1]], axis=1)
    o["LQ"] = np.concatenate([o["LQ"], o["LQ"][:, I_V10:I_V10 + 1]], axis=1)
    o["FP"] = np.concatenate([o["FP"], fp19[:, None].astype(np.float32)], axis=1)
    o["LB"] = np.concatenate([o["LB"], ((fp19 - truth) ** 2)[:, None]], axis=1)
    o["delta"], o["sigma"] = delta, sig
    return o


def beat_stats19(P: dict, out: dict, eras: list, judged_end: str) -> dict:
    """시장 초과 칸마다(판정 기간, 결과를 아는 점): 같은 날 σ 순위 다섯 등분별 실제 빈도·10판·19판 평균 확률, δ 의 크기."""
    res = {}
    if "delta" not in out:
        return res
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])[:, :, I_BEAT]
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    fp = out["FP"][:, :, :, I_BEAT].astype(float)
    r = lambda x: None if not np.isfinite(x) else round(float(x), 4)  # noqa: E731
    for hi, h in enumerate(HORIZONS):
        ok = (np.isfinite(truth[:, hi]) & np.isfinite(fp[:, I_V19, hi]) & np.isfinite(out["delta"][:, hi])
              & (P["END"][:, hi] <= np.datetime64(judged_end)) & (P["date"] >= first) & (P["date"] <= last))
        if not ok.any():
            continue
        d = pd.DataFrame({"date": P["date"][ok], "s": out["sigma"][ok, hi]})
        u = d.groupby("date")["s"].rank(pct=True).to_numpy()
        b = np.minimum((u * N_BINS - 1e-9).astype(int), N_BINS - 1)
        dl = out["delta"][ok, hi]
        res[str(h)] = {"n": int(ok.sum()), "delta_abs_mean": r(np.mean(np.abs(dl))), "delta_sd": r(np.std(dl)),
                       "bins": [{"bin": k + 1, "n": int((b == k).sum()), "rate": r(truth[ok, hi][b == k].mean()),
                                 "V10": r(fp[ok, I_V10, hi][b == k].mean()), "V19": r(fp[ok, I_V19, hi][b == k].mean())}
                                for k in range(N_BINS) if (b == k).any()]}
    return res


# ---------------------------------------------------------------- 2) 점수
COMPARES = (("vs_clim", I_V19, I_CLIM), ("vs_v1", I_V19, I_ENS1), ("vs_v10", I_V19, I_V10), ("vs_v6", I_V19, I_V6), ("vs_v5", I_V19, I_V5),
            ("v10_vs_v1", I_V10, I_ENS1), ("v6_vs_v1", I_V6, I_ENS1), ("v5_vs_v1", I_V5, I_ENS1), ("v3_vs_v1", I_V3, I_ENS1),
            ("v1_vs_clim", I_ENS1, I_CLIM), ("v6_vs_clim", I_V6, I_CLIM), ("v10_vs_clim", I_V10, I_CLIM))


def score_layer19(P: dict, out: dict, eras: list, judged_end: str, alpha_family: float) -> dict:
    """칸(기간 × 종류)마다: V19 대 CLIM(표시 등급)·대 ENS1(판정)·대 V10·V6·V5, V10·V6·V5·V3 대 ENS1(같은 실행 재현), 모형별 기량."""
    cells = {}
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    for hi, h in enumerate(HORIZONS):
        for k, kind in enumerate(KINDS):
            L = L2.cell_loss(out, hi, k)
            if not np.isfinite(L[:, I_V19]).any():
                continue
            c = {nm: L2.compare(P, L, m, b, hi, eras, judged_end, alpha_family) for nm, m, b in COMPARES}
            ok = np.isfinite(L).all(axis=1) & (P["END"][:, hi] <= np.datetime64(judged_end)) & (P["date"] >= first) & (P["date"] <= last)
            by = pd.DataFrame(L[ok]).groupby(P["date"][ok]).mean().mean() if ok.any() else None
            c["expert_skill"] = {} if by is None else {MODELS19[e]: V._skill(by[0], by[e]) for e in range(1, M19)}
            cells[f"{h}:{kind}"] = c
    return cells


# ---------------------------------------------------------------- 3) 실시간 예측
def v19_live(p10: np.ndarray, delta: np.ndarray) -> np.ndarray:
    """자산 하나의 V10 확률 [기간, 사건]과 그날 δ [기간](같은 날 다른 자산의 σ 가 있어야 낼 수 있다) → V19 확률 [기간, 사건]."""
    p19 = np.asarray(p10, float).copy()
    p19[:, I_BEAT] = v19_beat(p19[:, I_BEAT], np.asarray(delta, float))
    return p19
