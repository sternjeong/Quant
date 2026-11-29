"""판단 엔진 공용 코드 6판 (desk-engine-lab-v6) — 기간별 변동성 회귀 입력, 낙폭 확률은 HAR-X 단독, 시장 층에 옵션 내재 변동성(VIX).

규칙은 SPEC.md 에 고정되어 있다(결과를 보기 전에 고정 — 바꾸려면 새 id). 1~3·5판 파일은 고치지 않고 그대로 불러 쓴다:
  1) extended_frames6 / variant : 점 표에 5판 입력(x5·xneg)과 VIX 를 붙이고, 회귀 입력 묶음(짧은 묶음·긴 묶음·5판 묶음)마다 점 표를 만든다
  2) walk6                      : 3판 walk3 를 묶음마다 한 번씩 돈다(전문가·가중·보정 계산은 3판 코드 그대로). 기간은 서로 독립이라
                                   21·63일은 짧은 묶음, 126·252일은 긴 묶음의 결과를 이어 붙인다
  3) merge6                     : 비교 모형 12개를 모은다. V6 = 시장 층은 보정을 섞은 것, 업종·종목 층은 보정 전 + 낙폭 확률만 HARX6 단독
  4) score_layer6 / scale_cells6: 예측 손실 비교(판정)와 변동성 예측 자체의 오차 비교(보고)
  5) export_library6·latest_state6·forecast_live6
numpy·pandas 만 쓴다. 주문·엔진과 연결되어 있지 않다.
"""

from __future__ import annotations

import contextlib
import importlib.util
import math
import sys
from pathlib import Path
from typing import Callable, Optional

import numpy as np
import pandas as pd

LAB_VERSION = "desk-engine-lab/v6"
EXTRA6 = ("x5", "xneg", "xvix")                        # 점에 붙이는 값: ln 5일 변동성, ln 21일 하락 변동성, ln VIX(일 단위)
ADD5 = ("d5", "dneg", "lev", "levneg", "ddp")          # 5판이 더한 입력(5판 lab 의 hx_extend 그대로)
VIX_ADD = ("vgap", "vknown")                           # ln VIX(일 단위) − ln 21일 변동성(±2 안, 모르면 0)과 VIX 를 아는지(1/0)
SHORT_ADD = {"market": ADD5 + VIX_ADD, "industry": ADD5, "stock": ADD5}   # 21·63일 묶음
LONG_ADD = ("ddp",)                                    # 126·252일 묶음: 21일 이하로 재는 입력(d5·dneg·lev·levneg·VIX)은 뺀다
VIX_CLIP = 2.0
SHORT_H, LONG_H = (0, 1), (2, 3)                       # HORIZONS 색인: 21·63일 / 126·252일
CALIBRATE = {"market": True, "industry": False, "stock": False}           # 5판과 같다
DD_FROM_HARX = {"market": False, "industry": True, "stock": True}         # 낙폭 확률을 HARX6 단독으로 내는 층
MODELS6 = ("CLIM", "ENS1", "HAR", "V3", "HARX5", "ENS5", "V3X5", "V5", "HARX6", "ENS6", "V3X6", "V6")
_HERE = Path(__file__).resolve().parent


def v5():
    """5판 lab 모듈(고치지 않는다). 3판·2판·1판 lab 도 이 모듈을 거쳐 불러온다."""
    name = "desk_engine_lab_v5"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, _HERE.parent / "desk-engine-lab-v5" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


L5 = v5()
L3, L2, V = L5.L3, L5.L2, L5.V
HORIZONS, TAUS, EVENTS, KINDS, H = V.HORIZONS, V.TAUS, V.EVENTS, V.KINDS, V.H
I_DD = EVENTS.index("dd15")
M6 = len(MODELS6)
(I_CLIM, I_ENS1, I_HAR, I_V3, I_HARX5, I_ENS5, I_V3X5, I_V5, I_HARX6, I_ENS6, I_V3X6, I_V6) = range(M6)
KEEP_BASE = (0, L3.I_ENS1, L3.I_HAR, L3.I_V3)          # 원래 점 걸음에서 쓰는 3판 모형: CLIM·ENS1·HAR·V3
KEEP_X = (L3.I_ENS1, L3.I_HAR, L3.I_ENS3, L3.I_V3)     # 입력을 늘린 걸음에서 쓰는 3판 모형: ENS1(일치 확인)·HAR·ENS3·V3
STATS = ("weights1", "weights2", "shifts2", "weights3", "shifts3", "blend", "cal_active", "realized_dates", "blend_dates")
BULK = ("FQ", "FP", "LQ", "LB")


# ---------------------------------------------------------------- 1) 입력
def vix_log_daily(vix: pd.Series) -> pd.Series:
    """VIX 종가(연율 %) → ln 일 단위 변동성."""
    v = pd.to_numeric(vix, errors="coerce").astype(float)
    v = v[v > 0]
    return np.log(v / 100.0 / math.sqrt(252.0))


def extra_frame6(lp: pd.Series, lvix: Optional[pd.Series]) -> pd.DataFrame:
    """로그 가격 → 날짜별 x5·xneg(5판 그대로)·xvix(그날까지 알려진 마지막 VIX, 3일까지 앞 값으로 채움). 그날 종가까지만 쓴다."""
    f = L5.extra_frame(lp)
    if lvix is None or not len(lvix):
        f["xvix"] = np.nan
    else:
        idx = lvix.index.union(lp.index)
        f["xvix"] = lvix.reindex(idx).ffill(limit=3).reindex(lp.index).to_numpy(dtype=float)
    return f


@contextlib.contextmanager
def extended_frames6(lvix: Optional[pd.Series]):
    """이 안에서 만든 점 표에는 XE(점별 x5·xneg·xvix)가 붙는다. 5판처럼 2판의 asset_frame2·attach 를 잠시 감싼다(점 집합·2판 열은 그대로)."""
    frame0, attach0 = L2.asset_frame2, L2.attach

    def frame(lp, mlp=None):
        f = frame0(lp, mlp)
        f[list(EXTRA6)] = extra_frame6(lp, lvix)
        return f

    def attach(P, frames, with_market, borrow=None):
        P2 = attach0(P, frames, with_market, borrow)
        XE = np.full((len(P["date"]), len(EXTRA6)), np.nan)
        for k, name in enumerate(P["names"]):
            idx = np.where(P["asset"] == k)[0]
            if len(idx):
                XE[idx] = frames[name].reindex(pd.DatetimeIndex(P["date"][idx].astype("datetime64[ns]")))[list(EXTRA6)].to_numpy(dtype=float)
        P2["XE"] = XE
        return P2

    L2.asset_frame2, L2.attach = frame, attach
    try:
        yield
    finally:
        L2.asset_frame2, L2.attach = frame0, attach0


def add_columns(HX: np.ndarray, hx: tuple, XE: np.ndarray, XRAW: np.ndarray) -> dict:
    """더할 수 있는 입력 전부(이름 → 열). 5판 다섯 열은 5판 hx_extend 그대로, VIX 두 열은 모르면 (0, 0)."""
    five = L5.hx_extend(HX, hx, XE[:, :2], XRAW)[:, HX.shape[1]:]
    cols = {n: five[:, j] for j, n in enumerate(ADD5)}
    g = XE[:, 2] - HX[:, list(hx).index("h21")]
    known = np.isfinite(g)
    cols["vgap"] = np.where(known, np.clip(np.where(known, g, 0.0), -VIX_CLIP, VIX_CLIP), 0.0)
    cols["vknown"] = known.astype(float)
    return cols


def variant(P: dict, add: tuple, calibrate: bool, borrow: Optional[dict] = None) -> dict:
    """3판 점 표 → 회귀 입력을 늘린 점 표(add 의 열을 원래 입력 뒤에). 재무 순위는 '모름'(5판처럼 가격 자료만 쓴다)."""
    cols = add_columns(P["HX"], P["hx"], P["XE"], P["XRAW"])
    Q = dict(P)
    Q.update(HX=np.column_stack([P["HX"]] + [cols[n] for n in add]), hx=tuple(P["hx"]) + tuple(add), FR=np.full_like(P["FR"], np.nan),
             FXRAW=np.full_like(P["FXRAW"], np.nan), borrow=borrow if P.get("borrow") is not None else None, calibrate=bool(calibrate))
    return Q


def variants(name: str, P: dict, borrow: Optional[dict] = None) -> dict:
    """한 층의 점 표 묶음: base(3판 그대로)·v5(5판 그대로)·short(21·63일)·long(126·252일). borrow = 업종 층의 같은 묶음(시장 층만)."""
    cal = CALIBRATE[name]
    b = borrow or {}
    out = {"base": P, "v5": variant(P, ADD5, cal, b.get("v5")), "long": variant(P, LONG_ADD, cal, b.get("long"))}
    out["short"] = out["v5"] if SHORT_ADD[name] == ADD5 else variant(P, SHORT_ADD[name], cal, b.get("short"))
    return out


# ---------------------------------------------------------------- 2) 걸어 나가기
def trim(o: dict, keep: tuple) -> dict:
    """walk3 결과에서 쓰는 모형만 남긴다(메모리·체크포인트 크기)."""
    t = {k: o[k][:, list(keep)].copy() for k in BULK}
    t["S3"] = o["S3"].copy()
    t.update({k: o[k] for k in STATS})
    return t


def walk_one(Q: dict, tag: str, progress: Optional[Callable[[str, int, int], None]] = None) -> dict:
    keep = KEEP_BASE if tag == "base" else KEEP_X
    return trim(L3.walk3(Q, None if progress is None else (lambda i, n: progress(tag, i, n))), keep)


def walk_tags(name: str) -> tuple:
    """걸어 나갈 묶음. 업종·종목 층의 짧은 묶음은 5판 묶음과 같아 한 번만 돈다."""
    return ("base", "v5", "long") if SHORT_ADD[name] == ADD5 else ("base", "v5", "short", "long")


def merge6(name: str, walks: dict) -> dict:
    """묶음별 걸음(trim 한 것) → 비교 모형 12개. ENS1 은 모든 걸음에서 같아야 한다(회귀 입력을 쓰지 않는다)."""
    base, w5, wl = walks["base"], walks["v5"], walks["long"]
    ws = walks.get("short", w5)
    for w in (w5, ws, wl):
        for key in ("FQ", "FP"):
            if not np.allclose(base[key][:, 1], w[key][:, 0], equal_nan=True):
                raise RuntimeError("1판 앙상블이 걸음마다 다르다 — 점 표가 어긋났다")
    n = base["FQ"].shape[0]
    out = {"FQ": np.full((n, M6, H, len(TAUS)), np.nan, np.float32), "FP": np.full((n, M6, H, len(EVENTS)), np.nan, np.float32),
           "LQ": np.full((n, M6, H), np.nan), "LB": np.full((n, M6, H, len(EVENTS)), np.nan)}
    cal = CALIBRATE[name]
    # 걸음 안 색인: base = (CLIM, ENS1, HAR, V3), 나머지 = (ENS1, HAR, ENS3, V3)
    for key in BULK:
        out[key][:, [I_CLIM, I_ENS1, I_HAR, I_V3]] = base[key]
        out[key][:, [I_HARX5, I_ENS5, I_V3X5]] = w5[key][:, [1, 2, 3]]
        out[key][:, I_V5] = w5[key][:, 3 if cal else 2]
        for hs, w in ((SHORT_H, ws), (LONG_H, wl)):
            hs = list(hs)
            out[key][:, I_HARX6, hs] = w[key][:, 1, hs]
            out[key][:, I_ENS6, hs] = w[key][:, 2, hs]
            out[key][:, I_V3X6, hs] = w[key][:, 3, hs]
        out[key][:, I_V6] = out[key][:, I_V3X6 if cal else I_ENS6]
    if DD_FROM_HARX[name]:
        out["FP"][:, I_V6, :, I_DD] = out["FP"][:, I_HARX6, :, I_DD]
        out["LB"][:, I_V6, :, I_DD] = out["LB"][:, I_HARX6, :, I_DD]
    s6 = ws["S3"].copy()
    s6[:, list(LONG_H)] = wl["S3"][:, list(LONG_H)]
    out.update(S_HAR=base["S3"], S_HARX5=w5["S3"], S_HARX6=s6, calibrate=cal, dd_harx=DD_FROM_HARX[name],
               stats_short={k: ws[k] for k in STATS}, stats_long={k: wl[k] for k in STATS}, stats_v5={k: w5[k] for k in STATS})
    return out


def walk6(name: str, Ps: dict, progress: Optional[Callable[[str, int, int], None]] = None, done: Optional[dict] = None,
          on_walk: Optional[Callable[[str, dict], None]] = None) -> dict:
    """묶음마다 walk3 를 돌고 merge6. done = 이미 끝난 걸음(체크포인트), on_walk = 걸음 하나가 끝날 때마다 부른다."""
    walks = dict(done or {})
    for tag in walk_tags(name):
        if tag not in walks:
            walks[tag] = walk_one(Ps[tag], tag, progress)
            if on_walk is not None:
                on_walk(tag, walks[tag])
    return merge6(name, walks)


# ---------------------------------------------------------------- 3) 점수
COMPARES = (("vs_clim", I_V6, I_CLIM), ("vs_v1", I_V6, I_ENS1), ("vs_v5", I_V6, I_V5), ("vs_v3", I_V6, I_V3),
            ("v5_vs_v1", I_V5, I_ENS1), ("v3_vs_v1", I_V3, I_ENS1), ("v1_vs_clim", I_ENS1, I_CLIM), ("vs_harx6", I_V6, I_HARX6),
            ("harx6_vs_harx5", I_HARX6, I_HARX5), ("harx5_vs_har", I_HARX5, I_HAR), ("ens6_vs_v1", I_ENS6, I_ENS1))
COVERAGE = (I_ENS1, I_V3, I_V5, I_V6)


def score_layer6(P: dict, out: dict, eras: list, judged_end: str, alpha_family: float) -> dict:
    """칸(기간 × 종류)마다: V6 대 CLIM(표시 등급)·V6 대 ENS1(판정)·V6 대 V5·V3, V5·V3 대 ENS1(같은 실행 재현), V6 대 HARX6,
    HARX6 대 HARX5(기간별 입력·VIX 효과), HARX5 대 HAR, 보정 전 ENS6 대 ENS1, 모형별 기량, 구간 적중."""
    cells = {}
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    for hi, h in enumerate(HORIZONS):
        for k, kind in enumerate(KINDS):
            L = L2.cell_loss(out, hi, k)
            if not np.isfinite(L[:, I_V6]).any():
                continue
            c = {nm: L2.compare(P, L, m, b, hi, eras, judged_end, alpha_family) for nm, m, b in COMPARES}
            ok = np.isfinite(L).all(axis=1) & (P["END"][:, hi] <= np.datetime64(judged_end)) & (P["date"] >= first) & (P["date"] <= last)
            by = pd.DataFrame(L[ok]).groupby(P["date"][ok]).mean().mean() if ok.any() else None
            c["expert_skill"] = {} if by is None else {MODELS6[e]: V._skill(by[0], by[e]) for e in range(1, M6)}
            if k == 0 and ok.any():
                y = P["RET"][ok, hi]
                c["coverage80"] = {MODELS6[e]: float(((y >= out["FQ"][ok, e, hi, 0]) & (y <= out["FQ"][ok, e, hi, 4])).mean()) for e in COVERAGE}
            cells[f"{h}:{kind}"] = c
    return cells


def scale_cells6(P: dict, out: dict, eras: list, judged_end: str, alpha_family: float) -> dict:
    """변동성 예측 자체의 오차(보고): 기간마다 로그 오차²·QLIKE 를 1판 축척·HAR·HARX5·HARX6 로 비교."""
    res = {}
    pairs = (("harx6_vs_harx5", 3, 2), ("harx5_vs_har", 2, 1), ("harx6_vs_har", 3, 1), ("har_vs_v1", 1, 0))
    for hi, h in enumerate(HORIZONS):
        rv = np.maximum(P["RV"][:, hi], L2.RV_FLOOR)
        S = np.column_stack([P["S"][:, hi], out["S_HAR"][:, hi], out["S_HARX5"][:, hi], out["S_HARX6"][:, hi]])
        with np.errstate(divide="ignore", invalid="ignore"):
            ratio = (rv[:, None] / S) ** 2
            losses = {"log2": (np.log(rv)[:, None] - np.log(S)) ** 2, "qlike": ratio - np.log(ratio) - 1.0}
        res[str(h)] = {nm: {pn: L2.compare(P, L, a, b, hi, eras, judged_end, alpha_family) for pn, a, b in pairs} for nm, L in losses.items()}
    return res


# ---------------------------------------------------------------- 4) 모형 저장·실시간 예측
def export_library6(Pshort: dict) -> pd.DataFrame:
    """자료 끝 시점의 서고(앞선 판과 같은 점). 짧은 묶음의 회귀 입력 열(hx_*)을 모두 담는다 — 긴 묶음 입력은 그 일부다."""
    return L2.export_library2(Pshort)


def library_from_frame6(df: pd.DataFrame, hx: list) -> dict:
    """서고 표 → 묶음 하나(hx)의 서고. 다른 묶음의 회귀 입력 열은 버린다(열 순서는 그대로라 hx 순서와 같다)."""
    drop = [c for c in df.columns if c.startswith("hx_") and c[3:] not in hx]
    lib = L2.library_from_frame2(df.drop(columns=drop))
    lib["FR"] = np.full((len(df), len(L3.FX)), np.nan)
    return lib


def latest_state6(lp: pd.Series, mlp: Optional[pd.Series] = None, lvix: Optional[pd.Series] = None) -> Optional[dict]:
    """가격 이력의 마지막 날 상태(2판 상태 + 더할 수 있는 입력 전부, 이름 → 값 'hx_all'). 이력이 모자라면 None."""
    st = L2.latest_state2(lp, mlp)
    if st is None:
        return None
    hx = L2.hx_names(mlp is not None)
    HX = np.asarray(st["hx"], float)[None, :]
    xe = extra_frame6(lp, lvix).iloc[[-1]].to_numpy(dtype=float)
    cols = add_columns(HX, hx, xe, np.asarray(st["xs"], float)[None, :])
    st["hx_all"] = {**{n: float(HX[0, j]) for j, n in enumerate(hx)}, **{n: float(c[0]) for n, c in cols.items()}}
    return st


def forecast_live6(libs: dict, layer: dict, state: dict, blibs: Optional[dict] = None) -> dict:
    """자산 하나의 지금 예측. libs/blibs = {"short", "long"} 서고, layer = model.json 의 층, state = latest_state6 결과.
    3판 실시간 경로를 묶음마다 부르고 기간을 이어 붙인다(21·63일 짧은 묶음, 126·252일 긴 묶음)."""
    f = {}
    for tag in ("short", "long"):
        cfg = layer[tag]
        st = dict(state, hx=[state["hx_all"][n] for n in cfg["hx"]])
        f[tag] = L3.forecast_live3(libs[tag], cfg, st, None if blibs is None else blibs.get(tag))
    rows = {hi: ("short" if hi in SHORT_H else "long") for hi in range(H)}
    pick = "V3" if layer["calibrate"] else "ENS3"
    q = {k: np.array([f[rows[hi]]["q"][src][hi] for hi in range(H)]) for k, src in
         (("CLIM", "CLIM"), ("ENS1", "ENS1"), ("HARX6", "HAR"), ("ENS6", "ENS3"), ("V6", pick))}
    p = {k: np.array([f[rows[hi]]["p"][src][hi] for hi in range(H)]) for k, src in
         (("CLIM", "CLIM"), ("ENS1", "ENS1"), ("HARX6", "HAR"), ("ENS6", "ENS3"), ("V6", pick))}
    if layer["dd_harx"]:
        p["V6"][:, I_DD] = p["HARX6"][:, I_DD]
    return {"q": q, "p": p, "n": [f[rows[hi]]["n"][hi] for hi in range(H)],
            "weights": {tag: f[tag]["weights"] for tag in ("short", "long")}}
