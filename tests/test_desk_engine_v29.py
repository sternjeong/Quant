"""desk-engine-v29 — 업종·종목 낙폭 확률에 자산별 과거 낙폭 배율 ρ_자산(lab v29)의 성질(과거 5년·끝난 날 기준·미래 정보 없음·사전값·자르기,
REG29 는 27판 REG29 그대로, 국면 입력이 없으면(시장 층) 10판 그대로, V29 는 낙폭만 바뀜, 실시간 경로가 같은 계산), 사전 등록 상수·job.json, 판정·제안 규칙(10판과 견줌),
작은 가짜 층으로 전 경로·체크포인트 이어받기·실시간 모형, 장부.

스모크 전체 실행은 여기서 돌리지 않는다."""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
STUDY = "desk-engine-v29"


def _mod(name, rel):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


lab6 = _mod("desk_engine_lab_v6", "research/jobs/desk-engine-lab-v6/lab.py")
lab10 = _mod("desk_engine_lab_v10", "research/jobs/desk-engine-lab-v10/lab.py")
lab21 = _mod("desk_engine_lab_v21", "research/jobs/desk-engine-lab-v21/lab.py")
lab22 = _mod("desk_engine_lab_v22", "research/jobs/desk-engine-lab-v22/lab.py")
lab23 = _mod("desk_engine_lab_v23", "research/jobs/desk-engine-lab-v23/lab.py")
lab24 = _mod("desk_engine_lab_v24", "research/jobs/desk-engine-lab-v24/lab.py")
lab26 = _mod("desk_engine_lab_v26", "research/jobs/desk-engine-lab-v26/lab.py")
lab27 = _mod("desk_engine_lab_v27", "research/jobs/desk-engine-lab-v27/lab.py")
lab = _mod("desk_engine_lab_v29", "research/jobs/desk-engine-lab-v29/lab.py")
run6 = _mod("desk_engine_v6", "research/jobs/desk-engine-v6/run.py")
run21 = _mod("desk_engine_v21", "research/jobs/desk-engine-v21/run.py")
run22 = _mod("desk_engine_v22", "research/jobs/desk-engine-v22/run.py")
run23 = _mod("desk_engine_v23", "research/jobs/desk-engine-v23/run.py")
run24 = _mod("desk_engine_v24", "research/jobs/desk-engine-v24/run.py")
run26 = _mod("desk_engine_v26", "research/jobs/desk-engine-v26/run.py")
run27 = _mod("desk_engine_v27", "research/jobs/desk-engine-v27/run.py")
run = _mod("desk_engine_v29", f"research/jobs/{STUDY}/run.py")
t6 = _mod("desk_engine_v6_tests", "tests/test_desk_engine_v6.py")       # 가짜 자료 만들기(_panel·_lvix·_layers)만 빌려 쓴다


def test_constants_and_job_json():
    from core.research_jobs import validate_job

    assert run.FAMILY == run27.FAMILY == run26.FAMILY == run24.FAMILY == run23.FAMILY == run22.FAMILY == run21.FAMILY == run6.FAMILY and run.ALPHA == 0.05 / 8 and run.LABELS == run6.LABELS
    assert (run.JUDGED_END, run.DATA_END) == (run21.JUDGED_END, run21.DATA_END)
    assert (run.SWITCH_MIN_PASS, run.SWITCH_WORST, run.PREFER_WORST_VS_V6) == (run21.SWITCH_MIN_PASS, run21.SWITCH_WORST, run21.PREFER_WORST_VS_V6)
    assert (lab.BETA_WIN, lab.BETA_MIN, lab.HIST_SHORT, lab.HIST_SHORT_MIN, lab.HIST_LONG, lab.HIST_LONG_MIN) == (252, 200, 21, 15, 252, 200)
    assert (lab.NORM_WIN, lab.NORM_MIN, lab.K_LO, lab.K_HI, lab.ASOF_DAYS) == (60, 24, 0.5, 2.0, 31)
    assert (lab.IMPLIED_LO, lab.IMPLIED_HI, lab.IMPLIED_ITERS) == (1e-4, 3.0, 60) and lab.SKEW_H == 63 and lab.ANCHOR_H == 63 and lab.L24 is lab24 and lab.L26 is lab26 and lab.L27 is lab27 and (lab.RHO_YEARS, lab.RHO_PRIOR, lab.RHO_LO, lab.RHO_HI) == (5, 3.0, 0.5, 2.0)
    assert all(getattr(lab, k) == getattr(lab24, k) for k in ("BETA_WIN", "BETA_MIN", "IMPLIED_LO", "IMPLIED_HI", "IMPLIED_ITERS"))
    assert all(getattr(lab, k) == getattr(lab22, k) for k in ("BETA_WIN", "BETA_MIN", "HIST_SHORT", "HIST_LONG", "NORM_WIN", "NORM_MIN", "K_LO", "K_HI", "ASOF_DAYS"))
    assert lab.MODELS29 == lab10.MODELS10 + ("REG29", "V29") and (lab.I_V10, lab.I_REG29, lab.I_V29) == (13, 14, 15)
    data = json.loads((ROOT / "research" / "jobs" / STUDY / "job.json").read_text(encoding="utf-8"))
    job, err = validate_job(data, STUDY, ROOT)
    assert not err and job is not None and data["resumable"] is True and data["max_runs"] >= 300
    assert {"results.json", "REPORT.md", "model.json", "cells_market.json", "cells_industry.json", "cells_stock.json"} <= set(data["outputs"])


# ---------------------------------------------------------------- 국면 입력
def _two():
    rng = np.random.default_rng(1)
    idx = pd.bdate_range("2001-01-01", periods=600)
    rm = rng.normal(0, 0.01, len(idx))
    ra = 1.3 * rm + rng.normal(0, 0.006, len(idx))
    mlp = pd.Series(np.cumsum(rm), index=idx)
    mlp.iloc[0] = 0.0
    ind = pd.DataFrame({"X": np.expm1(ra), "Y": np.expm1(0.5 * rm)}, index=idx)
    return idx, mlp, ind


def test_share_is_r_squared_and_never_looks_ahead():
    idx, mlp, ind = _two()
    date = np.array([idx[150], idx[400], idx[599], idx[400]], dtype="datetime64[ns]")
    asset = np.array([0, 0, 0, 1])
    w = lab.share_inputs(ind, mlp, ["X", "Y"], asset, date)
    assert np.isnan(w[0])                                                                           # 252일 창에 200일 미만
    rm, ra = mlp.diff(), np.log1p(ind["X"])
    s = slice(400 - 251, 401)
    want = np.corrcoef(ra.iloc[s], rm.iloc[s])[0, 1] ** 2
    assert math.isclose(w[1], want, rel_tol=1e-9) and 0.6 < w[1] < 0.95
    assert math.isclose(w[3], 1.0, rel_tol=1e-6)                                                    # 시장과 똑같이 움직이면 1
    late = ind.copy()
    late.iloc[401:] *= 5.0                                                                          # 기준일 뒤 자료를 바꿔도 그대로
    assert np.allclose(lab.share_inputs(late, mlp, ["X", "Y"], asset[:2], date[:2]), w[:2], equal_nan=True)
    assert np.isnan(lab.share_inputs(ind, mlp, ["Z"], np.array([0]), date[:1])).all()


def _mq(idx, mlp, every=10, scale=None):
    """시장 기준일(every 일마다)과 그날 과거 변동성에 맞춘 6판 분위수(폭 = scale·√h·σ_hist)."""
    md = np.asarray(idx[260::every], dtype="datetime64[ns]")
    sh = lab.market_hist_sigma(mlp, md)
    sc = np.ones(len(md)) if scale is None else scale
    s = sc[:, None] * np.sqrt(np.asarray(lab.HORIZONS, float))[None, :] * sh[:, None]
    mq = np.zeros((len(md), lab.H, 5))
    mq[:, :, 0], mq[:, :, 4] = -lab.L10.Z90 * s, lab.L10.Z90 * s
    return md, mq


def test_market_ratio_normalises_by_past_origins_only():
    idx, mlp, _ = _two()
    rm = mlp.diff()
    md, _ = _mq(idx, mlp)
    want = math.exp((math.log(rm.iloc[260 - 20:261].std()) + math.log(rm.iloc[260 - 251:261].std())) / 2)
    assert math.isclose(lab.market_hist_sigma(mlp, md[:1])[0], want, rel_tol=1e-9)
    sc = np.ones(len(md))
    sc[30] = 1.5
    sc[31] = 5.0
    mq2 = _mq(idx, mlp, scale=sc)[1]
    d, kt = lab.market_ratio(md[::-1].copy(), mq2[::-1].copy(), mlp)                                 # 순서와 무관
    assert np.array_equal(d, md) and np.isnan(kt[:lab.NORM_MIN]).all() and np.allclose(kt[lab.NORM_MIN:30], 1.0)
    assert np.allclose(kt[30], 1.5) and np.allclose(kt[31], lab.K_HI)                              # 직전 기준일 중앙값(1)으로 나누고 2 로 자름
    _, kt2 = lab.market_ratio(md[:31], mq2[:31], mlp)                       # 뒤 기준일을 몰라도 같다
    assert np.allclose(kt2, kt[:31], equal_nan=True)
    got = lab.ratio_at(np.array([md[30], md[30] + np.timedelta64(1, "D"), md[-1] + np.timedelta64(30, "D")]), d, kt)
    assert np.allclose(got[0], 1.5) and np.isnan(got[1:]).all()                                     # 같은 날만
    later = np.array([md[30], md[30] + np.timedelta64(3, "D"), md[32] + np.timedelta64(31, "D"), md[0] - np.timedelta64(1, "D"),
                      md[-1] + np.timedelta64(32, "D")])
    asof = lab.ratio_asof(later, d, kt)                                                             # 이전(같은 날 포함) 31일 안의 가장 최근 기준일
    assert np.allclose(asof[0], 1.5) and np.allclose(asof[1], 1.5) and np.isnan(asof[3:]).all()
    j = np.searchsorted(md, later[2], side="right") - 1
    assert md[j] <= later[2] and np.allclose(asof[2], kt[j])


def test_regime_sigma_reduces_to_bar10_when_ratio_is_one():
    s6 = np.full((3, lab.H), 0.1)
    w = np.array([0.6, 0.6, np.nan])
    kt = np.stack([np.ones(lab.H), np.full(lab.H, 1.5), np.ones(lab.H)])
    sr = lab.regime_sigma(s6, w, kt)
    assert np.allclose(sr[0], 0.1) and np.allclose(sr[1], 0.1 * math.sqrt(0.6 * 2.25 + 0.4)) and np.isnan(sr[2]).all()
    mu = np.full(lab.H, 0.01)
    q = np.stack([mu - lab.L10.Z90 * 0.1, mu, mu, mu, mu + lab.L10.Z90 * 0.1], axis=-1)
    assert np.allclose(lab.factor_dd(mu, sr[0]), lab.L10.barrier_dd(q)) and (lab.factor_dd(mu, sr[1]) >= lab.factor_dd(mu, sr[0])).all()


def test_implied_sigma_inverts_barrier():
    mu = np.array([[0.01, 0.02, 0.03, 0.05], [0.0, -0.01, 0.02, 0.04]])
    sig = np.array([[0.05, 0.1, 0.15, 0.2], [0.04, 0.12, 0.3, 0.6]])
    p = lab.factor_dd(mu, sig)
    assert np.allclose(lab.implied_sigma(mu, p), sig, rtol=1e-6)
    bad = lab.implied_sigma(np.array([[0.01, np.nan, -0.5, 0.01]]), np.array([[1.0, 0.1, 0.5, np.nan]]))
    assert np.isnan(bad).all()                                                                       # 범위 밖·모름·중앙값이 문턱 아래


def test_market_tail_ratio_and_combine():
    rng = np.random.default_rng(3)
    n = 40
    md = np.asarray(pd.bdate_range("2001-01-01", periods=n), dtype="datetime64[ns]")
    s = np.full((n, lab.H), 0.1) * np.sqrt(np.asarray(lab.HORIZONS, float) / 63.0)
    mu = np.full((n, lab.H), 0.01)
    mq = np.stack([mu - lab.L10.Z90 * s, mu, mu, mu, mu + lab.L10.Z90 * s], axis=-1)
    mult = np.ones(n)
    mult[30], mult[31] = 1.4, 9.0
    mp = lab.factor_dd(mu, s * mult[:, None])                                                      # 낙폭 확률이 6판 폭보다 넓은 폭을 뜻하면 k* > 1
    perm = rng.permutation(n)
    d, ks = lab.market_tail_ratio(md[perm], mq[perm], mp[perm])
    assert np.array_equal(d, md) and np.isnan(ks[:lab.NORM_MIN]).all() and np.allclose(ks[lab.NORM_MIN:30], 1.0, atol=1e-6)
    assert np.allclose(ks[30], 1.4, atol=1e-5) and np.allclose(ks[31], lab.K_HI)
    _, ks2 = lab.market_tail_ratio(md[:31], mq[:31], mp[:31])                                        # 뒤 기준일을 몰라도 같다
    assert np.allclose(ks2, ks[:31], equal_nan=True)
    kt = np.array([[1.2, 1.0, np.nan, 1.5]])
    kk = np.array([[1.5, np.nan, 1.3, 2.0]])
    assert np.allclose(lab.combine_ratio(kt, kk), [[1.8, 1.0, np.nan, 2.0]], equal_nan=True)


def test_sigma_down_is_lower_half_width():
    mu = np.full(lab.H, 0.01)
    sym = np.stack([mu - lab.L10.Z90 * 0.1, mu - 0.05, mu, mu + 0.05, mu + lab.L10.Z90 * 0.1], axis=-1)
    assert np.allclose(lab.sigma_down(sym), lab.sigma_of(sym)) and np.allclose(lab.sigma_down(sym), 0.1)   # 대칭이면 6판 폭과 같다
    skew = sym.copy()
    skew[:, 0] = mu - lab.L10.Z90 * 0.15                                                           # 아래 꼬리가 더 길면 넓어진다
    assert np.allclose(lab.sigma_down(skew), 0.15) and (lab.sigma_down(skew) > lab.sigma_of(skew)).all()
    bad = sym.copy()
    bad[0, 0], bad[1, 0], bad[2, 2] = mu[0] + 0.01, np.nan, np.nan
    assert np.isnan(lab.sigma_down(bad)[:3]).all() and np.isfinite(lab.sigma_down(bad)[3:]).all()


def test_asset_ratio_counts_only_past_ended_points_in_window():
    d = np.array(["2000-01-03", "2003-01-02", "2006-01-02", "2006-01-02", "2006-03-01"], "datetime64[D]")
    end = np.stack([d + np.timedelta64(90, "D")] * lab.H, axis=1)
    t = np.zeros((5, lab.H))
    t[:2] = 1.0
    p = np.full((5, lab.H), 0.1)
    a = np.array([0, 0, 0, 1, 0])
    r = lab.asset_ratio(a, d, end, t, p)
    assert np.allclose(r[0], 1.0)                                                                     # 과거가 없으면 1
    assert np.allclose(r[1], (1 + 3) / (0.1 + 3))                                                      # 2000 점(끝 2000-04)만
    assert np.allclose(r[2], (1 + 3) / (0.1 + 3))                                                      # 2000 점은 5년 밖, 2003 점만
    assert np.allclose(r[3], 1.0)                                                                     # 다른 자산
    assert np.allclose(r[4], (1 + 3) / (0.1 + 3))                                                      # 2006-01 점은 2006-04 에 끝나 아직 모른다 → 2003 점만
    late = end.copy()
    late[1] = np.datetime64("2010-01-01")                                                             # 기준일 뒤에 끝나는 점은 쓰지 않는다
    assert np.allclose(lab.asset_ratio(a, d, late, t, p)[2], 1.0)
    dm = np.arange("2001-01", "2003-01", dtype="datetime64[M]").astype("datetime64[D]")             # 매달 낙폭, 확률 0 → 자르기
    em = np.stack([dm + np.timedelta64(30, "D")] * lab.H, axis=1)
    rm = lab.asset_ratio(np.zeros(len(dm), int), dm, em, np.ones((len(dm), lab.H)), np.zeros((len(dm), lab.H)))
    assert np.isclose(rm.max(), lab.RHO_HI) and np.isclose(rm[0, 0], 1.0)
    nan = t.copy()
    nan[1] = np.nan                                                                                   # 결과를 모르면 쓰지 않는다
    assert np.allclose(lab.asset_ratio(a, d, end, nan, p)[2], 1.0)


def test_apply_ratio_scales_clips_and_keeps_monotone():
    p = np.array([0.1, 0.2, np.nan, 0.5])
    rho = np.array([2.0, 0.5, 1.0, 2.5])
    out = lab.apply_ratio(p, rho)
    assert np.allclose(out[[0, 1, 3]], [0.2, 0.2, 1.0]) and np.isnan(out[2])
    assert np.allclose(lab.apply_ratio(p, np.ones(4))[[0, 1, 3]], [0.1, 0.2, 0.5])


def test_sigma_anchor63_scales_63_day_base_by_sqrt_horizon():
    mu = np.full(lab.H, 0.01)
    w = np.array([0.05, 0.1, 0.16, 0.25])                                                          # 6판 폭은 √h 보다 빨리 자람
    q = np.stack([mu - lab.L10.Z90 * 1.2 * w, mu - 0.05, mu, mu + 0.05, mu + lab.L10.Z90 * w], axis=-1)
    k = lab.HORIZONS.index(63)
    sc = np.sqrt(np.asarray(lab.HORIZONS, float) / 63.0)
    up, dn = lab.sigma_anchor63(q), lab.sigma_anchor63(q, down=True)
    assert np.allclose(up, lab.sigma_of(q)[k] * sc) and np.allclose(dn, lab.sigma_down(q)[k] * sc)
    assert np.isclose(dn[k], lab26.sigma_skew63(q)[k]) and np.isclose(up[k], lab.sigma_of(q)[k])    # 63일은 26판 바탕과 같다
    assert dn[-1] < lab26.sigma_skew63(q)[-1] and up[0] > lab.sigma_of(q)[0]
    two = np.stack([q, q])                                                                          # 점 축이 있어도 같은 계산
    assert np.allclose(lab.sigma_anchor63(two, down=True), np.stack([dn, dn]))
    bad = q.copy()
    bad[k, 4] = np.nan                                                                              # 63일 q0.9 를 모르면 대칭 바탕만 모름
    assert np.isnan(lab.sigma_anchor63(bad)).all() and np.allclose(lab.sigma_anchor63(bad, down=True), dn)


def test_sigma_skew63_keeps_63_day_skew_for_all_horizons():
    mu = np.full(lab.H, 0.01)
    w = 0.1 * np.sqrt(np.asarray(lab.HORIZONS, float) / 63.0)
    sym = np.stack([mu - lab.L10.Z90 * w, mu - 0.05, mu, mu + 0.05, mu + lab.L10.Z90 * w], axis=-1)
    assert np.allclose(lab.sigma_skew63(sym), lab.sigma_of(sym))                                   # 대칭이면 대칭 폭
    skew = sym.copy()
    skew[:, 0] = mu - lab.L10.Z90 * w * np.array([1.0, 1.2, 1.5, 2.0])                             # 기울기가 기간마다 다름
    k = lab.HORIZONS.index(63)
    got = lab.sigma_skew63(skew)
    assert np.isclose(got[k], lab.sigma_down(skew)[k])                                              # 63일은 24판 바탕과 같다
    rho = lab.sigma_down(skew)[k] / lab.sigma_of(skew)[k]
    assert np.allclose(got, lab.sigma_of(skew) * rho) and got[-1] < lab.sigma_down(skew)[-1]
    two = np.stack([skew, sym])                                                                     # 점 축이 있어도 같은 계산
    assert np.allclose(lab.sigma_skew63(two), np.stack([got, lab.sigma_of(sym)]))
    bad = skew.copy()
    bad[k, 0] = np.nan                                                                              # 63일을 모르면 모든 기간 nan
    assert np.isnan(lab.sigma_skew63(bad)).all()


def _verdict(label="BEATS_V1", skill=0.01, vs10=0.001, v10_label="BEATS_V1"):
    return {"label": label, "skill": skill, "skill_vs_v10": vs10, "skill_vs_v6": 0.0, "v10_label": v10_label, "v6_label": label,
            "v5_label": label, "v3_label": label}


def test_switch_and_prefer_advice_compares_with_v10():
    v = {f"K{i}": _verdict() for i in range(4)} | {f"F{i}": _verdict("FAIL", 0.0, 0.0, "FAIL") for i in range(4)}
    a = run.switch_advice(v)
    assert a["propose_switch"] and a["prefer_v29_over_v10"] and (a["n_pass"], a["n_pass_v10"], a["n_judged"]) == (4, 4, 8)
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", -0.006, 0.0, "FAIL")})["propose_switch"]
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, -0.006, "FAIL")})["prefer_v29_over_v10"]
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, 0.0, "BEATS_V1")})["prefer_v29_over_v10"]
    zero = {k: dict(x, skill_vs_v10=0.0) for k, x in v.items()}
    assert not run.switch_advice(zero)["prefer_v29_over_v10"]                                      # 10판과 똑같으면 권하지 않는다(평균 > 0)


def test_verdicts_read_every_compare_key():
    stub = {"skill": 0.01, "p": 0.001, "grade": "강함", "evaluable": True, "eras": {"A": {"skill": 0.01}, "B": {"skill": 0.02}}}
    cells = {"cells": {cell: {nm: dict(stub) for nm, _, _ in lab.COMPARES} for _, _, cell in run.FAMILY}}
    v = run.verdicts_of({"market": cells, "industry": cells, "stock": cells})
    assert all(x["label"] == "BEATS_V1" and x["v10_label"] == "BEATS_V1" and x["skill_vs_reg"] == 0.01 and x["reg_skill_vs_bar"] == 0.01 for x in v.values())


# ---------------------------------------------------------------- 작은 가짜 층
@pytest.fixture(scope="module")
def sets():
    m, assets = t6._panel()
    lv = t6._lvix(m)
    with lab6.extended_frames6(lv):
        _, _, mkt, stock = t6._layers()
    s_stock = lab6.variants("stock", stock)
    s_mkt = lab6.variants("market", mkt, s_stock)
    walks = {t: lab.walk_one(s_mkt[t], t) for t in lab6.walk_tags("market")}
    om = lab.extend29(lab6.merge6("market", walks), s_mkt["base"])
    ind = pd.DataFrame({k: np.expm1(lp.diff()) for k, lp in assets.items()})
    fr = {"mlp": m, "ind": ind}
    market = {"mq": {"date": s_mkt["base"]["date"], "q": om["FQ"][:, lab.I_V6].astype(np.float32),
                     "p": om["FP"][:, lab.I_V10, :, lab.I_DD].astype(np.float32)}}
    return {"market": s_mkt, "stock": s_stock, "om": om, "fr": fr, "mk": market}


def test_extend29_changes_only_drawdown_with_regime_inputs(sets):
    """종목 가짜 층을 업종처럼 써서(자산 일 수익 = 업종 표) 국면 경로를 돈다."""
    s = sets["stock"]
    P = s["base"]
    walks = {t: lab.walk_one(s[t], t) for t in lab6.walk_tags("stock")}
    base = lab6.merge6("stock", walks)
    ctx = run.industry_ctx(s, sets["fr"], sets["mk"])
    assert set(ctx) == {"w", "kt", "kr", "ks"} and np.isfinite(ctx["w"]).any()
    assert np.array_equal(ctx["kt"], lab.combine_ratio(ctx["kr"], ctx["ks"]), equal_nan=True) and np.isfinite(ctx["ks"]).any() and ((ctx["w"][np.isfinite(ctx["w"])] >= 0) & (ctx["w"][np.isfinite(ctx["w"])] <= 1)).all()
    same = np.isin(P["date"], sets["mk"]["mq"]["date"])
    assert same.any() and (~same).any() and np.isnan(ctx["kt"][~same]).all()                      # 같은 기준일이 없으면 배율 없음
    o = lab.extend29(base, P, ctx)
    o22 = lab22.extend22(base, P, ctx)
    k63 = lab.HORIZONS.index(63)
    assert np.array_equal(o["sigma_r"][:, k63], o22["sigma_r"][:, k63], equal_nan=True)                # 업종 63일은 22판과 같다
    q6 = o["FQ"][:, lab.I_V6].astype(float)
    known = np.isfinite(o["FP"][:, lab.I_V6, :, lab.I_DD])
    assert np.allclose(o["sigma_r"], np.where(known, lab.regime_sigma(lab.sigma_anchor63(q6), ctx["w"], ctx["kt"]), np.nan), equal_nan=True)
    ref = lab10.extend10(base, P)
    for key in ("FQ", "FP", "LQ", "LB"):
        assert o[key].shape[1] == lab.M29 and np.array_equal(o[key][:, :lab10.M10], ref[key], equal_nan=True)
    e = lab.I_DD
    for i in (lab.I_REG29, lab.I_V29):
        assert np.array_equal(o["FQ"][:, i], o["FQ"][:, lab.I_V6], equal_nan=True)
        assert np.array_equal(np.delete(o["FP"][:, i], e, axis=2), np.delete(o["FP"][:, lab.I_V6], e, axis=2), equal_nan=True)
    fp6 = o["FP"][:, lab.I_V6, :, e].astype(float)
    pr, pb = o["FP"][:, lab.I_REG29, :, e].astype(float), o["FP"][:, lab.I_BAR10, :, e].astype(float)
    o27 = lab27.extend27(base, P, ctx)
    assert np.array_equal(o["FP"][:, lab.I_REG29], o27["FP"][:, lab27.I_REG27], equal_nan=True)         # REG29 = 27판 REG27
    v27 = o27["FP"][:, lab27.I_V27, :, e].astype(float)
    rho = o["regime"]["rho"]
    truth = lab.V.event_truth(P["RET"], P["MN"], P["EX"])[:, :, e]
    assert np.allclose(rho, lab.asset_ratio(P["asset"], P["date"], P["END"], truth, lab10.v10_dd(fp6, pr)))
    assert np.allclose(o["FP"][:, lab.I_V29, :, e], lab.apply_ratio(v27, rho), atol=1e-6, equal_nan=True)
    assert (rho != 1.0).any() and ((rho >= lab.RHO_LO) & (rho <= lab.RHO_HI)).all()
    nor = ~np.isfinite(o["sigma_r"])
    assert np.allclose(pr[nor], pb[nor], equal_nan=True)                                            # 입력을 모르면 BAR10
    f = np.isfinite(o["sigma_r"])
    one = f & np.isclose(ctx["kt"], 1.0)
    one[:, [i for i in range(lab.H) if i != k63]] = False
    assert np.allclose(pr[one], pb[one], atol=1e-6)                                                 # 63일은 k̃ = 1 이면 BAR10
    moved = f & ~np.isclose(ctx["kt"], 1.0) & (ctx["w"][:, None] > 0.05)
    assert moved.any() and not np.allclose(pr[moved], pb[moved])
    eras = [("S1", "2000-01-01", "2004-12-31"), ("S2", "2005-01-01", "2030-12-31")]
    fx = lab.regime_stats29(P, o, eras, "2030-01-01")
    assert set(fx["63"]) >= {"n", "regime_share", "w", "kt", "kt_hi", "kt_lo", "sigma_r", "sigma_v6", "realized", "down_ratio", "ks_share", "kr", "ks", "ks_hi", "ks_lo", "corr_kr_ks", "rho", "rho_hi", "rho_lo", "by_era"} and 0 < fx["63"]["regime_share"] < 1
    dd = lab.dd_stats29(P, o, eras, "2030-01-01")
    assert set(dd["63"]) >= {"rate", "V6", "BAR10", "REG29", "V10", "V29", "by_era"}
    k = int(np.flatnonzero(moved[:, 1])[-1])
    prl, p29 = lab.reg_live(o["FQ"][k, lab.I_V6], o["FP"][k, lab.I_V6], ctx["w"][k], ctx["kt"][k], rho=rho[k])
    assert np.allclose(p29, o["FP"][k, lab.I_V29], atol=1e-6, equal_nan=True) and np.allclose(prl, pr[k], atol=1e-6, equal_nan=True)
    assert np.allclose(lab.reg_live(o["FQ"][k, lab.I_V6], o["FP"][k, lab.I_V6], ctx["w"][k], ctx["kt"][k])[1], o27["FP"][k, lab27.I_V27], atol=1e-6, equal_nan=True)
    _, p10 = lab10.v10_live(o["FQ"][k, lab.I_V6], o["FP"][k, lab.I_V6])
    assert np.allclose(lab.reg_live(o["FQ"][k, lab.I_V6], o["FP"][k, lab.I_V6], np.nan, ctx["kt"][k])[1], p10, equal_nan=True)


def test_down_ctx_uses_downside_half_width(sets):
    s = sets["stock"]
    P = s["base"]
    walks = {t: lab.walk_one(s[t], t) for t in lab6.walk_tags("stock")}
    base = lab6.merge6("stock", walks)
    ctx = run.industry_ctx(s, sets["fr"], sets["mk"])
    o = lab.extend29(base, P, dict(ctx, down=True))
    q6 = o["FQ"][:, lab.I_V6].astype(float)
    want = lab.regime_sigma(lab.sigma_anchor63(q6, down=True), ctx["w"], ctx["kt"])
    known = np.isfinite(o["FP"][:, lab.I_V6, :, lab.I_DD])
    assert np.allclose(o["sigma_r"], np.where(known, want, np.nan), equal_nan=True) and o["regime"]["down"] is True
    e = lab.I_DD
    pr, pb = o["FP"][:, lab.I_REG29, :, e].astype(float), o["FP"][:, lab.I_BAR10, :, e].astype(float)
    assert np.allclose(pr[~np.isfinite(o["sigma_r"])], pb[~np.isfinite(o["sigma_r"])], equal_nan=True)   # 입력을 모르면 BAR10(대칭)
    f = np.isfinite(o["sigma_r"])
    assert np.allclose(pr[f], lab.factor_dd(q6[:, :, 2], o["sigma_r"])[f], atol=1e-6)
    k = int(np.flatnonzero(f[:, 1])[-1])
    prl, p29 = lab.reg_live(o["FQ"][k, lab.I_V6], o["FP"][k, lab.I_V6], ctx["w"][k], ctx["kt"][k], down=True, rho=o["regime"]["rho"][k])
    assert np.allclose(p29, o["FP"][k, lab.I_V29], atol=1e-6, equal_nan=True) and np.allclose(prl, pr[k], atol=1e-6, equal_nan=True)
    eras = [("S1", "2000-01-01", "2004-12-31"), ("S2", "2005-01-01", "2030-12-31")]
    fx = lab.regime_stats29(P, o, eras, "2030-01-01")
    assert fx["63"]["down_ratio"] is not None and fx["63"]["down_ratio"] > 0
    assert math.isclose(fx["63"]["base_ratio"], fx["63"]["down_ratio"], rel_tol=1e-3)                  # 63일은 같다
    assert all(fx[h]["base_ratio"] > 0 for h in fx)


def test_stock_ctx_uses_latest_market_origin(sets, monkeypatch):
    m, assets = t6._panel()
    monkeypatch.setattr(run, "stock_returns", lambda smoke, names: (pd.DataFrame({k: np.expm1(assets[k].diff()) for k in names}), m))
    s = sets["stock"]
    P = s["base"]
    ctx = run.stock_ctx(s, True, sets["mk"], sets["fr"])
    assert set(ctx) == {"w", "kt", "kr", "ks", "down"} and ctx["down"] is True and np.isfinite(ctx["w"]).any() and np.isfinite(ctx["kt"]).any()
    md, kt = lab.market_ratio(sets["mk"]["mq"]["date"], sets["mk"]["mq"]["q"], sets["fr"]["mlp"])
    _, ks = lab.market_tail_ratio(sets["mk"]["mq"]["date"], sets["mk"]["mq"]["q"], sets["mk"]["mq"]["p"])
    assert np.array_equal(ctx["kr"], lab.ratio_asof(P["date"], md, kt), equal_nan=True)
    assert np.array_equal(ctx["kt"], lab.combine_ratio(ctx["kr"], lab.ratio_asof(P["date"], md, ks)), equal_nan=True)
    assert run.stock_ctx(None, True, sets["mk"], sets["fr"]) is None and run.stock_ctx(s, True, None, sets["fr"]) is None
    monkeypatch.setattr(run, "stock_returns", lambda smoke, names: (None, None))
    assert run.stock_ctx(s, True, sets["mk"], sets["fr"]) is None


def test_extend29_without_regime_equals_v10(sets):
    o = sets["om"]
    assert np.array_equal(o["FP"][:, lab.I_V29], o["FP"][:, lab.I_V10], equal_nan=True)
    assert np.array_equal(o["FP"][:, lab.I_REG29], o["FP"][:, lab.I_BAR10], equal_nan=True) and o["regime"] is None
    assert run.industry_ctx(None, sets["fr"], sets["mk"]) is None and run.industry_ctx(sets["stock"], sets["fr"], None) is None


@pytest.fixture(scope="module")
def small(tmp_path_factory):
    m, assets = t6._panel()
    lv = t6._lvix(m)
    with lab6.extended_frames6(lv):
        _, _, mkt, stock = t6._layers()
    s_stock = lab6.variants("stock", stock)
    sets = {"market": lab6.variants("market", mkt, s_stock), "industry": None, "stock": s_stock}
    info = {"french": {"source": "test"}, "stock": {"reason": "test"}, "fundamentals": None}
    mp = pytest.MonkeyPatch()
    mp.setattr(run6, "build_points", lambda smoke: ({"mlp": m, "lvix": lv, "ind": None}, sets, info))
    mp.setattr(run, "stock_returns", lambda smoke, names: (pd.DataFrame({k: np.expm1(assets[k].diff()) for k in names}), m))
    d = tmp_path_factory.mktemp("v29")
    walk0, ext0 = lab.walk_one, lab.extend29
    try:
        def flaky(out, P, ctx=None):
            if len(P["names"]) > 1:
                raise KeyboardInterrupt
            return ext0(out, P, ctx)

        mp.setattr(lab, "extend29", flaky)
        with pytest.raises(KeyboardInterrupt):
            run.main(["--smoke", "--out", str(d / "o0"), "--checkpoint", str(d / "c")])
        saved = sorted(p.name for p in (d / "c").iterdir())
        mp.setattr(lab, "extend29", ext0)
        mp.setattr(lab, "walk_one", lambda *a, **k: pytest.fail("끝난 걸음을 다시 계산함"))
        assert run.main(["--smoke", "--out", str(d / "o"), "--checkpoint", str(d / "c")]) == 0
        mp.setattr(lab, "walk_one", walk0)
        assert run.main(["--smoke", "--out", str(d / "o3"), "--checkpoint", str(d / "c3")]) == 0
    finally:
        mp.undo()
    return d, saved, m, assets, lv


def test_small_end_to_end(small):
    d, saved, _, _, _ = small
    assert saved == ["layer_market.pkl", "walk_seconds.json", "walk_stock_base.pkl", "walk_stock_long.pkl", "walk_stock_v5.pkl"]
    out = d / "o"
    res = json.loads((out / "results.json").read_text(encoding="utf-8"))
    assert res["study"] == STUDY and res["lab_version"] == lab.LAB_VERSION and set(res["verdicts"]) == {k for k, _, _ in run.FAMILY}
    assert "prefer_v29_over_v10" in res["switch_advice"] and res["layers"]["industry"] is None
    rg = res["layers"]["stock"]["regime"]
    assert rg["63"]["regime_share"] > 0.2 and 0 < rg["63"]["w"] <= 1 and set(res["layers"]["stock"]["dd"]) == {str(h) for h in lab.HORIZONS}
    cs = json.loads((out / "cells_stock.json").read_text(encoding="utf-8"))
    c = cs["cells"]["63:dd15"]
    assert set(c) >= {nm for nm, _, _ in lab.COMPARES} | {"expert_skill"} and set(c["expert_skill"]) == set(lab.MODELS29[1:])
    for k in ("63:q", "63:beat"):
        assert cs["cells"][k]["vs_v10"]["skill"] in (0.0, None)                                     # 낙폭 밖 칸은 10판 그대로
    cm = json.loads((out / "cells_market.json").read_text(encoding="utf-8"))
    assert cm["cells"]["63:dd15"]["vs_v10"]["skill"] in (0.0, None)                                  # 시장 층은 10판 그대로
    assert res["now"] and all(len(r["p_v10"]) == 3 for r in res["now"]["rows"])
    rep = (out / "REPORT.md").read_text(encoding="utf-8")
    assert "스모크" in rep and "## 판정 (V29 대 1판)" in rep and "REG29 대 BAR10" in rep and "10판보다 29판을 권하는 기준" in rep and "바탕/대칭" in rep and "ρ_자산" in rep and "k̃*" in rep and "아래/대칭" in rep and "평가 불가" in rep
    assert len(res["limits"]) == len(run.LIMITS) and "스물아홉 번째" in res["limits"][0]
    for name in ("results.json", "model.json", "cells_market.json", "cells_stock.json"):
        assert (out / name).stat().st_size < 256 * 1024, name
    for name in ("results.json", "model.json", "REPORT.md", "cells_stock.json", "cells_market.json", "library_stock.csv"):
        assert (out / name).read_bytes() == (d / "o3" / name).read_bytes(), name
    assert sorted(p.name for p in (d / "c").iterdir()) == ["layer_market.pkl", "layer_stock.pkl", "walk_seconds.json"]


def test_small_model_has_regime_rule(small):
    d, _, m, assets, lv = small
    model = json.loads((d / "o" / "model.json").read_text(encoding="utf-8"))
    assert set(model["layers"]) == {"market", "stock"} and model["dd_rule"]["mix"] == lab10.MIX and model["rho_rule"]["years"] == 5 and model["rho_rule"]["prior"] == 3.0 and model["rho_rule"]["clip"] == [0.5, 2.0]
    rr = model["regime_rule"]
    assert rr["layers"] == ["industry", "stock"] and rr["stock_market"] == "SPY" and "sqrt(h / 63)" in rr["width_base"]["stock"] and "sqrt(h / 63)" in rr["width_base"]["industry"] and rr["anchor_h"] == 63 and "tail_ratio" in rr and rr["implied_bisection"] == [1e-4, 3.0, 60] and "31" in rr["match"]["stock"]
    assert rr["share_window"] == [252, 200] and rr["hist_windows"] == [[21, 15], [252, 200]] and rr["norm_window"] == [60, 24] and rr["k_clip"] == [0.5, 2.0]
    sl = model["layers"]["stock"]
    df = pd.read_csv(d / "o" / sl["library"])
    libs = {t: lab6.library_from_frame6(df, sl[t]["hx"]) for t in ("short", "long")}
    f = lab6.forecast_live6(libs, sl, lab6.latest_state6(assets["A01"], m, lv), None)
    pr, p29 = lab.reg_live(f["q"]["V6"], f["p"]["V6"], 0.6, np.full(lab.H, 1.3), down=True)
    assert np.isfinite(f["q"]["V6"]).all() and np.isfinite(pr).all() and ((p29[:, :2] >= 0) & (p29[:, :2] <= 1)).all()


def test_ledger_has_hypothesis():
    led = json.loads((ROOT / "research" / "frontier" / "hypotheses.json").read_text(encoding="utf-8"))
    hit = [h for h in led["hypotheses"] if h.get("study_id") == STUDY]
    assert len(hit) == 1 and hit[0]["id"] == "H-076" and hit[0]["parent"] == "desk-engine-v27"
    assert [h["status"] for h in led["hypotheses"] if h["id"] in ("H-074", "H-075")] == ["passed", "failed"]
    ids = [h["id"] for h in led["hypotheses"]]
    assert len(ids) == len(set(ids))
