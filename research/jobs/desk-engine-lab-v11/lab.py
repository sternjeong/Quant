"""판단 엔진 공용 코드 11판 (desk-engine-lab-v11) — 6판의 '자기 분포'를 그대로 쓰는 반사 원리 낙폭 확률(두꺼운 지수 꼬리, 배우는 값 없음).

규칙은 SPEC.md 에 고정되어 있다(결과를 보기 전에 고정 — 바꾸려면 새 id). 6·10판 파일은 고치지 않고 그대로 불러 쓴다:
  1) 걸어 나가기·비교 모형 12개는 6판 그대로, BAR10·V10 은 10판 그대로(extend10)
  2) cdf_from_q  : 6판 분위수 5개 → 누적 분포(분위수 사이는 직선, q0.10 아래·q0.90 위는 지수 꼬리 — 기울기는 바로 안쪽 두 분위수에서)
  3) reflect_dd  : 정규 식 P = Φ((b−μ)/σ) + exp(2μb/σ²)·Φ((b+2μ−μ)/σ) 의 Φ 두 개를 6판 자기 분포 F 로 바꾼다:
                   P = F(b) + exp(2μb/σ²) · F(b + 2μ). μ·σ·b 는 10판과 같다
  4) V11 낙폭 = 0.5 · 6판 + 0.5 · BAR11, 기간이 길수록 작아지지 않게(10판과 같은 v10_dd)
  5) extend11, score_layer11, dd_stats11, v11_live
numpy·pandas 만 쓴다. 주문·엔진과 연결되어 있지 않다.
"""

from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

LAB_VERSION = "desk-engine-lab/v11"
TAIL_LO = math.log(0.25 / 0.10)                                # 지수 꼬리: q0.10 아래 F(x) = 0.10·exp((x − q0.10)/λ), λ = (q0.25 − q0.10)/ln 2.5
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
MODELS11 = L10.MODELS10 + ("BAR11", "V11")
M11 = len(MODELS11)
I_BAR11, I_V11 = M11 - 2, M11 - 1
(I_CLIM, I_ENS1, I_HAR, I_V3, I_HARX5, I_ENS5, I_V3X5, I_V5, I_HARX6, I_ENS6, I_V3X6, I_V6) = range(L6.M6)
I_BAR10, I_V10 = L10.I_BAR10, L10.I_V10
walk_one, walk_tags, merge6, variants, extended_frames6 = L6.walk_one, L6.walk_tags, L6.merge6, L6.variants, L6.extended_frames6
I_DD = L10.I_DD
MIX, Z90, BETA_DISCRETE = L10.MIX, L10.Z90, L10.BETA_DISCRETE
_TAU = np.asarray(TAUS, float)
_HD = np.asarray(HORIZONS, float)


# ---------------------------------------------------------------- 1) 6판 자기 분포
def cdf_from_q(q: np.ndarray, x: np.ndarray) -> np.ndarray:
    """q[..., 분위수 5](오름차순), x[...] → F(x). 분위수 사이는 직선, 바깥은 지수 꼬리(q0.10·q0.25 / q0.75·q0.90 간격에서 기울기).
    간격이 0 이하인 꼬리는 계단(그 바깥은 0 또는 1). 분위수나 x 를 모르면 nan."""
    q = np.asarray(q, float)
    x = np.asarray(x, float)
    ok = np.isfinite(q).all(axis=-1) & np.isfinite(x)
    qq = np.where(ok[..., None], q, _TAU)
    xx = np.where(ok, x, 0.5)
    lam_lo = (qq[..., 1] - qq[..., 0]) / TAIL_LO
    lam_hi = (qq[..., 4] - qq[..., 3]) / TAIL_LO
    out = np.empty(xx.shape)
    lo = xx < qq[..., 0]
    hi = xx > qq[..., 4]
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        tail_lo = np.where(lam_lo > 0, _TAU[0] * np.exp(np.minimum((xx - qq[..., 0]) / np.where(lam_lo > 0, lam_lo, 1.0), 0.0)), 0.0)
        tail_hi = np.where(lam_hi > 0, 1.0 - _TAU[0] * np.exp(np.minimum(-(xx - qq[..., 4]) / np.where(lam_hi > 0, lam_hi, 1.0), 0.0)), 1.0)
    mid = np.zeros(xx.shape)
    for k in range(4):
        a, b = qq[..., k], qq[..., k + 1]
        inside = (xx >= a) & (xx <= b) & ~lo & ~hi
        w = np.where(b > a, (xx - a) / np.where(b > a, b - a, 1.0), 1.0)
        mid = np.where(inside, _TAU[k] + w * (_TAU[k + 1] - _TAU[k]), mid)
    out = np.where(lo, tail_lo, np.where(hi, tail_hi, mid))
    return np.where(ok, np.clip(out, 0.0, 1.0), np.nan)


def reflect_dd(q: np.ndarray) -> np.ndarray:
    """q[..., 기간, 분위수 5] → [..., 기간] P(기간 안 최저 ≤ ln 0.85) = F(b) + exp(2μb/σ²)·F(b + 2μ).
    μ = 중앙값, σ = (q0.9 − q0.1)/(2·z0.9), b = ln 0.85 − β·σ/√h (10판과 같다). F 는 6판 자기 분포(cdf_from_q). 결과는 [0, 1] 로 자른다."""
    q = np.asarray(q, float)
    mu = q[..., 2]
    sig = (q[..., 4] - q[..., 0]) / (2.0 * Z90)
    ok = np.isfinite(q).all(axis=-1) & (sig > 0)
    s = np.where(ok, sig, 1.0)
    m = np.where(ok, mu, 0.0)
    b = V.DD_LOG - BETA_DISCRETE * s / np.sqrt(_HD)
    a = np.clip(2.0 * m * b / s ** 2, -50.0, 50.0)
    p = cdf_from_q(q, b) + np.exp(a) * cdf_from_q(q, b + 2.0 * m)
    return np.where(ok, np.clip(p, 0.0, 1.0), np.nan)


# ---------------------------------------------------------------- 2) 비교 모형 + BAR11·V11
def extend11(out: dict, P: dict) -> dict:
    """10판 extend10(BAR10·V10) + BAR11(낙폭만 반사 원리 값, 나머지 6판) + V11(낙폭만 섞은 값, 나머지 6판)."""
    o = L10.extend10(out, P)
    fq6 = out["FQ"][:, I_V6].astype(float)
    fp6 = out["FP"][:, I_V6].astype(float)
    known = np.isfinite(fp6[:, :, I_DD])
    pr = np.where(known, reflect_dd(fq6), np.nan)
    fpr, fp11 = fp6.copy(), fp6.copy()
    fpr[:, :, I_DD] = pr
    fp11[:, :, I_DD] = L10.v10_dd(fp6[:, :, I_DD], pr)
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])
    six = slice(I_V6, I_V6 + 1)
    o["FQ"] = np.concatenate([o["FQ"], out["FQ"][:, six], out["FQ"][:, six]], axis=1)
    o["LQ"] = np.concatenate([o["LQ"], out["LQ"][:, six], out["LQ"][:, six]], axis=1)
    o["FP"] = np.concatenate([o["FP"], fpr[:, None].astype(np.float32), fp11[:, None].astype(np.float32)], axis=1)
    o["LB"] = np.concatenate([o["LB"], ((fpr - truth) ** 2)[:, None], ((fp11 - truth) ** 2)[:, None]], axis=1)
    return o


def dd_stats11(P: dict, out: dict, eras: list, judged_end: str) -> dict:
    """낙폭 칸마다(판정 기간, 결과를 아는 점): 실제 빈도와 6판·BAR10·BAR11·V10·V11 평균 확률(전체·시대별), 6판 낙폭이 기간 순서를 어긴 점의 비율."""
    res = {}
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])[:, :, I_DD]
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    fp = out["FP"][:, :, :, I_DD].astype(float)
    r = lambda x: None if not np.isfinite(x) else round(float(x), 4)  # noqa: E731
    names = {"V6": I_V6, "BAR10": I_BAR10, "BAR11": I_BAR11, "V10": I_V10, "V11": I_V11}
    for hi, h in enumerate(HORIZONS):
        ok = (np.isfinite(truth[:, hi]) & np.isfinite(fp[:, I_V11, hi]) & (P["END"][:, hi] <= np.datetime64(judged_end))
              & (P["date"] >= first) & (P["date"] <= last))
        if not ok.any():
            continue

        def means(sel):
            d = {k: r(fp[sel, i, hi].mean()) for k, i in names.items()}
            d.update(rate=r(truth[sel, hi].mean()), n=int(sel.sum()))
            return d

        d = means(ok)
        d["by_era"] = {nm: means(ok & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))) for nm, lo, hi_ in eras
                       if (ok & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))).any()}
        if hi > 0:
            prev = fp[ok, I_V6, hi - 1]
            d["v6_below_shorter"] = r(np.mean(np.isfinite(prev) & (fp[ok, I_V6, hi] < prev - 1e-9)))
        res[str(h)] = d
    return res


# ---------------------------------------------------------------- 3) 점수
COMPARES = (("vs_clim", I_V11, I_CLIM), ("vs_v1", I_V11, I_ENS1), ("vs_v10", I_V11, I_V10), ("vs_v6", I_V11, I_V6), ("vs_bar11", I_V11, I_BAR11), ("vs_v5", I_V11, I_V5),
            ("bar11_vs_v6", I_BAR11, I_V6), ("bar11_vs_bar10", I_BAR11, I_BAR10), ("v10_vs_v1", I_V10, I_ENS1), ("v10_vs_v6", I_V10, I_V6),
            ("v6_vs_v1", I_V6, I_ENS1), ("v5_vs_v1", I_V5, I_ENS1), ("v3_vs_v1", I_V3, I_ENS1), ("v1_vs_clim", I_ENS1, I_CLIM),
            ("v6_vs_clim", I_V6, I_CLIM))


def score_layer11(P: dict, out: dict, eras: list, judged_end: str, alpha_family: float) -> dict:
    """칸(기간 × 종류)마다: V11 대 CLIM(표시 등급)·대 ENS1(판정)·대 V10·V6·BAR11, BAR11 대 V6·BAR10, V10·V6·V5·V3 대 ENS1(같은 실행 재현), 모형별 기량."""
    cells = {}
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    for hi, h in enumerate(HORIZONS):
        for k, kind in enumerate(KINDS):
            L = L2.cell_loss(out, hi, k)
            if not np.isfinite(L[:, I_V11]).any():
                continue
            c = {nm: L2.compare(P, L, m, b, hi, eras, judged_end, alpha_family) for nm, m, b in COMPARES}
            ok = np.isfinite(L).all(axis=1) & (P["END"][:, hi] <= np.datetime64(judged_end)) & (P["date"] >= first) & (P["date"] <= last)
            by = pd.DataFrame(L[ok]).groupby(P["date"][ok]).mean().mean() if ok.any() else None
            c["expert_skill"] = {} if by is None else {MODELS11[e]: V._skill(by[0], by[e]) for e in range(1, M11)}
            cells[f"{h}:{kind}"] = c
    return cells


# ---------------------------------------------------------------- 4) 실시간 예측
def v11_live(q6: np.ndarray, p6: np.ndarray) -> tuple:
    """자산 하나의 6판 분위수 [기간, 분위수]·확률 [기간, 사건] → (BAR11 낙폭 [기간], V11 확률 [기간, 사건]). 분위수는 6판 그대로."""
    q6 = np.asarray(q6, float)
    p11 = np.asarray(p6, float).copy()
    pr = np.where(np.isfinite(p11[:, I_DD]), reflect_dd(q6), np.nan)
    p11[:, I_DD] = L10.v10_dd(p11[:, I_DD], pr)
    return pr, p11
