"""판단 엔진 공용 코드 16판 (desk-engine-lab-v16) — 업종·종목 층의 짧은 묶음(21·63일) 변동성 회귀 입력에 VIX 를 더하고(6판에서는 시장 층만),
그 위에 10판 낙폭 규칙을 그대로 얹는다.

규칙은 SPEC.md 에 고정되어 있다(결과를 보기 전에 고정 — 바꾸려면 새 id). 6·10판 파일은 고치지 않고 그대로 불러 쓴다:
  1) variants16 : 6판 variants + 'x16' 묶음 = 3판 점 표 + 5판 입력 + VIX 두 열(vgap·vknown, 6판 add_columns 그대로). 시장 층은 6판 짧은 묶음이 이미 VIX 를 써서 더하지 않는다
  2) walk_tags16: 6판 걸음 + 업종·종목 층은 'x16' 걸음 하나
  3) merge16    : 6판 merge6(그대로 V6) + 짧은 묶음을 x16 으로 바꾼 merge6(V6X) → 10판 extend10 을 각각 → V6X·V16 을 덧붙인다
                  V16 = V6X 의 분위수·확률 + 낙폭만 10판 규칙(6판 값과 이론 낙폭 확률 반반). 시장 층은 V6X = V6, V16 = V10
  4) score_layer16, scale16(변동성 예측 자체의 오차: VIX 를 더한 HARX 대 6판 HARX — 보고), vix_share
numpy·pandas 만 쓴다. 주문·엔진과 연결되어 있지 않다.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

LAB_VERSION = "desk-engine-lab/v16"
X16_ADD = ("d5", "dneg", "lev", "levneg", "ddp", "vgap", "vknown")    # 5판 입력 + VIX 두 열(시장 층 6판 짧은 묶음과 같은 열)
X16_LAYERS = ("industry", "stock")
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
MODELS16 = L10.MODELS10 + ("V6X", "V16")
M16 = len(MODELS16)
I_V6X, I_V16 = M16 - 2, M16 - 1
(I_CLIM, I_ENS1, I_HAR, I_V3, I_HARX5, I_ENS5, I_V3X5, I_V5, I_HARX6, I_ENS6, I_V3X6, I_V6) = range(L6.M6)
I_BAR10, I_V10 = L10.I_BAR10, L10.I_V10
I_DD = L10.I_DD
walk_one, merge6, extended_frames6 = L6.walk_one, L6.merge6, L6.extended_frames6
assert set(X16_ADD) == set(L6.ADD5 + L6.VIX_ADD) and L6.SHORT_ADD["market"] == L6.ADD5 + L6.VIX_ADD


# ---------------------------------------------------------------- 1) 점 표·걸음
def variants16(name: str, P: dict, borrow: dict = None) -> dict:
    """6판 variants + 업종·종목 층은 'x16'(5판 입력 + VIX). 시장 층은 6판 그대로."""
    out = L6.variants(name, P, borrow)
    if name in X16_LAYERS:
        out["x16"] = L6.variant(P, X16_ADD, L6.CALIBRATE[name], None)
    return out


def walk_tags16(name: str) -> tuple:
    return L6.walk_tags(name) + (("x16",) if name in X16_LAYERS else ())


# ---------------------------------------------------------------- 2) 합치기 + V6X·V16
def merge16(name: str, walks: dict, P: dict) -> dict:
    """6판 merge6 → extend10(MODELS10), 짧은 묶음을 x16 으로 바꾼 merge6 → extend10 의 V6·V10 을 V6X·V16 으로 덧붙인다.
    out['S_HARX6X'] = VIX 를 더한 HARX 축척(짧은 기간, 긴 기간은 6판과 같다), out['stats_x16'] = x16 걸음 통계(실시간 모형용)."""
    base = {k: v for k, v in walks.items() if k != "x16"}
    add = None
    if "x16" in walks:                                         # 먼저 만들고 두 열만 남긴다(층 하나에 큰 표가 두 벌 생기지 않게)
        ox = merge6(name, dict(base, short=walks["x16"]))
        s_x, st_x = ox["S_HARX6"], ox["stats_short"]
        ox = L10.extend10(ox, P)
        add = {key: ox[key][:, [I_V6, I_V10]].copy() for key in L6.BULK}
        del ox
    o = L10.extend10(merge6(name, base), P)
    if add is None:
        add = {key: o[key][:, [I_V6, I_V10]] for key in L6.BULK}
        s_x, st_x = o["S_HARX6"], o["stats_short"]
    for key in L6.BULK:
        o[key] = np.concatenate([o[key], add[key]], axis=1)
    o["S_HARX6X"], o["stats_x16"] = s_x, st_x
    return o


def vix_share(P: dict, judged_end: str) -> dict:
    """VIX 를 아는 점의 비율(판정 기간 21일 칸 기준, 전체·연대별)."""
    if "XE" not in P:
        return {}
    known = np.isfinite(np.asarray(P["XE"], float)[:, 2])
    ok = P["END"][:, 0] <= np.datetime64(judged_end)
    yrs = pd.DatetimeIndex(P["date"]).year.to_numpy()
    dec = (yrs // 10) * 10
    return {"all": round(float(known[ok].mean()), 4) if ok.any() else None,
            "by_decade": {str(d): round(float(known[ok & (dec == d)].mean()), 4) for d in np.unique(dec[ok])}}


def dd_stats16(P: dict, out: dict, eras: list, judged_end: str) -> dict:
    """낙폭 칸마다(판정 기간, 결과를 아는 점): 실제 빈도와 6판·V10·V6X·V16 평균 확률(전체·시대별)."""
    res = {}
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])[:, :, I_DD]
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    fp = out["FP"][:, :, :, I_DD].astype(float)
    r = lambda x: None if not np.isfinite(x) else round(float(x), 4)  # noqa: E731
    for hi, h in enumerate(HORIZONS):
        ok = (np.isfinite(truth[:, hi]) & np.isfinite(fp[:, I_V16, hi]) & np.isfinite(fp[:, I_V10, hi])
              & (P["END"][:, hi] <= np.datetime64(judged_end)) & (P["date"] >= first) & (P["date"] <= last))
        if not ok.any():
            continue

        def means(sel):
            return {"rate": r(truth[sel, hi].mean()), "V6": r(fp[sel, I_V6, hi].mean()), "V10": r(fp[sel, I_V10, hi].mean()),
                    "V6X": r(fp[sel, I_V6X, hi].mean()), "V16": r(fp[sel, I_V16, hi].mean()), "n": int(sel.sum())}

        d = means(ok)
        d["by_era"] = {nm: means(ok & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))) for nm, lo, hi_ in eras
                       if (ok & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))).any()}
        res[str(h)] = d
    return res


# ---------------------------------------------------------------- 3) 점수
COMPARES = (("vs_clim", I_V16, I_CLIM), ("vs_v1", I_V16, I_ENS1), ("vs_v10", I_V16, I_V10), ("vs_v6", I_V16, I_V6), ("vs_v5", I_V16, I_V5),
            ("v6x_vs_v6", I_V6X, I_V6), ("v6x_vs_v1", I_V6X, I_ENS1),
            ("v10_vs_v1", I_V10, I_ENS1), ("v10_vs_v6", I_V10, I_V6),
            ("v6_vs_v1", I_V6, I_ENS1), ("v5_vs_v1", I_V5, I_ENS1), ("v3_vs_v1", I_V3, I_ENS1), ("v1_vs_clim", I_ENS1, I_CLIM),
            ("v6_vs_clim", I_V6, I_CLIM))


def score_layer16(P: dict, out: dict, eras: list, judged_end: str, alpha_family: float) -> dict:
    """칸(기간 × 종류)마다: V16 대 CLIM(표시 등급)·대 ENS1(판정)·대 V10·V6·V5, V6X 대 V6·ENS1, V10·V6·V5·V3 대 ENS1(같은 실행 재현), 모형별 기량."""
    cells = {}
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    for hi, h in enumerate(HORIZONS):
        for k, kind in enumerate(KINDS):
            L = L2.cell_loss(out, hi, k)
            if not np.isfinite(L[:, I_V16]).any():
                continue
            c = {nm: L2.compare(P, L, m, b, hi, eras, judged_end, alpha_family) for nm, m, b in COMPARES}
            ok = np.isfinite(L).all(axis=1) & (P["END"][:, hi] <= np.datetime64(judged_end)) & (P["date"] >= first) & (P["date"] <= last)
            by = pd.DataFrame(L[ok]).groupby(P["date"][ok]).mean().mean() if ok.any() else None
            c["expert_skill"] = {} if by is None else {MODELS16[e]: V._skill(by[0], by[e]) for e in range(1, M16)}
            cells[f"{h}:{kind}"] = c
    return cells


def scale16(P: dict, out: dict, eras: list, judged_end: str, alpha_family: float) -> dict:
    """변동성 예측 자체의 오차(보고): 짧은 기간(21·63일)마다 로그 오차²·QLIKE 를 VIX 를 더한 HARX(x16) 대 6판 HARX 로 비교."""
    res = {}
    for hi in L6.SHORT_H:
        rv = np.maximum(P["RV"][:, hi], L2.RV_FLOOR)
        S = np.column_stack([out["S_HARX6"][:, hi], out["S_HARX6X"][:, hi]])
        with np.errstate(divide="ignore", invalid="ignore"):
            ratio = (rv[:, None] / S) ** 2
            losses = {"log2": (np.log(rv)[:, None] - np.log(S)) ** 2, "qlike": ratio - np.log(ratio) - 1.0}
        res[str(HORIZONS[hi])] = {nm: L2.compare(P, L, 1, 0, hi, eras, judged_end, alpha_family) for nm, L in losses.items()}
    return res


# ---------------------------------------------------------------- 4) 실시간 예측
def v16_live(q6x: np.ndarray, p6x: np.ndarray) -> tuple:
    """VIX 를 더한 6판 경로(짧은 묶음 = x16)의 분위수·확률 → (BAR10 낙폭, V16 확률). 10판 v10_live 와 같은 계산."""
    return L10.v10_live(q6x, p6x)
