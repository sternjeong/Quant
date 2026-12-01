"""판단 엔진 공용 코드 13판 (desk-engine-lab-v13) — 10판 확률 위에서 종목의 시장 초과 확률만 '그 시점까지 공시된 재무의 같은 날 순위'로 고정 폭만큼 기울인다(배우는 값 없음).

규칙은 SPEC.md 에 고정되어 있다(결과를 보기 전에 고정 — 바꾸려면 새 id). 6·10·11·12판 파일은 고치지 않고 그대로 불러 쓴다:
  1) 걸어 나가기·비교 모형은 6판, BAR10·V10 은 10판, BAR11·V11 은 11판, V12 는 12판 그대로(extend12)
  2) fund_rank  : 점마다 재무 순위(3판 FR: 매출총이익/자산·분기 매출 전년비·분기 순이익 전년비)의 아는 것만 평균. 하나도 모르면 nan
  3) V13 = 10판(V10) 확률에서 종목 시장 초과 확률만 p + K·√(h/63)·(u − 0.5)(12판 beat_tilt). 업종·시장 층은 10판 그대로
  4) extend13, score_layer13, beat_stats13, v13_live
numpy·pandas 만 쓴다. 주문·엔진과 연결되어 있지 않다.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

LAB_VERSION = "desk-engine-lab/v13"
K_FUND = {"market": 0.0, "industry": 0.0, "stock": 0.04}      # 63일에서 순위 1 단위당 시장 초과 확률 이동(끝 순위 ±0.02). 문헌 크기에서 정함, 이 자료로 맞추지 않는다
FUND_ITEMS = ("gp_assets", "rev_yoy", "ni_yoy")                # 3판 FX 중 쓰는 것(rev_acc 는 뺀다)
_HERE = Path(__file__).resolve().parent


def v12():
    """12판 lab 모듈(고치지 않는다)."""
    name = "desk_engine_lab_v12"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, _HERE.parent / "desk-engine-lab-v12" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


L12 = v12()
L11, L10, L6, L3, L2, V = L12.L11, L12.L10, L12.L6, L12.L3, L12.L2, L12.V
HORIZONS, TAUS, EVENTS, KINDS, H = V.HORIZONS, V.TAUS, V.EVENTS, V.KINDS, V.H
QUINTILES = L12.QUINTILES
MODELS13 = L12.MODELS12 + ("V13",)
M13 = len(MODELS13)
I_V13 = M13 - 1
(I_CLIM, I_ENS1, I_HAR, I_V3, I_HARX5, I_ENS5, I_V3X5, I_V5, I_HARX6, I_ENS6, I_V3X6, I_V6) = range(L6.M6)
I_BAR10, I_V10, I_BAR11, I_V11, I_V12 = L12.I_BAR10, L12.I_V10, L12.I_BAR11, L12.I_V11, L12.I_V12
walk_one, walk_tags, merge6, variants, extended_frames6 = L6.walk_one, L6.walk_tags, L6.merge6, L6.variants, L6.extended_frames6
I_DD, I_BEAT = L12.I_DD, L12.I_BEAT
beat_tilt = L12.beat_tilt
_J = tuple(L3.FX.index(c) for c in FUND_ITEMS)


# ---------------------------------------------------------------- 1) 재무 순위
def fund_rank(P: dict) -> np.ndarray:
    """점마다 재무 순위(같은 날 값이 있는 종목 사이 (순위 − 0.5)/개수) 중 FUND_ITEMS 의 아는 것만 평균. 하나도 모르거나 FR 이 없으면 nan."""
    fr = P.get("FR")
    if fr is None or not len(fr):
        return np.full(len(P["date"]), np.nan)
    sub = np.asarray(fr, float)[:, list(_J)]
    n = np.isfinite(sub).sum(axis=1)
    with np.errstate(invalid="ignore"):
        return np.where(n > 0, np.nansum(sub, axis=1) / np.maximum(n, 1), np.nan)


# ---------------------------------------------------------------- 2) 비교 모형 + V13
def extend13(out: dict, P: dict, layer: str) -> dict:
    """12판 extend12(BAR10·V10·BAR11·V11·V12) + V13(10판 확률에서 종목 시장 초과만 재무 순위로 기울임, 분위수는 6판)."""
    o = L12.extend12(out, P, layer)
    fp13 = o["FP"][:, I_V10].astype(float)
    k = K_FUND[layer]
    if k:
        fp13[:, :, I_BEAT] = beat_tilt(fp13[:, :, I_BEAT], fund_rank(P), k)
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])
    six = slice(I_V6, I_V6 + 1)
    o["FQ"] = np.concatenate([o["FQ"], out["FQ"][:, six]], axis=1)
    o["LQ"] = np.concatenate([o["LQ"], out["LQ"][:, six]], axis=1)
    o["FP"] = np.concatenate([o["FP"], fp13[:, None].astype(np.float32)], axis=1)
    o["LB"] = np.concatenate([o["LB"], ((fp13 - truth) ** 2)[:, None]], axis=1)
    return o


def beat_stats13(P: dict, out: dict, eras: list, judged_end: str) -> dict:
    """시장 초과 칸마다(판정 기간, 결과를 알고 재무를 아는 점): 재무 순위 5분위별 실제 빈도와 6판·V13 평균 확률,
    시대별 위 5분위 − 아래 5분위 실제 빈도 차, 재무를 아는 점의 비율·전체 실제 빈도와 6판 평균(6판 시장 초과 확률의 치우침)."""
    res = {}
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])[:, :, I_BEAT]
    u = fund_rank(P)
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    fp = out["FP"][:, :, :, I_BEAT].astype(float)
    r = lambda x: None if not np.isfinite(x) else round(float(x), 4)  # noqa: E731
    qbin = np.full(len(u), -1)
    fin = np.isfinite(u)
    qbin[fin] = np.minimum((u[fin] * QUINTILES).astype(int), QUINTILES - 1)
    for hi, h in enumerate(HORIZONS):
        base = (np.isfinite(truth[:, hi]) & np.isfinite(fp[:, I_V13, hi]) & (P["END"][:, hi] <= np.datetime64(judged_end))
                & (P["date"] >= first) & (P["date"] <= last))
        if not base.any():
            continue
        ok = base & fin
        bins = []
        for b in range(QUINTILES):
            s = ok & (qbin == b)
            bins.append({"rate": r(truth[s, hi].mean()) if s.any() else None, "V6": r(fp[s, I_V6, hi].mean()) if s.any() else None,
                         "V13": r(fp[s, I_V13, hi].mean()) if s.any() else None, "n": int(s.sum())})
        by_era = {}
        for nm, lo, hi_ in eras:
            e = ok & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))
            top, bot = e & (qbin == QUINTILES - 1), e & (qbin == 0)
            if top.any() and bot.any():
                by_era[nm] = r(truth[top, hi].mean() - truth[bot, hi].mean())
        res[str(h)] = {"bins": bins, "known_share": r(ok.sum() / base.sum()), "rate_all": r(truth[base, hi].mean()),
                       "v6_all": r(fp[base, I_V6, hi].mean()), "n": int(base.sum()), "n_known": int(ok.sum()), "spread_by_era": by_era}
    return res


# ---------------------------------------------------------------- 3) 점수
COMPARES = (("vs_clim", I_V13, I_CLIM), ("vs_v1", I_V13, I_ENS1), ("vs_v10", I_V13, I_V10), ("vs_v6", I_V13, I_V6), ("vs_v5", I_V13, I_V5),
            ("v10_vs_v1", I_V10, I_ENS1), ("v10_vs_v6", I_V10, I_V6), ("v12_vs_v10", I_V12, I_V10),
            ("v6_vs_v1", I_V6, I_ENS1), ("v5_vs_v1", I_V5, I_ENS1), ("v3_vs_v1", I_V3, I_ENS1), ("v1_vs_clim", I_ENS1, I_CLIM),
            ("v6_vs_clim", I_V6, I_CLIM))


def score_layer13(P: dict, out: dict, eras: list, judged_end: str, alpha_family: float) -> dict:
    """칸(기간 × 종류)마다: V13 대 CLIM(표시 등급)·대 ENS1(판정)·대 V10·V6·V5, V10·V6·V5·V3 대 ENS1(같은 실행 재현), V12 대 V10, 모형별 기량."""
    cells = {}
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    for hi, h in enumerate(HORIZONS):
        for k, kind in enumerate(KINDS):
            L = L2.cell_loss(out, hi, k)
            if not np.isfinite(L[:, I_V13]).any():
                continue
            c = {nm: L2.compare(P, L, m, b, hi, eras, judged_end, alpha_family) for nm, m, b in COMPARES}
            ok = np.isfinite(L).all(axis=1) & (P["END"][:, hi] <= np.datetime64(judged_end)) & (P["date"] >= first) & (P["date"] <= last)
            by = pd.DataFrame(L[ok]).groupby(P["date"][ok]).mean().mean() if ok.any() else None
            c["expert_skill"] = {} if by is None else {MODELS13[e]: V._skill(by[0], by[e]) for e in range(1, M13)}
            cells[f"{h}:{kind}"] = c
    return cells


# ---------------------------------------------------------------- 4) 실시간 예측
def v13_live(q6: np.ndarray, p6: np.ndarray, u: float, layer: str) -> np.ndarray:
    """자산 하나의 6판 분위수 [기간, 분위수]·확률 [기간, 사건], 그날 재무 순위 u(모르면 nan) → V13 확률 [기간, 사건]. 분위수는 6판 그대로.
    u 는 판단판이 같은 날 같은 층 종목들의 공시된 재무로 계산해 넘긴다. 저장할 학습값이 없다."""
    _, p10 = L10.v10_live(np.asarray(q6, float), np.asarray(p6, float))
    p13 = p10.copy()
    if K_FUND[layer]:
        p13[:, I_BEAT] = beat_tilt(p10[:, I_BEAT], np.asarray(u, float), K_FUND[layer])
    return p13
