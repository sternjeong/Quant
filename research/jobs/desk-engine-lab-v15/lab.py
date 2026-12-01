"""판단 엔진 공용 코드 15판 (desk-engine-lab-v15) — 10판 확률의 낙폭·시장 초과 확률을 '그 날짜까지 결과가 난 점들'로 걸어 나가며 다시 맞추되,
14판의 두 한계(확장 창이 오래된 국면을 기억함, 절편 하나로는 상태에 따라 다른 치우침을 못 고침)를 고친다:
가중은 결과 날짜의 나이로 반감(반감기 HALF_LIFE_DAYS), 절편과 함께 기울기도 맞춘다(Platt: σ(a + b·logit p)).

규칙은 SPEC.md 에 고정되어 있다(결과를 보기 전에 고정 — 바꾸려면 새 id). 6·10~14판 파일은 고치지 않고 그대로 불러 쓴다:
  1) 걸어 나가기·비교 모형은 6판, BAR10·V10 은 10판, ... V14 는 14판 그대로(extend14)
  2) recal_platt : 기준일 d 마다 '결과 날짜 < d'인 점들에 가중 w = 0.5^((d − 결과 날짜)/반감기)를 주고 능선 벌점 있는 가중 로지스틱 (a, b)
     (유효 점 수가 N_MIN 미만이면 (0, 1) = 그대로, a ∈ [−A_MAX, A_MAX], b ∈ [B_MIN, B_MAX])
  3) V15 = V10 확률에서 업종·종목의 낙폭(dd15)·시장 초과(beat) 확률만 σ(a + b·logit p). 오를 확률·분위수·시장 층은 10판(6판) 그대로
  4) extend15, score_layer15, calib_stats15, v15_live
numpy·pandas 만 쓴다. 주문·엔진과 연결되어 있지 않다.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

LAB_VERSION = "desk-engine-lab/v15"
HALF_LIFE_DAYS = 1826                                 # 결과 날짜 나이 5년(달력일)에 가중 절반
N_MIN = {"industry": 1000.0, "stock": 2000.0}         # 유효 점 수 (Σw)²/Σw² 가 이보다 적으면 그대로(a 0, b 1)
A_MAX, B_MIN, B_MAX = 0.5, 0.6, 1.4                   # 절편·기울기의 한계
RIDGE = 20.0                                          # 능선 벌점(가중 점 단위): RIDGE/2 · (a² + (b − 1)²)
NEWTON_STEPS = 8
_HERE = Path(__file__).resolve().parent


def v14():
    """14판 lab 모듈(고치지 않는다)."""
    name = "desk_engine_lab_v14"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, _HERE.parent / "desk-engine-lab-v14" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


L14 = v14()
L13, L12, L11, L10, L6, L3, L2, V = L14.L13, L14.L12, L14.L11, L14.L10, L14.L6, L14.L3, L14.L2, L14.V
HORIZONS, TAUS, EVENTS, KINDS, H = V.HORIZONS, V.TAUS, V.EVENTS, V.KINDS, V.H
MODELS15 = L14.MODELS14 + ("V15",)
M15 = len(MODELS15)
I_V15 = M15 - 1
(I_CLIM, I_ENS1, I_HAR, I_V3, I_HARX5, I_ENS5, I_V3X5, I_V5, I_HARX6, I_ENS6, I_V3X6, I_V6) = range(L6.M6)
I_BAR10, I_V10, I_BAR11, I_V11, I_V12, I_V13, I_V14 = L14.I_BAR10, L14.I_V10, L14.I_BAR11, L14.I_V11, L14.I_V12, L14.I_V13, L14.I_V14
walk_one, walk_tags, merge6, variants, extended_frames6 = L6.walk_one, L6.walk_tags, L6.merge6, L6.variants, L6.extended_frames6
I_DD, I_BEAT = L14.I_DD, L14.I_BEAT
RECAL_LAYERS, RECAL_EVENTS = L14.RECAL_LAYERS, L14.RECAL_EVENTS
_logit, _sig = L14._logit, L14._sig


def solve_platt(z: np.ndarray, y: np.ndarray, w: np.ndarray, ab0: tuple = (0.0, 1.0)) -> tuple:
    """가중 로그우도 Σ w·[y log σ(a + b z) + (1 − y) log(1 − σ)] − RIDGE/2·(a² + (b − 1)²) 의 최대(뉴턴, ab0 에서 시작), 한계로 자른다."""
    a, b = float(np.clip(ab0[0], -A_MAX, A_MAX)), float(np.clip(ab0[1], B_MIN, B_MAX))
    for _ in range(NEWTON_STEPS):
        s = _sig(a + b * z)
        r, v = w * (s - y), w * s * (1 - s)
        g = np.array([r.sum() + RIDGE * a, (r * z).sum() + RIDGE * (b - 1)])
        hh = np.array([[v.sum() + RIDGE, (v * z).sum()], [(v * z).sum(), (v * z * z).sum() + RIDGE]])
        try:
            step = np.linalg.solve(hh, g)
        except np.linalg.LinAlgError:
            break
        na, nb = float(np.clip(a - step[0], -A_MAX, A_MAX)), float(np.clip(b - step[1], B_MIN, B_MAX))
        if abs(na - a) < 1e-7 and abs(nb - b) < 1e-7:
            return na, nb
        a, b = na, nb
    return a, b


# ---------------------------------------------------------------- 1) 걸어 나가는 (a, b)
def recal_platt(p: np.ndarray, y: np.ndarray, date: np.ndarray, end: np.ndarray, n_min: float) -> tuple:
    """점마다 (a, b): 같은 기준일의 점은 같은 값. 기준일 d 에서는 결과 날짜 < d 이고 p·y 를 아는 점에 w = 0.5^((d − 결과 날짜)/반감기).
    유효 점 수가 n_min 미만이면 (0, 1)."""
    ok = np.isfinite(p) & np.isfinite(y) & ~np.isnat(end)
    z_all, y_all, e_all = _logit(p[ok]), y[ok], end[ok].astype("datetime64[D]")
    order = np.argsort(e_all, kind="stable")
    z_all, y_all, e_all = z_all[order], y_all[order], e_all[order]
    days, inv = np.unique(date.astype("datetime64[D]"), return_inverse=True)
    A, B = np.zeros(len(days)), np.ones(len(days))
    ab = (0.0, 1.0)
    for i, d in enumerate(days):
        k = int(np.searchsorted(e_all, d, side="left"))       # 결과 날짜 < d 인 점의 수
        if k == 0:
            continue
        w = 0.5 ** ((d - e_all[:k]).astype(float) / HALF_LIFE_DAYS)
        n_eff = w.sum() ** 2 / (w * w).sum()
        if n_eff < n_min:
            continue
        ab = solve_platt(z_all[:k], y_all[:k], w, ab)
        A[i], B[i] = ab
    return A[inv], B[inv]


def recal(p: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """σ(a + b·logit p). (a, b) = (0, 1) 이면 p 그대로(끝을 자르지 않는다), p 를 모르면 nan."""
    with np.errstate(invalid="ignore"):
        out = _sig(a + b * _logit(p))
    keep = (np.asarray(a) == 0) & (np.asarray(b) == 1)
    return np.where(keep, p, np.where(np.isfinite(p), out, np.nan))


# ---------------------------------------------------------------- 2) 비교 모형 + V15
def extend15(out: dict, P: dict, layer: str) -> dict:
    """14판 extend14(BAR10·V10·...·V14) + V15(V10 확률의 낙폭·시장 초과만 반감 가중 Platt 로 다시 맞춤, 분위수는 6판).
    o['A15']·o['B15'] = 절편·기울기 [점, 기간, 사건](다시 맞추지 않은 칸은 0·1)."""
    o = L14.extend14(out, P, layer)
    fp15 = o["FP"][:, I_V10].astype(float)
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])
    A, B = np.zeros_like(fp15), np.ones_like(fp15)
    if layer in RECAL_LAYERS:
        for hi in range(H):
            for e in RECAL_EVENTS:
                A[:, hi, e], B[:, hi, e] = recal_platt(fp15[:, hi, e], truth[:, hi, e], P["date"], P["END"][:, hi], N_MIN[layer])
                fp15[:, hi, e] = recal(fp15[:, hi, e], A[:, hi, e], B[:, hi, e])
    six = slice(I_V6, I_V6 + 1)
    o["FQ"] = np.concatenate([o["FQ"], out["FQ"][:, six]], axis=1)
    o["LQ"] = np.concatenate([o["LQ"], out["LQ"][:, six]], axis=1)
    o["FP"] = np.concatenate([o["FP"], fp15[:, None].astype(np.float32)], axis=1)
    o["LB"] = np.concatenate([o["LB"], ((fp15 - truth) ** 2)[:, None]], axis=1)
    o["A15"], o["B15"] = A, B
    return o


def calib_stats15(P: dict, out: dict, eras: list, judged_end: str) -> dict:
    """낙폭·시장 초과 칸마다(판정 기간, 결과를 아는 점), 시대별: 실제 빈도와 6판·V10·V14·V15 평균 확률, 평균 a·b.
    6판 확률 위·아래 반(시대 안 중앙값으로 나눔)의 실제 빈도와 V10·V15 평균(상태별 치우침). 마지막 기준일의 (a, b)(실시간 예측용)."""
    res = {}
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])
    r = lambda x: None if not np.isfinite(x) else round(float(x), 4)  # noqa: E731
    A, B = out.get("A15"), out.get("B15")
    for hi, h in enumerate(HORIZONS):
        for e in RECAL_EVENTS:
            fp = out["FP"][:, :, hi, e].astype(float)
            y = truth[:, hi, e]
            base = np.isfinite(y) & np.isfinite(fp[:, I_V15]) & np.isfinite(fp[:, I_V10]) & (P["END"][:, hi] <= np.datetime64(judged_end))
            rows = {}
            for nm, lo, hi_ in eras:
                s = base & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))
                if not s.any():
                    continue
                med = np.median(fp[s, I_V10])
                lo_h, hi_h = s & (fp[:, I_V10] <= med), s & (fp[:, I_V10] > med)
                half = lambda m: {"rate": r(y[m].mean()), "V10": r(fp[m, I_V10].mean()), "V15": r(fp[m, I_V15].mean())} if m.any() else None  # noqa: E731
                rows[nm] = {"rate": r(y[s].mean()), "V6": r(fp[s, I_V6].mean()), "V10": r(fp[s, I_V10].mean()), "V14": r(fp[s, I_V14].mean()),
                            "V15": r(fp[s, I_V15].mean()), "a": None if A is None else r(A[s, hi, e].mean()),
                            "b": None if B is None else r(B[s, hi, e].mean()), "low": half(lo_h), "high": half(hi_h), "n": int(s.sum())}
            if rows:
                res[f"{h}:{EVENTS[e]}"] = {"eras": rows, "a_last": None if A is None or not len(A) else r(A[-1, hi, e]),
                                            "b_last": None if B is None or not len(B) else r(B[-1, hi, e])}
    return res


# ---------------------------------------------------------------- 3) 점수
COMPARES = (("vs_clim", I_V15, I_CLIM), ("vs_v1", I_V15, I_ENS1), ("vs_v10", I_V15, I_V10), ("vs_v6", I_V15, I_V6), ("vs_v5", I_V15, I_V5),
            ("v10_vs_v1", I_V10, I_ENS1), ("v10_vs_v6", I_V10, I_V6), ("v14_vs_v10", I_V14, I_V10),
            ("v6_vs_v1", I_V6, I_ENS1), ("v5_vs_v1", I_V5, I_ENS1), ("v3_vs_v1", I_V3, I_ENS1), ("v1_vs_clim", I_ENS1, I_CLIM),
            ("v6_vs_clim", I_V6, I_CLIM))


def score_layer15(P: dict, out: dict, eras: list, judged_end: str, alpha_family: float) -> dict:
    """칸(기간 × 종류)마다: V15 대 CLIM(표시 등급)·대 ENS1(판정)·대 V10·V6·V5, V10·V6·V5·V3 대 ENS1(같은 실행 재현), V14 대 V10, 모형별 기량."""
    cells = {}
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    for hi, h in enumerate(HORIZONS):
        for k, kind in enumerate(KINDS):
            L = L2.cell_loss(out, hi, k)
            if not np.isfinite(L[:, I_V15]).any():
                continue
            c = {nm: L2.compare(P, L, m, b, hi, eras, judged_end, alpha_family) for nm, m, b in COMPARES}
            ok = np.isfinite(L).all(axis=1) & (P["END"][:, hi] <= np.datetime64(judged_end)) & (P["date"] >= first) & (P["date"] <= last)
            by = pd.DataFrame(L[ok]).groupby(P["date"][ok]).mean().mean() if ok.any() else None
            c["expert_skill"] = {} if by is None else {MODELS15[e]: V._skill(by[0], by[e]) for e in range(1, M15)}
            cells[f"{h}:{kind}"] = c
    return cells


# ---------------------------------------------------------------- 4) 실시간 예측
def v15_live(q6: np.ndarray, p6: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """자산 하나의 6판 분위수 [기간, 분위수]·확률 [기간, 사건], 층의 마지막 (a, b) [기간, 사건](calib_stats15 의 a_last·b_last, 시장 층은 0·1) → V15 확률 [기간, 사건]."""
    _, p10 = L10.v10_live(np.asarray(q6, float), np.asarray(p6, float))
    p15 = p10.copy()
    a, b = np.asarray(a, float), np.asarray(b, float)
    for e in RECAL_EVENTS:
        p15[:, e] = recal(p10[:, e], a[:, e], b[:, e])
    return p15
