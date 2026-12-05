"""frontier-riskeq-v1 — 위험을 고정하고 비교하면 프런티어가 움직이나 (사전 등록 2026-12-06).

지금까지의 모든 레버리지 비교는 '비중을 고정하고 시장과 견주기'였다. 그래서 통과한 후보(L20A)는
세후 +0.4~1.5%p 를 내면서 낙폭이 7~9%p 깊었고, '싼 위험을 찾았나'와 '그냥 베타를 샀나'가 섞였다.
여기서는 **현금/단기채를 섞어 계좌 최대낙폭 중앙값을 시장과 같게 맞춘 뒤** 세후 수익을 비교한다.

다이얼(위험 자산 비중 x, 나머지는 현금)은 **수익을 보지 않고 낙폭 하나로만** 고른다 — 성과로 고르는 것이 아니다.
팔 5개 = 고정 다리 20·50·100%(레버리지 양 3점: 프런티어가 직선인가) · 200일선 다리(L20F) · 급락 달 몰아넣기(DDL).
새 가격 신호는 한 줄도 없다(모든 규칙·모수는 기존 후보에서 그대로 가져왔다). 새 것은 **비교축**이다.

판정 문턱·비교 대상·구간은 아래 상수와 SPEC.md 에 결과를 보기 전에 고정했다.
"""

from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


def _find_root(start: Path) -> Path:
    for p in [start, *start.parents]:
        if (p / "core" / "tax_fx.py").exists() and (p / "research" / "jobs").is_dir():
            return p
    raise RuntimeError("저장소 루트를 찾지 못했다")


PROJECT_ROOT = _find_root(Path(__file__).resolve())
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _load(name: str, rel: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


L = _load("dca_lab", "research/jobs/dca-dip-deploy-v1/lab.py")  # 공용 실험실(Runner·부트스트랩·세금 상수)
from core import research_power as rp  # noqa: E402

# =================================================================================================
# 사전 등록 상수 (결과를 보기 전에 고정 — 이후 바꾸지 않는다)
# =================================================================================================
RULES_VERSION = "frontier-riskeq-v1/2026-12-06"

# 계좌·돈 (목표 문서 시나리오 B)
LUMP_KRW, MONTHLY_KRW = 10_000_000.0, 150_000.0
BUY_COST = L.FEE + L.FX_SPREAD                    # 0.1% 수수료 + 0.05% 환전
SELL_COST = L.FEE + L.FX_SPREAD
CGT, ALLOWANCE, INT_TAX = L.CGT, L.ALLOWANCE, L.INTEREST_TAX   # 22% · 연 250만 원 · 이자 15.4%

# 다리·필터 (모두 기존 후보에서 그대로 — 새로 고른 모수가 없다)
MULT, FIN_SPREAD, LEG_FEE, SWITCH_BPS = 2.0, 0.010, 0.009, 10.0
MA_DAYS, BAND_HI, BAND_LO = 200, 1.02, 0.98        # l15f-robust-v1 의 band200
DDL_DEPTH, DDL_HIGH_MONTHS = 0.20, 12              # sleeve-mechanism-v1 의 DDL

# 구간·가상 역사
HORIZON_MONTHS, WARM_MONTHS = 360, 12              # 30년 = '끝없음' 대리 + 12달 준비(200일선·252일 고점)
DAYS_PER_MONTH, BLOCK_DAYS = 21, 63
N_PATHS, SEED = 2000, 20261206
ERAS = {"selection": ("1927-07-01", "1966-12-31"), "confirmation": ("1967-01-01", "2007-12-31")}
REPORT_ERAS = {"post2008": ("2008-01-01", "2100-01-01")}   # 이미 여러 연구가 본 구간 — 보고만

# 다이얼(위험 자산 비중). 낙폭만으로 고른다. 동점이면 작은 x(보수적).
XGRID = tuple(round(0.20 + 0.02 * i, 2) for i in range(41))   # 0.20 ~ 1.00

# 판정 문턱
MDD_MATCH_MAX = 0.02      # ① |계좌 낙폭 중앙값 − 시장 낙폭 중앙값| ≤ 2%p (위험이 실제로 맞았나)
MED_MIN = 0.003           # ② 세후 IRR 차이 중앙값 ≥ +0.3%p
WIN_MIN = 0.60            # ③ 시장보다 많이 남은 경로 ≥ 60%
P10_MIN = -0.015          # ④ 10분위 ≥ −1.5%p

ARMS = ["Q_L20", "Q_L50", "Q_PURE", "Q_FILT", "Q_DDL"]
REPORT_ONLY = ["R_L20_RAW"]
CFG: dict[str, dict[str, Any]] = {
    "MKT":       {"leg_w": 0.0, "filt": False, "ddl": False, "fixed_x": 1.0},
    "R_L20_RAW": {"leg_w": 0.20, "filt": False, "ddl": False, "fixed_x": 1.0},
    "Q_L20":     {"leg_w": 0.20, "filt": False, "ddl": False, "fixed_x": None},
    "Q_L50":     {"leg_w": 0.50, "filt": False, "ddl": False, "fixed_x": None},
    "Q_PURE":    {"leg_w": 1.00, "filt": False, "ddl": False, "fixed_x": None},
    "Q_FILT":    {"leg_w": 0.20, "filt": True, "ddl": False, "fixed_x": None},
    "Q_DDL":     {"leg_w": None, "filt": False, "ddl": True, "fixed_x": None},
}
ARM_NOTE = {
    "Q_L20": "시장 80 + 2배 다리 20 (현재 프런티어 후보 L20A) + 현금",
    "Q_L50": "시장 50 + 2배 다리 50 + 현금",
    "Q_PURE": "2배 다리 100 + 현금 (H-057 문장 그대로: 레버리지 자산을 현금으로 낮추기)",
    "Q_FILT": "시장 80 + 2배 다리 20(200일선 ±2% 띠) + 현금",
    "Q_DDL": "시장 + 급락(252일 고점 −20%) 달의 돈만 2배로(팔지 않음) + 현금",
    "R_L20_RAW": "현금 없이 x=1 고정 (보고만 — frontier-lev-rebal-v1 A4_ALLOW 와 같은 설정, 배관 점검)",
    "MKT": "시장 그냥 보유 (기준)",
}


# =================================================================================================
# 가상 역사 / 실제 역사 월 성장배수
# =================================================================================================

def leg_daily(mkt: np.ndarray, rf: np.ndarray) -> np.ndarray:
    """일일 리셋 2배 상품의 일 수익(필터 없음) — lev-base-v1·frontier-lev-rebal-v1 과 같은 식."""
    return MULT * mkt - (MULT - 1.0) * (rf + FIN_SPREAD / 252) - LEG_FEE / 252


def era_arrays(data: dict, lo: str, hi: str) -> tuple[np.ndarray, np.ndarray]:
    mkt, rf = data["mkt"], data["rf"].reindex(data["mkt"].index).fillna(0.0)
    m = (mkt.index >= pd.Timestamp(lo)) & (mkt.index <= pd.Timestamp(hi)) & mkt.notna().to_numpy()
    return mkt[m].to_numpy(dtype=float), rf[m].to_numpy(dtype=float)


def path_factors(mkt: np.ndarray, rf: np.ndarray, months: int, n_paths: int, seed: int,
                 block: int, chunk: int = 200) -> dict[str, np.ndarray]:
    """원형 블록 부트스트랩 가상 역사 → 월 성장배수(경로, 달)와 급락 깃발.

    앞 WARM_MONTHS 달은 200일선·252일 고점 준비용으로만 쓰고 계좌에서는 버린다.
    """
    tot_m = WARM_MONTHS + months
    d_need = tot_m * DAYS_PER_MONTH
    rows = L.block_paths(len(mkt), d_need, block, n_paths, seed).astype(np.int32)
    out = {k: np.empty((n_paths, tot_m)) for k in ("mkt", "leg", "legf", "cash")}
    flag = np.zeros((n_paths, tot_m), dtype=bool)
    shp3 = (-1, tot_m, DAYS_PER_MONTH)

    for i in range(0, n_paths, chunk):
        r = rows[i:i + chunk]
        n = r.shape[0]
        rm, rrf = mkt[r], rf[r]
        rl = leg_daily(rm, rrf)
        lvl = np.cumprod(1.0 + rm, axis=1)

        # 200일 이동평균(누적합) → 달 첫 거래일 전날 종가로 상태 갱신(끈적임: ±2% 띠)
        cs = np.concatenate([np.zeros((n, 1)), np.cumsum(lvl, axis=1)], axis=1)
        ma = np.full_like(lvl, np.nan)
        ma[:, MA_DAYS - 1:] = (cs[:, MA_DAYS:] - cs[:, :-MA_DAYS]) / MA_DAYS
        state = np.zeros((n, tot_m), dtype=bool)
        st = np.zeros(n, dtype=bool)
        for t in range(tot_m):
            d = t * DAYS_PER_MONTH - 1
            if d >= MA_DAYS:
                c, s = lvl[:, d], ma[:, d]
                ok = np.isfinite(s)
                st = np.where(ok & (c > BAND_HI * s), True, np.where(ok & (c < BAND_LO * s), False, st))
            state[:, t] = st
        st_day = np.repeat(state, DAYS_PER_MONTH, axis=1)
        rlf = np.where(st_day, rl, rrf)
        chg = np.zeros(st_day.shape, dtype=bool)
        chg[:, DAYS_PER_MONTH::DAYS_PER_MONTH] = state[:, 1:] != state[:, :-1]
        rlf = np.where(chg, (1.0 + rlf) * (1.0 - 2 * SWITCH_BPS / 1e4) - 1.0, rlf)

        out["mkt"][i:i + n] = (1.0 + rm).reshape(shp3).prod(axis=2)
        out["leg"][i:i + n] = (1.0 + rl).reshape(shp3).prod(axis=2)
        out["legf"][i:i + n] = (1.0 + rlf).reshape(shp3).prod(axis=2)
        out["cash"][i:i + n] = (1.0 + rrf * (1.0 - INT_TAX)).reshape(shp3).prod(axis=2)

        # 급락 깃발: 달 첫 거래일 전날 종가 < (1−20%) × 직전 12달 월중 최고(모두 과거 정보)
        mh = lvl.reshape(shp3).max(axis=2)
        prev_close = np.concatenate([lvl[:, :1], lvl[:, DAYS_PER_MONTH - 1::DAYS_PER_MONTH][:, :tot_m - 1]], axis=1)
        for t in range(DDL_HIGH_MONTHS, tot_m):
            hi = mh[:, t - DDL_HIGH_MONTHS:t].max(axis=1)
            flag[i:i + n, t] = prev_close[:, t] < (1.0 - DDL_DEPTH) * hi

    f = {k: v[:, WARM_MONTHS:] for k, v in out.items()}
    f["flag"] = flag[:, WARM_MONTHS:]
    return f


def real_factors(data: dict) -> tuple[dict[str, np.ndarray], np.ndarray, pd.PeriodIndex]:
    """실제 역사(달력 월) 성장배수 — 보고용."""
    mkt = data["mkt"].dropna()
    rf = data["rf"].reindex(mkt.index).fillna(0.0)
    lvl = (1.0 + mkt).cumprod()
    leg = pd.Series(leg_daily(mkt.to_numpy(dtype=float), rf.to_numpy(dtype=float)), index=mkt.index)
    legf = L.leg_returns(mkt, rf, mult=MULT, fin_spread=FIN_SPREAD, fee=LEG_FEE,
                         mode="band200", cost_bps=SWITCH_BPS)
    per = mkt.index.to_period("M")
    f = {"mkt": (1.0 + mkt).groupby(per).prod().to_numpy(dtype=float),
         "leg": (1.0 + leg).groupby(per).prod().to_numpy(dtype=float),
         "legf": (1.0 + legf).groupby(per).prod().to_numpy(dtype=float),
         "cash": (1.0 + rf * (1.0 - INT_TAX)).groupby(per).prod().to_numpy(dtype=float)}
    idx = (1.0 + mkt).groupby(per).prod().index
    prev = lvl.groupby(per).last().shift(1)
    roll = lvl.groupby(per).max().shift(1).rolling(DDL_HIGH_MONTHS, min_periods=DDL_HIGH_MONTHS).max()
    flag = (prev < (1.0 - DDL_DEPTH) * roll).fillna(False).to_numpy(dtype=bool)
    f = {k: v[None, :] for k, v in f.items()}
    f["flag"] = flag[None, :]
    return f, np.array([p.month - 1 for p in idx]), idx


# =================================================================================================
# 계좌 (시장·2배 다리·현금 세 묶음, 이동평균 취득원가, 12월 공제 한도 되돌림)
# =================================================================================================

def _sell(V, B, gross, year_gain):
    """자산에서 평가액 gross 만큼 판다 → (V, B, 현금, 실현이익, 낸 세금). 취득원가는 이동평균."""
    gross = np.clip(gross, 0.0, V)
    frac = np.where(V > 0, gross / np.where(V > 0, V, 1.0), 0.0)
    basis_out = frac * B
    gain = gross - basis_out
    before = CGT * np.maximum(0.0, year_gain - ALLOWANCE)
    after = CGT * np.maximum(0.0, year_gain + gain - ALLOWANCE)
    tax = after - before
    return V - gross, B - basis_out, gross * (1.0 - SELL_COST) - tax, gain, tax


def _buy(V, B, cash):
    return V + cash * (1.0 - BUY_COST), B + cash


def _allowance_gross(V, B, year_gain):
    """그해 남은 공제(250만 원) 안에서 실현이익이 딱 차도록 팔 수 있는 평가액. 이익이 없으면 0(손실 확정은 하지 않는다)."""
    rate = np.where(V > 0, 1.0 - B / np.where(V > 0, V, 1.0), 0.0)
    room = np.maximum(0.0, ALLOWANCE - year_gain)
    return np.where(rate > 1e-9, room / np.where(rate > 1e-9, rate, 1.0), 0.0)


def simulate(f: dict[str, np.ndarray], cfg: dict[str, Any], x: float, cal: np.ndarray,
             want_twr: bool = False) -> dict[str, Any]:
    """위험 자산 비중 x(나머지 현금)의 팔지 않는 적립 계좌. 되돌림은 적립금 방향 + 12월 공제 한도(세금 0)."""
    fm = f["mkt"]
    fl = f["legf"] if cfg["filt"] else f["leg"]
    fc, flag = f["cash"], f["flag"]
    leg_w, ddl = cfg["leg_w"], cfg["ddl"]
    P, M = fm.shape

    Vm = np.zeros(P); Bm = np.zeros(P); Vl = np.zeros(P); Bl = np.zeros(P); Vc = np.zeros(P)
    year_gain = np.zeros(P); tax_paid = np.zeros(P); n_sell = np.zeros(P)
    vals = np.zeros((P, M + 1)); expo = np.zeros((P, M))
    twr = np.zeros((P, M)) if want_twr else None

    for t in range(M):
        if cal[t] == 0:
            year_gain = np.zeros(P)
        new = np.full(P, MONTHLY_KRW + (LUMP_KRW if t == 0 else 0.0))
        base = Vm + Vl + Vc + new

        # (1) 적립금을 모자란 쪽부터 — 현금 목표를 먼저 채우고 남은 돈을 위험 자산에
        to_cash = np.clip((1.0 - x) * base - Vc, 0.0, new)
        risky = new - to_cash
        if ddl:
            to_leg = np.where(flag[:, t], risky, 0.0)
        else:
            to_leg = np.clip(x * leg_w * base - Vl, 0.0, risky)
        to_mkt = risky - to_leg
        Vc = Vc + to_cash * (1.0 - BUY_COST)
        Vl, Bl = _buy(Vl, Bl, to_leg)
        Vm, Bm = _buy(Vm, Bm, to_mkt)

        # (2) 12월 되돌림 — 공제 한도 안에서만 팔고(세금 0), 현금 쪽 이동은 세금이 없다
        if t > 0 and cal[t] == 11:
            tot = Vm + Vl + Vc
            need = np.maximum((1.0 - x) * tot - Vc, 0.0)        # 현금이 모자라면 위험 쪽을 깎는다
            # 고정 엔진은 다리 먼저(위험이 큰 쪽), DDL 은 시장 먼저(급락 때 산 다리를 지킨다)
            order = [("mkt", Vm, Bm), ("leg", Vl, Bl)] if ddl else [("leg", Vl, Bl), ("mkt", Vm, Bm)]
            for which, V, B in order:
                g = np.minimum(np.minimum(need, _allowance_gross(V, B, year_gain)), V)
                V, B, cashp, gain, tax = _sell(V, B, g, year_gain)
                year_gain = year_gain + gain; tax_paid = tax_paid + tax; n_sell += (g > 0)
                Vc = Vc + cashp
                need = np.maximum(need - cashp, 0.0)
                if which == "leg":
                    Vl, Bl = V, B
                else:
                    Vm, Bm = V, B
            tot = Vm + Vl + Vc
            exc = np.maximum(Vc - (1.0 - x) * tot, 0.0)          # 현금이 넘치면 위험 쪽으로(세금 0)
            Vc = Vc - exc
            cashp = exc * (1.0 - SELL_COST)
            add_leg = np.zeros(P) if ddl else np.clip(x * leg_w * tot - Vl, 0.0, cashp)
            Vl, Bl = _buy(Vl, Bl, add_leg)
            Vm, Bm = _buy(Vm, Bm, cashp - add_leg)
            if not ddl and leg_w < 1.0:                          # 다리가 목표를 넘으면 공제 한도 안에서 깎는다
                tot = Vm + Vl + Vc
                over = np.maximum(Vl - x * leg_w * tot, 0.0)
                g = np.minimum(np.minimum(over, _allowance_gross(Vl, Bl, year_gain)), Vl)
                Vl, Bl, cashp, gain, tax = _sell(Vl, Bl, g, year_gain)
                year_gain = year_gain + gain; tax_paid = tax_paid + tax; n_sell += (g > 0)
                Vm, Bm = _buy(Vm, Bm, cashp)

        tot = Vm + Vl + Vc
        expo[:, t] = np.where(tot > 0, (Vm + MULT * Vl) / np.where(tot > 0, tot, 1.0), 1.0)
        Vm = Vm * fm[:, t]; Vl = Vl * fl[:, t]; Vc = Vc * fc[:, t]
        vals[:, t + 1] = Vm + Vl + Vc
        if want_twr:
            twr[:, t] = np.where(tot > 0, vals[:, t + 1] / np.where(tot > 0, tot, 1.0) - 1.0, 0.0)

    gross = Vm + Vl + Vc
    unreal = (Vm - Bm) + (Vl - Bl)
    tax_fin = (CGT * np.maximum(0.0, year_gain + unreal - ALLOWANCE)
               - CGT * np.maximum(0.0, year_gain - ALLOWANCE))
    terminal = gross * (1.0 - SELL_COST) - tax_fin
    vals[:, 0] = LUMP_KRW + MONTHLY_KRW
    peak = np.maximum.accumulate(vals, axis=1)
    mdd = np.min(vals / np.where(peak > 0, peak, 1.0) - 1.0, axis=1)
    out = {"terminal": terminal, "irr": irr_vec(terminal, M), "mdd": mdd,
           "w_leg_end": np.where(gross > 0, Vl / np.where(gross > 0, gross, 1.0), 0.0),
           "w_cash_end": np.where(gross > 0, Vc / np.where(gross > 0, gross, 1.0), 0.0),
           "tax": tax_paid + tax_fin, "n_sell": n_sell, "exposure": expo.mean(axis=1)}
    if want_twr:
        out["twr"] = twr
    return out


def irr_vec(terminal: np.ndarray, months: int) -> np.ndarray:
    """월 적립 흐름의 연 IRR(이분법, 경로별). 흐름: 0달 목돈+적립, 1~M-1달 적립, M달 청산액."""
    n = months - 1
    lo = np.full(terminal.shape, -0.9); hi = np.full(terminal.shape, 1.0)

    def npv(i):
        i = np.where(np.abs(i) < 1e-12, 1e-12, i)
        ann = (1.0 - (1.0 + i) ** (-n)) / i
        return -(LUMP_KRW + MONTHLY_KRW) - MONTHLY_KRW * ann + terminal * (1.0 + i) ** (-months)

    for _ in range(90):
        mid = 0.5 * (lo + hi)
        pos = npv(mid) > 0          # npv 는 i 에 대해 감소 → 양수면 참 IRR 이 더 높다
        lo = np.where(pos, mid, lo); hi = np.where(pos, hi, mid)
    r = 0.5 * (lo + hi)
    out = (1.0 + r) ** 12 - 1.0
    return np.where(np.isfinite(out) & (terminal > 0), out, np.nan)


# =================================================================================================
# 다이얼 보정(낙폭만 본다)·판정
# =================================================================================================

def pick_dial(f: dict, cfg: dict, cal: np.ndarray, target_mdd: float, run) -> dict[str, Any]:
    """격자에서 |계좌 낙폭 중앙값 − 시장 낙폭 중앙값| 이 가장 작은 x. 동점이면 작은 x. 수익은 보지 않는다."""
    rows = []
    for x in XGRID:
        run.check_time()
        r = simulate(f, cfg, x, cal)
        rows.append({"x": float(x), "median_mdd": float(np.median(r["mdd"]))})
    best = min(rows, key=lambda d: (round(abs(d["median_mdd"] - target_mdd), 6), d["x"]))
    return {"x": best["x"], "median_mdd": best["median_mdd"],
            "gap": best["median_mdd"] - target_mdd, "grid": rows}


def compare(arm: dict, base: dict) -> list[dict]:
    return [{"diff_irr": float(a - b), "win": bool(p > q)}
            for a, b, p, q in zip(arm["irr"], base["irr"], arm["terminal"], base["terminal"])]


def judge(r: dict, mkt: dict) -> dict[str, Any]:
    k = L.kpi_pairs_verdict(compare(r, mkt), WIN_MIN, MED_MIN, P10_MIN)
    gap = float(np.median(r["mdd"])) - float(np.median(mkt["mdd"]))
    k["mdd_gap"] = gap
    k["checks"] = {"risk_matched": bool(abs(gap) <= MDD_MATCH_MAX), **k["checks"]}
    k["pass"] = bool(all(k["checks"].values()))
    return k


def arm_block(r: dict, mkt: dict, x: float) -> dict[str, Any]:
    return {"x": float(x), "vs_market": judge(r, mkt),
            "median_irr": float(np.nanmedian(r["irr"])), "median_mdd": float(np.median(r["mdd"])),
            "median_exposure": float(np.median(r["exposure"])),
            "median_w_leg_end": float(np.median(r["w_leg_end"])),
            "median_w_cash_end": float(np.median(r["w_cash_end"])),
            "median_tax_krw": float(np.median(r["tax"])), "median_n_sell": float(np.median(r["n_sell"])),
            "median_terminal_krw": float(np.median(r["terminal"]))}


# =================================================================================================
# 본문
# =================================================================================================

def body(run):
    smoke = run.smoke
    months = 60 if smoke else HORIZON_MONTHS
    n_paths = 60 if smoke else N_PATHS
    block = 21 if smoke else BLOCK_DAYS

    data = run.stage("data", lambda: (L.load_long_synthetic() if smoke else L.load_long_real()))
    source = data["source"]
    cal = np.arange(months) % 12          # 가상 역사: 첫 달을 1월로 본다

    def do_era(lo: str, hi: str, seed_add: int, frozen: dict | None):
        mkt_r, rf_r = era_arrays(data, lo, hi)
        if len(mkt_r) < block * 4:
            return {"n_days": int(len(mkt_r)), "skipped": True}
        f = path_factors(mkt_r, rf_r, months, n_paths, SEED + seed_add, block)
        base = simulate(f, CFG["MKT"], 1.0, cal, want_twr=True)
        target = float(np.median(base["mdd"]))
        blk: dict[str, Any] = {"n_days": int(len(mkt_r)), "n_paths": int(n_paths), "months": int(months),
                               "MKT": {"median_irr": float(np.nanmedian(base["irr"])), "median_mdd": target,
                                       "median_terminal_krw": float(np.median(base["terminal"])),
                                       "median_tax_krw": float(np.median(base["tax"]))},
                               "dial": {}, "arms": {}, "frozen": {}, "ir": {}}
        for arm in [*ARMS, *REPORT_ONLY]:
            run.check_time()
            cfg = CFG[arm]
            if cfg["fixed_x"] is not None:
                d = {"x": float(cfg["fixed_x"]), "median_mdd": None, "gap": None, "grid": []}
            else:
                d = pick_dial(f, cfg, cal, target, run)
            blk["dial"][arm] = {k: v for k, v in d.items() if k != "grid"}
            blk["dial"][arm]["grid"] = d["grid"][::5]     # 보고용으로 5칸마다
            r = simulate(f, cfg, d["x"], cal, want_twr=True)
            blk["arms"][arm] = arm_block(r, base, d["x"])
            act = (r["twr"] - base["twr"]).ravel()
            sd = float(np.std(act))
            blk["ir"][arm] = float(np.mean(act) / sd * math.sqrt(12)) if sd > 0 else None
            step = max(1, act.size // 2000)        # 여러 경로에 걸쳐 띄어 뽑는다(무효 실행 가드용)
            blk["arms"][arm]["active_sample"] = [float(v) for v in act[::step][:2000]]
            if frozen is not None and arm in frozen and cfg["fixed_x"] is None:
                xf = float(frozen[arm])
                rf2 = simulate(f, cfg, xf, cal)
                blk["frozen"][arm] = arm_block(rf2, base, xf)
        return blk

    eras: dict[str, Any] = {}
    sel = run.stage("era_selection", lambda: do_era(*ERAS["selection"], 101, None))
    eras["selection"] = sel
    frozen = {a: sel["dial"][a]["x"] for a in ARMS} if not sel.get("skipped") else None
    eras["confirmation"] = run.stage("era_confirmation",
                                     lambda: do_era(*ERAS["confirmation"], 202, frozen))
    for i, (name, (lo, hi)) in enumerate(REPORT_ERAS.items()):
        eras[name] = run.stage(f"era_{name}", lambda lo=lo, hi=hi, i=i: do_era(lo, hi, 303 + i, frozen))

    # 실제 역사(겹치지 않는 30년 구간) — 보고만, 다이얼은 선택 시대에서 얼린 값
    def do_real():
        f, cm, idx = real_factors(data)
        rows = []
        for s in range(0, f["mkt"].shape[1] - months + 1, months):
            sl = slice(s, s + months)
            g = {k: v[:, sl] for k, v in f.items()}
            base = simulate(g, CFG["MKT"], 1.0, cm[sl])
            row = {"start": str(idx[s]), "end": str(idx[s + months - 1]),
                   "MKT": {"irr": float(base["irr"][0]), "mdd": float(base["mdd"][0])}}
            for arm in [*ARMS, *REPORT_ONLY]:
                x = CFG[arm]["fixed_x"] if CFG[arm]["fixed_x"] is not None else (frozen or {}).get(arm, 1.0)
                r = simulate(g, CFG[arm], float(x), cm[sl])
                row[arm] = {"x": float(x), "irr": float(r["irr"][0]), "mdd": float(r["mdd"][0]),
                            "exposure": float(r["exposure"][0]), "tax": float(r["tax"][0])}
            rows.append(row)
            if len(rows) >= (2 if smoke else 99):
                break
        return {"windows": rows}

    real = run.stage("real", do_real)

    # 판정 — 두 시대(selection·confirmation) 모두 통과해야 한다
    power = rp.power_report(months / 12.0, len(ARMS))
    verdicts: dict[str, str] = {}
    for arm in ARMS:
        act = eras["confirmation"].get("arms", {}).get(arm, {}).get("active_sample", [])
        noop = rp.noop_guard(act)
        if noop is not None:
            verdicts[arm] = "NOT_EVALUABLE"
            continue
        ok = [eras[e].get("arms", {}).get(arm, {}).get("vs_market", {}).get("pass") for e in ERAS]
        # 격자 끝(x=1, 현금 0)에서도 시장 위험에 못 미치면 '위험 예산을 다 쓸 수 없음' — 같은 위험에서 졌다는 뜻이 아니다
        edge = all((eras[e].get("dial", {}).get(arm, {}).get("x") == XGRID[-1])
                   and ((eras[e].get("dial", {}).get(arm, {}).get("gap") or 0.0) > MDD_MATCH_MAX)
                   for e in ERAS)
        if all(bool(v) for v in ok):
            verdicts[arm] = "RISK_EQUAL_WINS"
        elif edge:
            verdicts[arm] = "RISK_BUDGET_UNSPENT"
        else:
            verdicts[arm] = rp.classify_fail(eras["confirmation"].get("ir", {}).get(arm), power)
    verdicts["passed"] = f"{sum(1 for a in ARMS if verdicts.get(a) == 'RISK_EQUAL_WINS')}/{len(ARMS)}"
    verdicts["dials"] = " · ".join(
        f"{a} x={eras['selection'].get('dial', {}).get(a, {}).get('x')}→{eras['confirmation'].get('dial', {}).get(a, {}).get('x')}"
        for a in ARMS)
    verdicts["frontier_line"] = " · ".join(
        f"{a} {L.pct(eras['confirmation'].get('arms', {}).get(a, {}).get('vs_market', {}).get('median_diff_irr'), True, 2)}"
        for a in ARMS)

    result = {"id": "frontier-riskeq-v1", "rules_version": RULES_VERSION, "smoke": smoke, "source": source,
              "scenario": {"lump_krw": LUMP_KRW, "monthly_krw": MONTHLY_KRW, "months": months,
                           "n_paths": n_paths, "block_days": block, "x_grid": [XGRID[0], XGRID[-1], 0.02]},
              "thresholds": {"mdd_match_max": MDD_MATCH_MAX, "median_irr_min": MED_MIN,
                             "win_min": WIN_MIN, "p10_irr_min": P10_MIN},
              "power": power, "eras": L.rnd({k: {kk: vv for kk, vv in v.items()} for k, v in eras.items()}),
              "real_history": L.rnd(real["windows"]), "verdicts": verdicts}
    for e in result["eras"].values():
        for a in e.get("arms", {}).values():
            a.pop("active_sample", None)
    return result, report(result)


def _num(x) -> float:
    """보고용: None·비유한 → NaN(표에 '—' 대신 'nan' 이 찍히는 것을 막기 위해 포맷 쪽에서만 쓴다)."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return float("nan")
    return v if math.isfinite(v) else float("nan")


def report(r: dict) -> str:
    sc = r["scenario"]
    lines = [f"# 위험을 고정하고 비교하면 프런티어가 움직이나 (frontier-riskeq-v1/{RULES_VERSION.split('/')[-1]})", "",
             "지금까지의 모든 레버리지 비교는 '비중 고정 → 낙폭이 7~9%p 더 깊음'이라 **알파와 베타가 섞여** 있었다.",
             "여기서는 현금/단기채를 섞어 **계좌 최대낙폭 중앙값을 시장과 같게 맞춘 뒤** 세후 수익을 비교한다.",
             f"다이얼(위험 자산 비중 x)은 **수익을 보지 않고 낙폭 하나로만** 고른다. {sc['months'] // 12}년 가상 역사 {sc['n_paths']}개 × 두 시대.", "",
             "**판정:** " + " · ".join(f"{a} **{r['verdicts'].get(a)}**" for a in ARMS), "",
             f"- 고른 다이얼(선택→확인): {r['verdicts'].get('dials')}",
             f"- 확인 시대 세후 IRR 차이 중앙값(대 시장, 같은 위험): {r['verdicts'].get('frontier_line')}", "",
             "통과는 '전진 원장 후보'일 뿐 엔진 채택이 아니다. 엔진은 바뀌지 않는다.", "",
             "## 규칙 (결과를 보기 전에 고정)", "",
             f"- 계좌: 처음 {sc['lump_krw']:,.0f} 원 + 매달 {sc['monthly_krw']:,.0f} 원, 매수·매도마다 0.15%(수수료 0.1% + 환전 0.05%).",
             "  취득원가는 이동평균, 양도세 22% × max(0, 그해 실현이익 − 250만 원)을 판 즉시 차감. 현금 묶음은 RF 에 이자세 15.4% 를 뗀 것(양도세 없음).",
             "- 되돌림: 적립금을 모자란 쪽부터 + 매년 12월 **공제 한도 안에서만** 팔기(세금 0, frontier-lev-rebal-v1 의 A4_ALLOW 와 같은 정책).",
             "- 팔(판정 5개): " + " · ".join(f"**{a}**={ARM_NOTE[a]}" for a in ARMS),
             "- 보고만: " + " · ".join(f"{a}={ARM_NOTE[a]}" for a in REPORT_ONLY) + " · 기준 MKT=시장 그냥 보유.",
             f"- 다이얼: x ∈ {{{XGRID[0]:.2f}, {XGRID[1]:.2f}, …, {XGRID[-1]:.2f}}} 에서 |계좌 낙폭 중앙값 − 시장 낙폭 중앙값| 이 가장 작은 값."
             " 동점이면 작은 x. **수익을 보지 않는다**(성과로 고르는 것이 아니다). 시대마다 그 시대 시장 위험에 맞춘다(정규화)."
             " 선택 시대 값을 얼려 확인 시대에 쓴 판도 함께 보고한다.",
             f"- 통과(RISK_EQUAL_WINS) ⇔ **두 시대 모두** ① |낙폭 중앙값 차이| ≤ {MDD_MATCH_MAX * 100:.0f}%p(위험이 실제로 맞았나)"
             f" ② 세후 IRR 차이 중앙값 ≥ {MED_MIN * 100:+.1f}%p ③ 시장보다 많이 남은 경로 ≥ {WIN_MIN:.0%} ④ 10분위 ≥ {P10_MIN * 100:+.1f}%p. 2008+ 는 보고만.",
             "- 격자 끝(x=1.00, 현금 0)에서도 시장 위험에 2%p 넘게 못 미치면 **RISK_BUDGET_UNSPENT**(같은 위험에서 졌다는 뜻이 아니라, 그 메커니즘으로는 시장만큼 위험을 질 수 없다는 뜻).",
             "- 새 가격 신호가 없다(200일선 ±2% 띠·급락 −20%·252일 고점·비중 20% 는 모두 기존 후보에서 그대로). 새 것은 **비교축**이다.",
             "- 무효 실행 가드(noop_guard)는 주장하는 효과와 같은 단위인 **계좌 월 수익 차이**로 쓴다(frontier-tax-allowance-v1 의 교훈).", "",
             "- " + rp.power_line(r["power"]), "",
             f"자료: {r['source']}", ""]

    for name in [*ERAS, *REPORT_ERAS]:
        b = r["eras"].get(name, {})
        if not b or b.get("skipped"):
            lines += [f"## {name} — 자료 부족으로 건너뜀", ""]
            continue
        tag = " (보고만)" if name in REPORT_ERAS else " (**판정**)"
        m = b.get("MKT", {})
        lines += [f"## {name}{tag} — 가상 역사 {b.get('n_paths')}개, {b.get('months')}달", "",
                  f"시장 그냥 보유: 세후 IRR 중앙 {L.pct(m.get('median_irr'))} · 계좌 낙폭 중앙 {L.pct(m.get('median_mdd'), True)}"
                  f" · 낸 세금 중앙 {_num(m.get('median_tax_krw', 0)) / 1e4:,.0f}만 원", "",
                  "| 팔 | 고른 x | 계좌 낙폭 중앙 | 낙폭 차이 | 이긴 비율 | IRR 차이 중앙/10분위 | 세후 IRR 중앙 | 평균 노출 | 말기 다리/현금 | 낸 세금 중앙 | 미달 관문 |",
                  "|---|---|---|---|---|---|---|---|---|---|---|"]
        for a in [*ARMS, *REPORT_ONLY]:
            xb = b.get("arms", {}).get(a, {})
            vm = xb.get("vs_market", {})
            ck = ",".join(k for k, v in vm.get("checks", {}).items() if not v) or "모두 충족"
            lines.append(
                f"| {a} | {xb.get('x')} | {L.pct(xb.get('median_mdd'), True)} | {L.pct(vm.get('mdd_gap'), True, 2)} | "
                f"{L.pct(vm.get('share_win'))} | {L.pct(vm.get('median_diff_irr'), True, 2)} / {L.pct(vm.get('p10_diff_irr'), True, 2)} | "
                f"{L.pct(xb.get('median_irr'))} | {_num(xb.get('median_exposure')):.2f} | "
                f"{L.pct(xb.get('median_w_leg_end'))} / {L.pct(xb.get('median_w_cash_end'))} | "
                f"{_num(xb.get('median_tax_krw', 0)) / 1e4:,.0f}만 원 | {ck} |")
        lines.append("")
        if b.get("frozen"):
            lines += [f"### {name} — 선택 시대 다이얼을 얼려서 (보고만)", "",
                      "| 팔 | 얼린 x | 계좌 낙폭 중앙 | 낙폭 차이 | 이긴 비율 | IRR 차이 중앙 |", "|---|---|---|---|---|---|"]
            for a in ARMS:
                xb = b["frozen"].get(a, {})
                vm = xb.get("vs_market", {})
                lines.append(f"| {a} | {xb.get('x')} | {L.pct(xb.get('median_mdd'), True)} | {L.pct(vm.get('mdd_gap'), True, 2)} | "
                             f"{L.pct(vm.get('share_win'))} | {L.pct(vm.get('median_diff_irr'), True, 2)} |")
            lines.append("")

    sel = r["eras"].get("selection", {})
    if sel.get("dial"):
        lines += ["## 다이얼 보정 격자 (선택 시대, 5칸마다 · 낙폭만 본다)", "",
                  "| 팔 | x → 계좌 낙폭 중앙값 |", "|---|---|"]
        for a in ARMS:
            g = sel["dial"].get(a, {}).get("grid", [])
            lines.append(f"| {a} | " + ", ".join(f"{d['x']:.2f}:{L.pct(d['median_mdd'], True)}" for d in g) + " |")
        lines.append("")

    lines += ["## 실제 역사(겹치지 않는 30년 구간 · 보고만 · 다이얼은 선택 시대에서 얼림)", "",
              "| 구간 | 시장 | " + " | ".join(ARMS) + " |", "|---|---|" + "---|" * len(ARMS)]
    for w in r["real_history"]:
        lines.append(f"| {w['start']}~{w['end']} | {L.pct(w['MKT']['irr'])} / {L.pct(w['MKT']['mdd'], True)} | "
                     + " | ".join(f"{L.pct(w[a]['irr'])} / {L.pct(w[a]['mdd'], True)}" for a in ARMS) + " |")
    lines += ["", "(칸은 '세후 IRR / 계좌 낙폭')", "",
              "## 주의", "",
              "- **이 연구는 측정이고 전략이 아니다.** 다이얼은 그 시대의 시장 위험에 맞추는 정규화 장치이고, 실시간으로 알 수 있는 값이 아니다"
              "(얼린 판을 함께 보고하는 이유다).",
              "- 계좌 낙폭은 **월말 가치** 기준이라 달 안의 더 깊은 낙폭이 빠진다(모든 팔에 같게 적용).",
              "- 가상 역사는 블록을 섞은 표본이지만 원재료는 같은 미국 역사다. 다리는 **합성 2배**이고 1930년대에는 그런 상품이 없었다.",
              "- 급락 깃발은 '직전 12달 월중 최고'로 252일 고점을 근사한다(그 달 안의 고점은 쓰지 않는다 — 미래 정보 금지 쪽으로 보수적).",
              "- 현금 묶음을 '달러 단기 자산 + 이자세 15.4%' 로 근사했다. 실제 상품(단기채 ETF)은 양도세 22% 쪽일 수 있어 현금 비중이 큰 팔에 불리해질 수 있다.",
              "- 환율 1,300원 고정, 배당 원천징수·금융소득종합과세·건강보험료 미반영. 구간이 겹치지 않는 가상 경로지만 팔 5개를 동시에 본다.",
              "- 통과해도 **전진 원장 후보**일 뿐이다. 투자 조언이 아니다."]
    return "\n".join(lines)


if __name__ == "__main__":
    runner = L.Runner(RULES_VERSION)
    raise SystemExit(runner.run(body))
