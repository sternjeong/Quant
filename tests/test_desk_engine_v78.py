"""desk-engine-v78 — 77판(지금 판단판) 위에서 종목 아래쪽 좁히기 세기를 2.0 으로 한 lab v78 의 성질(판단판 = 77판 그대로)·쪽별 핀볼 진단·작은 끝까지 실행."""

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
STUDY = "desk-engine-v78"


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
lab30 = _mod("desk_engine_lab_v30", "research/jobs/desk-engine-lab-v30/lab.py")
lab31 = _mod("desk_engine_lab_v31", "research/jobs/desk-engine-lab-v31/lab.py")
lab32 = _mod("desk_engine_lab_v32", "research/jobs/desk-engine-lab-v32/lab.py")
lab33 = _mod("desk_engine_lab_v33", "research/jobs/desk-engine-lab-v33/lab.py")
lab34 = _mod("desk_engine_lab_v34", "research/jobs/desk-engine-lab-v34/lab.py")
lab35 = _mod("desk_engine_lab_v35", "research/jobs/desk-engine-lab-v35/lab.py")
lab36 = _mod("desk_engine_lab_v36", "research/jobs/desk-engine-lab-v36/lab.py")
lab37 = _mod("desk_engine_lab_v37", "research/jobs/desk-engine-lab-v37/lab.py")
lab38 = _mod("desk_engine_lab_v38", "research/jobs/desk-engine-lab-v38/lab.py")
lab39 = _mod("desk_engine_lab_v39", "research/jobs/desk-engine-lab-v39/lab.py")
lab40 = _mod("desk_engine_lab_v40", "research/jobs/desk-engine-lab-v40/lab.py")
lab41 = _mod("desk_engine_lab_v41", "research/jobs/desk-engine-lab-v41/lab.py")
lab42 = _mod("desk_engine_lab_v42", "research/jobs/desk-engine-lab-v42/lab.py")
lab44 = _mod("desk_engine_lab_v44", "research/jobs/desk-engine-lab-v44/lab.py")
lab46 = _mod("desk_engine_lab_v46", "research/jobs/desk-engine-lab-v46/lab.py")
lab47 = _mod("desk_engine_lab_v47", "research/jobs/desk-engine-lab-v47/lab.py")
lab48 = _mod("desk_engine_lab_v48", "research/jobs/desk-engine-lab-v48/lab.py")
lab50 = _mod("desk_engine_lab_v50", "research/jobs/desk-engine-lab-v50/lab.py")
lab51 = _mod("desk_engine_lab_v51", "research/jobs/desk-engine-lab-v51/lab.py")
lab52 = _mod("desk_engine_lab_v52", "research/jobs/desk-engine-lab-v52/lab.py")
lab53 = _mod("desk_engine_lab_v53", "research/jobs/desk-engine-lab-v53/lab.py")
lab54 = _mod("desk_engine_lab_v54", "research/jobs/desk-engine-lab-v54/lab.py")
lab55 = _mod("desk_engine_lab_v55", "research/jobs/desk-engine-lab-v55/lab.py")
lab56 = _mod("desk_engine_lab_v56", "research/jobs/desk-engine-lab-v56/lab.py")
lab57 = _mod("desk_engine_lab_v57", "research/jobs/desk-engine-lab-v57/lab.py")
lab58 = _mod("desk_engine_lab_v58", "research/jobs/desk-engine-lab-v58/lab.py")
lab59 = _mod("desk_engine_lab_v59", "research/jobs/desk-engine-lab-v59/lab.py")
lab60 = _mod("desk_engine_lab_v60", "research/jobs/desk-engine-lab-v60/lab.py")
lab61 = _mod("desk_engine_lab_v61", "research/jobs/desk-engine-lab-v61/lab.py")
lab62 = _mod("desk_engine_lab_v62", "research/jobs/desk-engine-lab-v62/lab.py")
lab63 = _mod("desk_engine_lab_v63", "research/jobs/desk-engine-lab-v63/lab.py")
lab64 = _mod("desk_engine_lab_v64", "research/jobs/desk-engine-lab-v64/lab.py")
lab65 = _mod("desk_engine_lab_v65", "research/jobs/desk-engine-lab-v65/lab.py")
lab66 = _mod("desk_engine_lab_v66", "research/jobs/desk-engine-lab-v66/lab.py")
lab67 = _mod("desk_engine_lab_v67", "research/jobs/desk-engine-lab-v67/lab.py")
lab68 = _mod("desk_engine_lab_v68", "research/jobs/desk-engine-lab-v68/lab.py")
lab69 = _mod("desk_engine_lab_v69", "research/jobs/desk-engine-lab-v69/lab.py")
lab70 = _mod("desk_engine_lab_v70", "research/jobs/desk-engine-lab-v70/lab.py")
lab71 = _mod("desk_engine_lab_v71", "research/jobs/desk-engine-lab-v71/lab.py")
lab72 = _mod("desk_engine_lab_v72", "research/jobs/desk-engine-lab-v72/lab.py")
lab73 = _mod("desk_engine_lab_v73", "research/jobs/desk-engine-lab-v73/lab.py")
lab74 = _mod("desk_engine_lab_v74", "research/jobs/desk-engine-lab-v74/lab.py")
lab75 = _mod("desk_engine_lab_v75", "research/jobs/desk-engine-lab-v75/lab.py")
lab76 = _mod("desk_engine_lab_v76", "research/jobs/desk-engine-lab-v76/lab.py")
lab77 = _mod("desk_engine_lab_v77", "research/jobs/desk-engine-lab-v77/lab.py")
lab = _mod("desk_engine_lab_v78", "research/jobs/desk-engine-lab-v78/lab.py")
run6 = _mod("desk_engine_v6", "research/jobs/desk-engine-v6/run.py")
run21 = _mod("desk_engine_v21", "research/jobs/desk-engine-v21/run.py")
run22 = _mod("desk_engine_v22", "research/jobs/desk-engine-v22/run.py")
run23 = _mod("desk_engine_v23", "research/jobs/desk-engine-v23/run.py")
run24 = _mod("desk_engine_v24", "research/jobs/desk-engine-v24/run.py")
run26 = _mod("desk_engine_v26", "research/jobs/desk-engine-v26/run.py")
run27 = _mod("desk_engine_v27", "research/jobs/desk-engine-v27/run.py")
run30 = _mod("desk_engine_v30", "research/jobs/desk-engine-v30/run.py")
run31 = _mod("desk_engine_v31", "research/jobs/desk-engine-v31/run.py")
run32 = _mod("desk_engine_v32", "research/jobs/desk-engine-v32/run.py")
run33 = _mod("desk_engine_v33", "research/jobs/desk-engine-v33/run.py")
run34 = _mod("desk_engine_v34", "research/jobs/desk-engine-v34/run.py")
run35 = _mod("desk_engine_v35", "research/jobs/desk-engine-v35/run.py")
run36 = _mod("desk_engine_v36", "research/jobs/desk-engine-v36/run.py")
run37 = _mod("desk_engine_v37", "research/jobs/desk-engine-v37/run.py")
run38 = _mod("desk_engine_v38", "research/jobs/desk-engine-v38/run.py")
run39 = _mod("desk_engine_v39", "research/jobs/desk-engine-v39/run.py")
run40 = _mod("desk_engine_v40", "research/jobs/desk-engine-v40/run.py")
run41 = _mod("desk_engine_v41", "research/jobs/desk-engine-v41/run.py")
run42 = _mod("desk_engine_v42", "research/jobs/desk-engine-v42/run.py")
run44 = _mod("desk_engine_v44", "research/jobs/desk-engine-v44/run.py")
run47 = _mod("desk_engine_v47", "research/jobs/desk-engine-v47/run.py")
run48 = _mod("desk_engine_v48", "research/jobs/desk-engine-v48/run.py")
run50 = _mod("desk_engine_v50", "research/jobs/desk-engine-v50/run.py")
run51 = _mod("desk_engine_v51", "research/jobs/desk-engine-v51/run.py")
run52 = _mod("desk_engine_v52", "research/jobs/desk-engine-v52/run.py")
run53 = _mod("desk_engine_v53", "research/jobs/desk-engine-v53/run.py")
run54 = _mod("desk_engine_v54", "research/jobs/desk-engine-v54/run.py")
run55 = _mod("desk_engine_v55", "research/jobs/desk-engine-v55/run.py")
run56 = _mod("desk_engine_v56", "research/jobs/desk-engine-v56/run.py")
run57 = _mod("desk_engine_v57", "research/jobs/desk-engine-v57/run.py")
run58 = _mod("desk_engine_v58", "research/jobs/desk-engine-v58/run.py")
run59 = _mod("desk_engine_v59", "research/jobs/desk-engine-v59/run.py")
run60 = _mod("desk_engine_v60", "research/jobs/desk-engine-v60/run.py")
run61 = _mod("desk_engine_v61", "research/jobs/desk-engine-v61/run.py")
run62 = _mod("desk_engine_v62", "research/jobs/desk-engine-v62/run.py")
run63 = _mod("desk_engine_v63", "research/jobs/desk-engine-v63/run.py")
run64 = _mod("desk_engine_v64", "research/jobs/desk-engine-v64/run.py")
run65 = _mod("desk_engine_v65", "research/jobs/desk-engine-v65/run.py")
run66 = _mod("desk_engine_v66", "research/jobs/desk-engine-v66/run.py")
run67 = _mod("desk_engine_v67", "research/jobs/desk-engine-v67/run.py")
run68 = _mod("desk_engine_v68", "research/jobs/desk-engine-v68/run.py")
run69 = _mod("desk_engine_v69", "research/jobs/desk-engine-v69/run.py")
run70 = _mod("desk_engine_v70", "research/jobs/desk-engine-v70/run.py")
run71 = _mod("desk_engine_v71", "research/jobs/desk-engine-v71/run.py")
run72 = _mod("desk_engine_v72", "research/jobs/desk-engine-v72/run.py")
run73 = _mod("desk_engine_v73", "research/jobs/desk-engine-v73/run.py")
run74 = _mod("desk_engine_v74", "research/jobs/desk-engine-v74/run.py")
run75 = _mod("desk_engine_v75", "research/jobs/desk-engine-v75/run.py")
run76 = _mod("desk_engine_v76", "research/jobs/desk-engine-v76/run.py")
run77 = _mod("desk_engine_v77", "research/jobs/desk-engine-v77/run.py")
run = _mod("desk_engine_v78", f"research/jobs/{STUDY}/run.py")
t6 = _mod("desk_engine_v6_tests", "tests/test_desk_engine_v6.py")       # 가짜 자료 만들기(_panel·_lvix·_layers)만 빌려 쓴다


def test_constants_and_job_json():
    from core.research_jobs import validate_job

    assert run.FAMILY == run77.FAMILY == run76.FAMILY == run75.FAMILY == run74.FAMILY == run73.FAMILY == run72.FAMILY == run71.FAMILY == run70.FAMILY == run69.FAMILY == run68.FAMILY == run67.FAMILY == run66.FAMILY == run65.FAMILY == run64.FAMILY == run63.FAMILY == run62.FAMILY == run61.FAMILY == run60.FAMILY == run59.FAMILY == run58.FAMILY == run57.FAMILY == run56.FAMILY == run55.FAMILY == run54.FAMILY == run53.FAMILY == run52.FAMILY == run51.FAMILY == run50.FAMILY == run48.FAMILY == run47.FAMILY == run44.FAMILY == run42.FAMILY == run41.FAMILY == run40.FAMILY == run39.FAMILY == run38.FAMILY == run37.FAMILY == run36.FAMILY == run35.FAMILY == run34.FAMILY == run33.FAMILY == run32.FAMILY == run31.FAMILY == run30.FAMILY == run27.FAMILY == run26.FAMILY == run24.FAMILY == run23.FAMILY == run22.FAMILY == run21.FAMILY == run6.FAMILY and run.ALPHA == 0.05 / 8 and run.LABELS == run6.LABELS
    assert (run.JUDGED_END, run.DATA_END) == (run21.JUDGED_END, run21.DATA_END)
    assert (run.SWITCH_MIN_PASS, run.SWITCH_WORST, run.PREFER_WORST_VS_V6) == (run21.SWITCH_MIN_PASS, run21.SWITCH_WORST, run21.PREFER_WORST_VS_V6)
    assert (lab.BETA_WIN, lab.BETA_MIN, lab.HIST_SHORT, lab.HIST_SHORT_MIN, lab.HIST_LONG, lab.HIST_LONG_MIN) == (252, 200, 21, 15, 252, 200)
    assert (lab.NORM_WIN, lab.NORM_MIN, lab.K_LO, lab.K_HI, lab.ASOF_DAYS) == (60, 24, 0.5, 2.0, 31)
    assert (lab.IMPLIED_LO, lab.IMPLIED_HI, lab.IMPLIED_ITERS) == (1e-4, 3.0, 60) and lab.SKEW_H == 63 and lab.ANCHOR_H == 63 and lab.L24 is lab24 and lab.L26 is lab26 and lab.L27 is lab27 and lab.L30 is lab30 and lab.L31 is lab31 and lab.L32 is lab32 and lab.L33 is lab33 and lab.L34 is lab34 and lab.L35 is lab35 and lab.L36 is lab36 and lab.L37 is lab37 and lab.L38 is lab38 and lab.L39 is lab39 and lab.L40 is lab40 and lab.L41 is lab41 and lab.L42 is lab42 and lab.L44 is lab44 and lab.L47 is lab47 and lab.L48 is lab48 and lab.L50 is lab50 and lab.L51 is lab51 and lab.L52 is lab52 and lab.L53 is lab53 and lab.L54 is lab54 and lab.L55 is lab55 and lab.L56 is lab56 and lab.L57 is lab57 and lab.L58 is lab58 and lab.L59 is lab59 and lab.L60 is lab60 and lab.L61 is lab61 and lab.L62 is lab62 and lab.L63 is lab63 and lab.L64 is lab64 and lab.L65 is lab65 and (lab.RECAL_YEARS, lab.RECAL_MIN, lab.RECAL_SHRINK, lab.RECAL_CLIP) == (10, 2000, 0.5, 1.0) and lab.MKT_CALM_IND == 1.0 / 1.1 and lab64.MKT_CALM_IND == lab64.MKT_CALM_STK == 1.0 / 1.05 and lab.MKT_TREND_STK == 1.0 and lab.MKT_CALM_STK == 1.0 / 1.1 and lab.OWN_TREND_ON is False and lab.TS_TREND_STK is False and (lab.OWN_MULT_STK, lab.OWN_WIN, lab.OWN_MIN, lab.OWN_ASOF) == (1.1, 200, 200, 10) and (lab.IP_MULT_IND, lab.IP_MULT_STK, lab.IP_YOY, lab.IP_LAG, lab.IP_ASOF) == (1.0, 1.2, 12, 2, 62) and lab.IP_CONFIRM_CS == 1.0 and (lab.TREND_WIN, lab.TREND_MIN, lab.TREND_ASOF) == (200, 200, 10) and lab57.IP_MULT_IND == 1.2 and (lab.SAHM_THR, lab.SAHM_RISE, lab.SAHM_MULT_IND, lab.SAHM_LAG, lab.SAHM_ASOF) == (0.5, 3, 1.0, 2, 62) and lab55.SAHM_MULT_IND == 1.2 and run.SAHM_SERIES == "SAHMREALTIME" and (lab.TS_WIN, lab.TS_MIN, lab.TS_MULT, lab.TS_ASOF) == (252, 200, 1.2, 10) and (lab.TS_MULT_IND, lab.TS_MULT_STK, lab.TS_STEEP) == (1.0, 1.2, True) and (run.DESK_STUDY, run.DESK_STOP, run.HOLDOUT_STOP, run.WREG_MIN_SMOKE) == ("desk-engine-v77", 0.0003, 0.002, 50) and run.TS_SERIES == "T10Y3M" and run.IP_SERIES == "INDPRO" and (lab47.CS_WIN, lab47.CS_MIN) == (756, 600) and (lab44.CS_WIN, lab44.CS_MIN) == (252, 200) and (lab46.CS_WIN, lab46.CS_MIN) == (63, 50) and lab.CS_POW == 1.0 and (lab.CS_POW_IND, lab.CS_POW_STK) == (1.0, 1.0) and (lab42.CS_POW_IND, lab42.CS_POW_STK) == (1.5, 2.0) and (lab.W_REG, lab.W_REG_IND, lab.W_REG_STK) == (0.5, 0.65, 0.9) and lab.W_REG == 1 - lab10.MIX and lab41.CS_POW == 1.0 and lab40.CS_POW == 0.5 and (lab.CS_WIN, lab.CS_MIN, lab.CS_ASOF) == (756, 600, 10) and (lab.CS_WIN_STK, lab.CS_MIN_STK) == (252, 200) and run.CS_SERIES == "BAA10Y" and lab.DRIFT_LAM == 2.0 and lab.IND_LAM == 2.0 and lab.VOL_POW == 0.5 and lab.REL_MIN == 5 and lab.POOL_EPS == 1e-6 and (lab.TAIL_PI, lab.TAIL_K21, lab.MATCH_ITERS) == (0.2, 1.5, 60)
    assert all(getattr(lab, k) == getattr(lab24, k) for k in ("BETA_WIN", "BETA_MIN", "IMPLIED_LO", "IMPLIED_HI", "IMPLIED_ITERS"))
    assert all(getattr(lab, k) == getattr(lab22, k) for k in ("BETA_WIN", "BETA_MIN", "HIST_SHORT", "HIST_LONG", "NORM_WIN", "NORM_MIN", "K_LO", "K_HI", "ASOF_DAYS"))
    assert lab.MODELS78 == lab10.MODELS10 + ("REG78", "V78") and (lab.I_V10, lab.I_REG78, lab.I_V78) == (13, 14, 15)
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


def test_fill_kappa_makes_unknown_ratio_neutral(sets):
    kt = np.array([[1.2, np.nan], [np.nan, 0.7]])
    assert np.array_equal(lab.fill_kappa(kt), np.array([[1.2, 1.0], [1.0, 0.7]]))
    s6, w = np.full((2, 2), 0.1), np.array([0.5, np.nan])
    sr = lab.regime_sigma(s6, w, lab.fill_kappa(kt))
    assert np.isclose(sr[0, 1], 0.1) and np.isnan(sr[1]).all()                                     # κ 를 모르면 바탕 그대로, w 를 모르면 여전히 nan
    s = sets["stock"]
    P = s["base"]
    walks = {t: lab.walk_one(s[t], t) for t in lab6.walk_tags("stock")}
    base = lab6.merge6("stock", walks)
    ctx = {k: v for k, v in run.industry_ctx(s, sets["fr"], sets["mk"]).items() if k not in ("cs_desk", "q_regime", "q_pow", "q_cap", "q_pow_up", "q_lo_frac", "q_hi_frac", "mu", "lam", "hv", "cs", "cs_pow", "wreg")}      # 35판까지와 견줄 때는 자기 μ·ρ_v·c̃ 없음
    o, o34 = lab.extend78(base, P, ctx), lab34.extend34(base, P, ctx)
    unk = ~np.isfinite(ctx["kt"]) & np.isfinite(ctx["w"])[:, None]
    knw = np.isfinite(ctx["kt"])
    assert unk.any() and np.isfinite(o["sigma_r"][unk]).any()                                        # 34판은 nan 이던 곳(바탕을 모르면 여전히 nan)
    assert np.isnan(o34["sigma_r"][unk]).all()
    assert np.allclose(o["sigma_r"][knw], o34["sigma_r"][knw], equal_nan=True)                       # κ 를 아는 점은 34판과 같다
    e = lab.I_DD
    rows = knw.all(axis=1)
    assert np.allclose(o["FP"][rows][:, lab.I_V78, :, e], o34["FP"][rows][:, lab34.I_V34, :, e], atol=1e-6, equal_nan=True)
    k = int(np.flatnonzero(unk[:, 1] & np.isfinite(o["sigma_r"][:, 1]))[-1])
    prl, p78 = lab.reg_live(o["FQ"][k, lab.I_V6], o["FP"][k, lab.I_V6], ctx["w"][k], ctx["kt"][k], down="rel", rel=lab.rel_skew(o["FQ"][:, lab.I_V6].astype(float), P["date"])[k])
    assert np.allclose(p78, o["FP"][k, lab.I_V78], atol=1e-6, equal_nan=True)


def test_drift_median_is_same_day_median_and_fallbacks():
    q = np.zeros((7, 2, 5))
    q[:, :, 2] = np.arange(7)[:, None] * 0.01
    q[5, 1, 2] = np.nan
    d = np.array(["2000-01-03"] * 6 + ["2000-02-01"], dtype="datetime64[ns]")
    m = lab.drift_median(q, d)
    assert np.allclose(m[:6, 0], 0.025) and np.isclose(m[6, 0], 0.06)                              # 6점 중앙값; 그날 1점뿐이면 자기 μ
    assert np.allclose(m[:5, 1], 0.02) and np.isnan(m[5, 1]) and np.isclose(m[6, 1], 0.06)         # 모르는 μ 는 빼고 5점 중앙값, 모르는 점은 그대로
    q[4:6, 0, 2] = np.nan
    assert np.allclose(lab.drift_median(q, d)[:4, 0], [0.0, 0.01, 0.02, 0.03])                     # 아는 점 4개(< REL_MIN)면 자기 μ


def test_drift_spread_doubles_gap_from_same_day_median():
    q = np.zeros((7, 2, 5))
    q[:, :, 2] = np.arange(7)[:, None] * 0.01
    d = np.array(["2000-01-03"] * 6 + ["2000-02-01"], dtype="datetime64[ns]")
    m, sp = lab.drift_median(q, d), lab.drift_spread(q, d)
    assert np.allclose(sp[:6], m[:6] + 2 * (q[:6, :, 2] - m[:6])) and np.allclose(sp[6], q[6, :, 2])   # 그날 1점뿐이면 자기 μ
    assert np.allclose(lab.drift_spread(q, d, lam=1.0), q[..., 2]) and np.allclose(lab.drift_spread(q, d, lam=0.0), m)
    assert np.allclose(lab.drift_spread(q, d, lam=3.0)[:6], m[:6] + 3 * (q[:6, :, 2] - m[:6]))   # 38판 업종 배율 3
    assert np.isclose(sp[:6, 0].mean(), m[0, 0]) and np.ptp(sp[:6, 0]) == pytest.approx(2 * np.ptp(q[:6, 0, 2]))


def test_drift_spread_changes_only_regime_drift(sets):
    s = sets["stock"]
    P = s["base"]
    walks = {t: lab.walk_one(s[t], t) for t in lab6.walk_tags("stock")}
    base = lab6.merge6("stock", walks)
    ctx = run.industry_ctx(s, sets["fr"], sets["mk"])
    sc = run.stock_ctx(s, True, sets["mk"], sets["fr"])
    assert ctx["mu"] == "spread" and ctx["lam"] == lab.IND_LAM and (sc is None or (sc["mu"] == "own" and "lam" not in sc))
    ctx = {k: v for k, v in ctx.items() if k not in ("cs_desk", "q_regime", "hv", "cs", "wreg")}                                    # 표류만 견준다(ρ_v·c̃ 는 아래 따로)
    o, o35 = lab.extend78(base, P, ctx), lab35.extend35(base, P, ctx)
    nomu = lab.extend78(base, P, {k: v for k, v in ctx.items() if k not in ("cs_desk", "q_regime", "q_pow", "q_cap", "q_pow_up", "q_lo_frac", "q_hi_frac", "mu", "lam", "hv", "cs", "cs_pow", "wreg")})
    assert np.allclose(nomu["FP"], o35["FP"], atol=1e-6, equal_nan=True)                           # μ 를 바꾸지 않으면 35판과 같다
    assert np.allclose(lab.extend78(base, P, dict(ctx, mu="own"))["FP"], o35["FP"], atol=1e-6, equal_nan=True)   # "own"(종목)이면 35판과 같다
    l2 = {k: v for k, v in ctx.items() if k != "lam"}
    assert np.allclose(lab.extend78(base, P, l2)["FP"], lab37.extend37(base, P, l2)["FP"], atol=1e-6, equal_nan=True)   # 배율이 없으면(2) 37판과 같다
    assert np.allclose(o["FP"], lab37.extend37(base, P, ctx)["FP"], atol=1e-6, equal_nan=True)    # 업종 배율 2 = 37판
    l3 = dict(ctx, lam=3.0)
    assert np.allclose(lab.extend78(base, P, l3)["FP"], lab38.extend38(base, P, l3)["FP"], atol=1e-6, equal_nan=True)   # ρ_v 가 없으면 38판과 같다
    om = dict(ctx, mu="median")
    assert np.allclose(lab.extend78(base, P, om)["FP"], lab36.extend36(base, P, om)["FP"], atol=1e-6, equal_nan=True)   # "median" 이면 36판과 같다
    assert np.allclose(o["sigma_r"], o35["sigma_r"], equal_nan=True)                                 # 폭은 35판과 같다
    e = lab.I_DD
    q6 = o["FQ"][:, lab.I_V6].astype(float)
    mu = lab.drift_spread(q6, P["date"], lam=lab.IND_LAM)
    assert np.array_equal(o["regime"]["mu"], mu, equal_nan=True)
    pr = lab.mix_dd(mu, o["sigma_r"])
    ff = np.isfinite(pr) & np.isfinite(o["FP"][:, lab.I_V6, :, e])
    assert ff.any() and np.allclose(pr[ff], o["FP"][:, lab.I_REG78, :, e][ff], atol=1e-6)
    assert np.abs(o["FP"][:, lab.I_REG78, :, e][ff] - o35["FP"][:, lab35.I_REG35, :, e][ff]).max() > 1e-4   # 실제로 바뀐다
    keep = [i for i in range(o["FP"].shape[-1]) if i != e]
    assert np.array_equal(o["FP"][:, :, :, keep], o35["FP"][:, :, :, keep], equal_nan=True)         # 낙폭 밖 칸은 그대로
    assert np.array_equal(o["FP"][:, lab.I_V6], o35["FP"][:, lab35.I_V6], equal_nan=True)            # 6판 성분은 자기 μ 그대로
    k = int(np.flatnonzero(ff[:, 1] & np.isfinite(o["sigma_r"][:, 1]))[-1])
    rel = lab.rel_skew(q6, P["date"])[k]
    _, p78 = lab.reg_live(o["FQ"][k, lab.I_V6], o["FP"][k, lab.I_V6], ctx["w"][k], ctx["kt"][k], down="rel", rel=rel, mu=mu[k])
    assert np.allclose(p78, o["FP"][k, lab.I_V78], atol=1e-6, equal_nan=True)
    eras = [("A", "1990-01-01", "2010-12-31"), ("B", "2011-01-01", "2030-12-31")]
    fx = lab.regime_stats78(P, o, eras, "2030-12-31")
    assert any(0 < d["mu_moved"] <= 1 and d["mu_gap"] > 0 for d in fx.values())


def test_asset_hist_sigma_matches_market_formula():
    idx = pd.bdate_range("2000-01-03", periods=400)
    rng = np.random.default_rng(3)
    ret = pd.DataFrame({"a": rng.normal(0, 0.01, 400), "b": rng.normal(0, 0.02, 400)}, index=idx)
    date = np.array([idx[300], idx[350], idx[10], idx[399]], dtype="datetime64[ns]")
    asset = np.array([0, 0, 1, 1])
    sh = lab.asset_hist_sigma(ret, ["a", "b"], asset, date)
    ref = lab.market_hist_sigma(np.log1p(ret["a"]).cumsum(), date[:2])
    assert np.allclose(sh[:2], ref) and np.isnan(sh[2]) and np.isfinite(sh[3])                       # 252일 창이 차기 전은 nan
    assert sh[3] > 1.5 * sh[1]                                                                       # 변동성이 두 배인 자산
    assert np.isnan(lab.asset_hist_sigma(ret, ["a", "zz"], np.array([1]), date[:1])).all() and np.isnan(lab.asset_hist_sigma(None, ["a"], asset, date)).all()


def test_vol_rel_is_relative_clipped_square_root():
    q = np.zeros((7, lab.H, 5))
    k = lab.HORIZONS.index(63)
    z = lab.L10.Z90
    q[:, :, 0], q[:, :, 4] = -0.1 * z, 0.1 * z                                                        # 63일 대칭 폭 0.1
    sh = np.array([1.0, 1.0, 1.0, 1.0, 4.0, 0.1, 1.0]) * 0.1 / np.sqrt(63)
    d = np.array(["2000-01-03"] * 6 + ["2000-02-01"], dtype="datetime64[ns]")
    assert np.allclose(lab.sigma_of(q)[:, k], 0.1)
    r = lab.vol_rel(q, sh, d)
    assert np.allclose(r[:4], 1.0) and np.isclose(r[4], np.sqrt(2.0)) and np.isclose(r[5], np.sqrt(0.5)) and r[6] == 1.0   # 2 · 0.5 로 자른 뒤 제곱근; 그날 1점뿐이면 1
    sh2 = sh.copy()
    sh2[2:6] = np.nan
    assert np.allclose(lab.vol_rel(q, sh2, d), 1.0)                                                  # 아는 점 REL_MIN 개 미만이면 1
    assert np.allclose(lab.vol_rel(q, sh, d, pw=1.0)[4:6], [2.0, 0.5])


def test_vol_rel_changes_only_regime_width(sets):
    s = sets["stock"]
    P = s["base"]
    walks = {t: lab.walk_one(s[t], t) for t in lab6.walk_tags("stock")}
    base = lab6.merge6("stock", walks)
    ctx = {k: v for k, v in run.industry_ctx(s, sets["fr"], sets["mk"]).items() if k not in ("cs_desk", "q_regime", "cs", "wreg")}
    ctx["hv"] = lab.asset_hist_sigma(sets["fr"]["ind"], list(P["names"]), P["asset"], P["date"])     # 39판 ρ_v(40판 ctx 에는 없음)
    assert np.isfinite(ctx["hv"]).any() and "hv" not in run.industry_ctx(s, sets["fr"], sets["mk"])
    o = lab.extend78(base, P, ctx)
    o0 = lab.extend78(base, P, {k: v for k, v in ctx.items() if k != "hv"})
    q6 = o["FQ"][:, lab.I_V6].astype(float)
    hv = lab.vol_rel(q6, ctx["hv"], P["date"])
    assert np.array_equal(o["regime"]["hv"], hv) and (hv != 1.0).any() and ((hv >= np.sqrt(0.5) - 1e-12) & (hv <= np.sqrt(2.0) + 1e-12)).all()
    f = np.isfinite(o["sigma_r"]) & np.isfinite(o0["sigma_r"])
    assert f.any() and np.allclose(o["sigma_r"][f], (o0["sigma_r"] * hv[:, None])[f])              # 폭만 ρ_v 배
    e = lab.I_DD
    keep = [i for i in range(o["FP"].shape[-1]) if i != e]
    assert np.array_equal(o["FP"][:, :, :, keep], o0["FP"][:, :, :, keep], equal_nan=True)          # 낙폭 밖 칸은 그대로
    assert np.array_equal(o["FP"][:, lab.I_V6], o0["FP"][:, lab.I_V6], equal_nan=True)              # 6판 성분은 그대로
    assert np.abs(np.nan_to_num(o["FP"][:, lab.I_REG78, :, e] - o0["FP"][:, lab.I_REG78, :, e])).max() > 1e-4   # 실제로 바뀐다
    k = int(np.flatnonzero(np.isfinite(o["sigma_r"][:, 1]) & (hv != 1.0))[-1])
    rel = lab.rel_skew(q6, P["date"])[k]
    mu = lab.drift_spread(q6, P["date"], lam=lab.IND_LAM)
    _, p78 = lab.reg_live(o["FQ"][k, lab.I_V6], o["FP"][k, lab.I_V6], ctx["w"][k], ctx["kt"][k], down="rel", rel=rel, mu=mu[k], hv=hv[k])
    assert np.allclose(p78, o["FP"][k, lab.I_V78], atol=1e-6, equal_nan=True)
    eras = [("A", "1990-01-01", "2010-12-31"), ("B", "2011-01-01", "2030-12-31")]
    fx = lab.regime_stats78(P, o, eras, "2030-12-31")
    assert any(d["hv"] is not None and (d["hv_hi"] > 0 or d["hv_lo"] > 0) for d in fx.values())


def test_credit_ratio_is_relative_to_trailing_median():
    idx = pd.bdate_range("2000-01-03", periods=900)
    c = pd.Series(2.0, index=idx)
    c.iloc[700:] = 3.0
    c.iloc[800:] = 9.0
    date = np.array([idx[500], idx[650], idx[705], idx[850], idx[899] + pd.Timedelta(days=5), idx[899] + pd.Timedelta(days=30)], dtype="datetime64[ns]")
    r = lab.credit_ratio(c, date)
    assert np.isnan(r[0]) and np.isclose(r[1], 1.0) and np.isclose(r[2], 1.5) and np.isclose(r[3], 2.0)   # 600일 전은 모름; 3/2; 9/2 → 2 로 자름
    assert np.isclose(r[4], 2.0) and np.isnan(r[5])                                                   # 10일 안 가장 최근 값; 넘으면 모름
    assert np.isnan(lab.credit_ratio(None, date)).all()
    k = lab.credit_kappa(np.array([[1.0, 1.8], [1.0, 0.6]]), np.array([4.0, np.nan]))
    assert np.allclose(k, [[2.0, 2.0], [1.0, 0.6]])                                                    # 4 배 → 2 로 자름; 모르면 κ 그대로
    c2 = np.array([1.44, 0.64, np.nan])
    kap = np.ones((3, 2))
    assert np.allclose(lab.credit_kappa(kap, c2), [[1.44, 1.44], [0.64, 0.64], [1.0, 1.0]])           # 지수 1(기본값, 41판)
    assert np.allclose(lab.credit_kappa(kap, c2, pw=2.0), [[2.0, 2.0], [0.5, 0.5], [1.0, 1.0]])         # 42판 종목 지수 2: 2.07 → 2, 0.41 → 0.5 로 자름
    assert np.allclose(lab.credit_kappa(kap, c2, pw=1.5), [[1.728, 1.728], [0.512, 0.512], [1.0, 1.0]])  # 42판 업종 지수 1.5
    assert np.allclose(lab.credit_kappa(kap, c2), lab41.credit_kappa(kap, c2))                          # 지수 1 이면 41판
    assert np.allclose(lab.credit_kappa(kap, c2, pw=0.5), lab40.credit_kappa(kap, c2))                  # 지수 0.5 면 40판


def test_credit_window_is_per_layer_and_matches_v47_v44():
    idx = pd.bdate_range("2000-01-03", periods=1200)
    c = pd.Series(2.0, index=idx)
    c.iloc[900:] = 3.0                                                                                 # 300일 이어진 높은 스프레드
    date = np.array([idx[910], idx[1199], idx[300], idx[650]], dtype="datetime64[ns]")
    ri, rs = lab.credit_ratio(c, date, lab.CS_WIN, lab.CS_MIN), lab.credit_ratio(c, date, lab.CS_WIN_STK, lab.CS_MIN_STK)
    assert np.array_equal(ri, lab47.credit_ratio(c, date), equal_nan=True) and np.array_equal(rs, lab44.credit_ratio(c, date), equal_nan=True)
    assert np.array_equal(lab.credit_ratio(c, date), ri, equal_nan=True)                               # 창을 주지 않으면 업종 창(756일)
    assert np.isclose(ri[1], 1.5) and np.isclose(rs[1], 1.0) and np.isnan(ri[2]) and np.isclose(rs[2], 1.0)   # 1년 넘게 이어지면 업종만 높게; 업종은 600일이 차야 안다
    x = pd.Series(np.exp(np.random.default_rng(0).normal(0, 0.05, 1500)).cumprod() * 2.0, index=pd.bdate_range("2001-01-01", periods=1500))
    d = x.index[800:].to_numpy()
    for wn, mn in ((756, 600), (252, 200), (63, 50)):
        assert np.allclose(lab.credit_ratio(x, d, wn, mn), np.clip(x.iloc[800:].to_numpy() / x.rolling(wn, min_periods=mn).median().shift(1).iloc[800:].to_numpy(), 0.5, 2.0))


def test_term_mult_flags_inversion_within_trailing_year():
    idx = pd.bdate_range("1995-01-02", periods=1000)
    t = pd.Series(1.0, index=idx)
    t.iloc[400:410] = -0.2                                                                             # 열흘 역전
    date = np.array([idx[100], idx[399], idx[405], idx[409 + 251], idx[409 + 252], idx[999]], dtype="datetime64[ns]")
    g = lab.term_mult(t, date, steep=False)
    assert np.allclose(g, [1.0, 1.0, 1.2, 1.2, 1.0, 1.0])                                              # 200일 전은 모름(1); 역전 뒤 252일 동안 1.2(같은 날 포함), 그 뒤 1
    assert np.allclose(lab.term_mult(None, date), 1.0) and np.allclose(lab.term_mult(t.iloc[:0], date), 1.0)
    assert np.allclose(lab.term_mult(t, date, mult=1.5, steep=False), [1.0, 1.0, 1.5, 1.5, 1.0, 1.0])
    late = np.array([idx[-1] + pd.Timedelta(days=30)], dtype="datetime64[ns]")
    assert np.allclose(lab.term_mult(t, late), 1.0) and np.allclose(lab.term_mult(t.iloc[:405], np.array([idx[404] + pd.Timedelta(days=3)], dtype="datetime64[ns]"), steep=False), 1.2)   # 10일 넘게 묵으면 모름, 안이면 가장 최근 값
    cs = np.array([1.5, np.nan, 1.8])
    kap = lab.credit_kappa(np.ones((3, 2)), cs * np.array([1.2, 1.2, 1.2]))
    assert np.allclose(kap, [[1.8, 1.8], [1.0, 1.0], [2.0, 2.0]])                                       # c̃ 를 모르면 g 도 쓰지 않는다; 2 로 자름


def test_term_mult_steep_needs_curve_back_above_zero():
    idx = pd.bdate_range("1995-01-02", periods=1000)
    t = pd.Series(1.0, index=idx)
    t.iloc[400:410] = -0.2                                                                             # 열흘 역전
    date = np.array([idx[399], idx[405], idx[410], idx[409 + 251], idx[409 + 252]], dtype="datetime64[ns]")
    assert np.allclose(lab.term_mult(t, date), [1.0, 1.0, 1.2, 1.2, 1.0])                              # 역전 중에는 1, 다시 0 이상이면 1.2(직전 252일 안 역전), 그 뒤 1
    assert np.allclose(lab.term_mult(t, date, steep=False), [1.0, 1.2, 1.2, 1.2, 1.0])                 # 50·51판 규칙
    t0 = t.copy()
    t0.iloc[408] = 0.0
    assert lab.term_mult(t0, np.array([idx[408]], dtype="datetime64[ns]"))[0] == 1.2                    # 0 은 역전이 아니다(그날 값 ≥ 0)
    g, g0 = lab.term_mult(t, idx.values), lab.term_mult(t, idx.values, steep=False)
    assert ((g == 1.0) | (g == g0)).all() and (g0 > g).sum() == 10                                      # 52판 g 가 걸리는 날은 50판에도 걸리고, 빠지는 날은 역전 열흘뿐


def test_credit_kappa_changes_only_regime_width(sets):
    s = sets["stock"]
    P = s["base"]
    walks = {t: lab.walk_one(s[t], t) for t in lab6.walk_tags("stock")}
    base = lab6.merge6("stock", walks)
    ctx = {k: v for k, v in run.industry_ctx(s, sets["fr"], sets["mk"]).items() if k not in ("wreg", "q_regime")}        # 신용 배율만 본다(무게는 아래 따로)
    sc = run.stock_ctx(s, True, sets["mk"], sets["fr"])
    assert "hv" not in ctx and np.isfinite(ctx["cs"]).any() and (sc is None or ("hv" not in sc and np.isfinite(sc["cs"]).any()))
    cs = lab.credit_ratio(sets["fr"]["cs"], P["date"]) * lab.term_mult(sets["fr"]["ts"], P["date"], mult=lab.TS_MULT_IND)
    assert np.array_equal(cs, lab.credit_ratio(sets["fr"]["cs"], P["date"]) * lab.term_mult(sets["fr"]["ts"], P["date"], mult=lab.TS_MULT_IND), equal_nan=True) and ((cs[np.isfinite(cs)] >= 0.5) & (cs[np.isfinite(cs)] <= 2.0)).all()   # 63판 업종 = 56판 c̃
    assert np.array_equal(ctx["cs_desk"], lab.ip_cs(lab.credit_ratio(sets["fr"]["cs"], P["date"]) * lab.term_mult(sets["fr"]["ts"], P["date"], mult=lab.TS_MULT_IND), lab.calm_mult(lab.trend_down(sets["fr"]["mlp"], P["date"]), 1.0 / 1.05)), equal_nan=True)   # 64판 업종 = 56판 c̃ 에 1/1.05
    cs = lab.credit_ratio(sets["fr"]["cs"], P["date"]) * lab.term_mult(sets["fr"]["ts"], P["date"], mult=lab.TS_MULT_IND)
    assert np.array_equal(ctx["cs"], lab.ip_cs(cs, lab.calm_mult(lab.trend_down(sets["fr"]["mlp"], P["date"]), lab.MKT_CALM_IND)), equal_nan=True)   # 65판 업종 = 56판 c̃ 에 1/1.1
    cs = ctx["cs"]                                                                                     # 아래는 실제로 쓰는 c̃_eff
    o = lab.extend78(base, P, ctx)
    o0 = lab.extend78(base, P, {k: v for k, v in ctx.items() if k not in ("cs_desk", "q_regime", "cs", "wreg")})
    assert np.allclose(o0["FP"], lab39.extend39(base, P, {k: v for k, v in ctx.items() if k not in ("cs_desk", "q_regime", "cs", "wreg")})["FP"], atol=1e-6, equal_nan=True)   # c̃ 가 없으면 39판(ρ_v 없이)과 같다
    assert np.array_equal(o["regime"]["cs"], cs, equal_nan=True)
    assert ctx["cs_pow"] == 1.0 and (sc is None or sc["cs_pow"] == 1.0)                                # 44판: 두 층 지수 1(41판)
    o41 = lab41.extend41(base, P, ctx)
    assert np.allclose(o["FP"][:, :, :, [i for i in range(o["FP"].shape[-1]) if i != lab.I_DD]], o41["FP"][:, :, :, [i for i in range(o41["FP"].shape[-1]) if i != lab.I_DD]], equal_nan=True)   # 낙폭 밖은 41판과 같다
    assert np.allclose(o["FP"], o41["FP"], atol=1e-6, equal_nan=True)                               # 무게가 없으면(0.5) 41판과 같다
    assert np.allclose(lab.extend78(base, P, dict(ctx, cs_pow=2.0))["FP"], lab42.extend42(base, P, dict(ctx, cs_pow=2.0))["FP"], atol=1e-6, equal_nan=True)   # 지수 2 는 42판 종목과 같다
    kap = lab.credit_kappa(lab.fill_kappa(ctx["kt"]), cs, ctx["cs_pow"])
    q6 = o["FQ"][:, lab.I_V6].astype(float)
    rel = lab.rel_skew(q6, P["date"])
    sr = lab.regime_sigma(lab.anchor34(q6, "rel", rel), ctx["w"], kap)
    known = np.isfinite(o["FP"][:, lab.I_V6, :, lab.I_DD])
    assert np.allclose(o["sigma_r"], np.where(known, sr, np.nan), equal_nan=True)
    same = ~np.isfinite(cs) | np.isclose(cs, 1.0)
    assert np.allclose(o["sigma_r"][same], o0["sigma_r"][same], equal_nan=True)                       # c̃ 를 모르거나 1 이면 그대로
    e = lab.I_DD
    keep = [i for i in range(o["FP"].shape[-1]) if i != e]
    assert np.array_equal(o["FP"][:, :, :, keep], o0["FP"][:, :, :, keep], equal_nan=True)          # 낙폭 밖 칸은 그대로
    assert np.array_equal(o["FP"][:, lab.I_V6], o0["FP"][:, lab.I_V6], equal_nan=True)              # 6판 성분은 그대로
    assert np.abs(np.nan_to_num(o["FP"][:, lab.I_REG78, :, e] - o0["FP"][:, lab.I_REG78, :, e])).max() > 1e-4   # 실제로 바뀐다
    k = int(np.flatnonzero(np.isfinite(o["sigma_r"][:, 1]) & np.isfinite(cs) & ~np.isclose(cs, 1.0))[-1])
    mu = lab.drift_spread(q6, P["date"], lam=lab.IND_LAM)
    _, p78 = lab.reg_live(o["FQ"][k, lab.I_V6], o["FP"][k, lab.I_V6], ctx["w"][k], ctx["kt"][k], down="rel", rel=rel[k], mu=mu[k], cs=cs[k], pw=ctx["cs_pow"])   # 무게 0.5(ctx 에서 뺐음)
    assert np.allclose(p78, o["FP"][k, lab.I_V78], atol=1e-6, equal_nan=True)
    eras = [("A", "1990-01-01", "2010-12-31"), ("B", "2011-01-01", "2030-12-31")]
    fx = lab.regime_stats78(P, o, eras, "2030-12-31")
    assert any(d["cs_share"] and d["cs_share"] > 0 and d["cs"] is not None for d in fx.values())


def test_reg_weight_changes_only_pooled_drawdown(sets):
    s = sets["stock"]
    P = s["base"]
    walks = {t: lab.walk_one(s[t], t) for t in lab6.walk_tags("stock")}
    base = lab6.merge6("stock", walks)
    ctx = run.industry_ctx(s, sets["fr"], sets["mk"])
    assert ctx["wreg"] == 0.65
    o = lab.extend78(base, P, ctx)
    now = {k: v for k, v in ctx.items() if k not in ("wreg", "q_regime")}
    o1 = lab.extend78(base, P, now)
    assert np.allclose(o1["FP"], lab41.extend41(base, P, now)["FP"], atol=1e-6, equal_nan=True)     # 무게가 없으면 41판
    assert np.allclose(lab.extend78(base, P, dict(now, wreg=0.5))["FP"], o1["FP"], atol=1e-6, equal_nan=True)   # 0.5 = 41판
    e = lab.I_DD
    assert np.array_equal(o["FP"][:, lab.I_REG78], o1["FP"][:, lab.I_REG78], equal_nan=True)        # 이론값 자체는 그대로
    assert np.array_equal(o["sigma_r"], o1["sigma_r"], equal_nan=True)
    keep = [i for i in range(o["FP"].shape[-1]) if i != e]
    assert np.array_equal(o["FP"][:, :, :, keep], o1["FP"][:, :, :, keep], equal_nan=True)          # 낙폭 밖 칸은 그대로
    fp6 = o["FP"][:, lab.I_V6, :, e].astype(float)
    pr = o["FP"][:, lab.I_REG78, :, e].astype(float)
    assert np.allclose(o["FP"][:, lab.I_V78, :, e], lab.pool_dd(fp6, pr, np.isfinite(o["sigma_r"]), 0.65), atol=1e-6, equal_nan=True)
    assert np.abs(np.nan_to_num(o["FP"][:, lab.I_V78, :, e] - o1["FP"][:, lab.I_V78, :, e])).max() > 1e-5   # 실제로 바뀐다
    assert o["regime"]["wreg"] == 0.65 and o1["regime"]["wreg"] == 0.5
    k = int(np.flatnonzero(np.isfinite(o["sigma_r"][:, 1]))[-1])
    q6 = o["FQ"][:, lab.I_V6].astype(float)
    rel = lab.rel_skew(q6, P["date"])
    mu = lab.drift_spread(q6, P["date"], lam=lab.IND_LAM)
    _, p78 = lab.reg_live(o["FQ"][k, lab.I_V6], o["FP"][k, lab.I_V6], ctx["w"][k], ctx["kt"][k], down="rel", rel=rel[k], mu=mu[k], cs=ctx["cs"][k], pw=ctx["cs_pow"], wreg=ctx["wreg"])
    assert np.allclose(p78, o["FP"][k, lab.I_V78], atol=1e-6, equal_nan=True)


def _same_ctx(a, b):
    return set(a) == set(b) and all((np.array_equal(a[k], b[k], equal_nan=True) if isinstance(a[k], np.ndarray) else a[k] == b[k]) for k in a)


def test_ip_mult_needs_yoy_decline_known_two_months_later():
    ip = pd.Series([100.0] * 12 + [99.0, 101.0], index=pd.date_range("2000-01-01", periods=14, freq="MS"))   # 2001-01 은 1년 전보다 낮고 2001-02 는 높다
    d = np.array(["2001-02-28", "2001-03-01", "2001-03-31", "2001-04-01", "2001-06-02", "2001-06-03"], dtype="datetime64[D]")
    h = lab.ip_mult(ip, d, mult=lab.IP_MULT_STK)                                                   # 55판: 기본 배율(업종) = 1 — 종목 배율로 본다
    assert h.tolist() == [1.0, 1.2, 1.2, 1.0, 1.0, 1.0]                                               # 2001-01 값은 03-01 부터, 2001-02 값(오름)은 04-01 부터, 62일 넘으면 1
    assert lab.ip_mult(ip, d, mult=1.5)[1] == 1.5 and lab.ip_mult(None, d).tolist() == [1.0] * 6
    assert lab.ip_mult(ip.iloc[:13], np.array(["2001-05-02", "2001-05-03"], dtype="datetime64[D]"), mult=lab.IP_MULT_STK).tolist() == [1.2, 1.0]   # 알게 된 날(03-01)에서 62일까지
    assert lab.ip_mult(ip.iloc[:12], d).tolist() == [1.0] * 6                                       # 12개월 전 값을 모르면 1
    assert lab.ip_mult(ip, np.array(["2000-12-31"], dtype="datetime64[D]")).tolist() == [1.0]       # 1년 변화를 아직 모름
    c = np.array([np.nan, 1.1, np.nan, 0.9])
    out = lab.ip_cs(c, np.array([1.0, 1.0, 1.2, 1.2]))
    assert np.isnan(out[0]) and out[1] == 1.1 and abs(out[2] - 1.2) < 1e-12 and abs(out[3] - 1.08) < 1e-12   # h = 1 이면 그대로(모르면 모름), h > 1 이면 모름도 1·h


def test_beta_is_regression_slope_and_never_looks_ahead():
    idx = pd.bdate_range("2000-01-03", periods=600)
    rng = np.random.default_rng(5)
    rm = pd.Series(rng.normal(0, 0.01, len(idx)), index=idx)
    mlp = rm.cumsum()
    ind = pd.DataFrame({"hi": np.expm1(1.5 * rm + rng.normal(0, 0.002, len(idx))), "lo": np.expm1(0.5 * rm + rng.normal(0, 0.002, len(idx)))}, index=idx)
    asset = np.array([0, 0, 1, 1])
    date = np.array([idx[100], idx[450], idx[100], idx[450]]).astype("datetime64[D]")
    b = lab.beta_inputs(ind, mlp, ["hi", "lo"], asset, date)
    assert np.isnan(b[0]) and np.isnan(b[2]) and abs(b[1] - 1.5) < 0.05 and abs(b[3] - 0.5) < 0.05        # 200일 전에는 모름
    ind2 = ind.copy()
    ind2.iloc[451:] = 0.5                                                                             # 기준일 뒤 자료를 바꿔도 같다
    assert np.allclose(lab.beta_inputs(ind2, mlp, ["hi", "lo"], asset, date), b, equal_nan=True)
    w = lab.share_inputs(ind, mlp, ["hi", "lo"], asset, date)
    assert np.allclose(w[[1, 3]], [0.98, 0.86], atol=0.03)                                            # β 와 w 는 같은 창
    assert lab.beta_inputs(None, mlp, ["hi"], asset, date).shape == (4,)


def test_trend_down_reads_spy_against_its_200_day_mean():
    idx = pd.bdate_range("2000-01-03", periods=260)
    x = pd.Series(np.r_[np.linspace(0.0, 1.0, 230), np.linspace(1.0, 0.6, 30)], index=idx)          # 오르다 마지막 30일 빠짐
    d = np.array([idx[150], idx[210], idx[-1], idx[-1] + pd.Timedelta(days=12), idx[0] - pd.Timedelta(days=1)]).astype("datetime64[ns]")
    td = lab.trend_down(x, d)
    assert np.isnan(td[0]) and td[1] == 0.0 and td[2] == 1.0 and np.isnan(td[3]) and np.isnan(td[4])  # 200일 전 모름 · 위 · 아래 · 묵음 · 앞
    k = 240
    assert td[2] == float(x.iloc[-1] < x.iloc[-200:].mean()) and lab.trend_down(x, np.array([idx[k]]).astype("datetime64[ns]"))[0] == float(x.iloc[k] < x.iloc[k - 199:k + 1].mean())
    assert np.isnan(lab.trend_down(None, d)).all() and lab.trend_down(x, d, win=100, min_n=100)[0] == 0.0


def test_trend_confirm_keeps_h_only_when_trend_is_down():
    h = np.array([1.0, 1.2, 1.2, 1.2])
    td = np.array([1.0, 1.0, 0.0, np.nan])
    assert lab.trend_confirm(h, td).tolist() == [1.0, 1.2, 1.0, 1.0]                                   # 꺼진 날 1, 꺾인 날 h, 위·모르면 1


def test_confirm_mult_keeps_h_only_when_credit_is_wide():
    h = np.array([1.0, 1.2, 1.2, 1.2, 1.2])
    c = np.array([1.3, 1.3, 1.0, 0.9, np.nan])
    assert lab.confirm_mult(h, c).tolist() == [1.0, 1.2, 1.2, 1.0, 1.0]                               # 꺼진 날 1, 문턱 포함, 좁으면·모르면 1
    assert lab.confirm_mult(h, c, cut=1.31).tolist() == [1.0] * 5


def test_beta_mult_splits_h_by_beta():
    h = np.array([1.0, 1.2, 1.2, 1.2, 1.0])
    b = np.array([1.5, 1.5, 0.7, np.nan, 0.7])
    assert lab.beta_mult(h, b, low=lab.IP_LOW_IND).tolist() == [1.0, 1.2, 1.0 / 1.2, 1.0, 1.0]           # 꺼진 날·β 모름은 1
    assert lab.beta_mult(h, b, low=lab.IP_LOW_STK).tolist() == [1.0, 1.2, 1.0, 1.0, 1.0]
    assert lab.beta_mult(np.array([1.2]), np.array([1.0]))[0] == 1.2                                    # 문턱 포함
    out = lab.ip_cs(np.array([np.nan, 1.2]), np.array([1.0 / 1.2, 1.0 / 1.2]))
    assert abs(out[0] - 1.0 / 1.2) < 1e-12 and abs(out[1] - 1.0) < 1e-12                               # h < 1 도 모르는 c̃ 는 1·h


def test_sahm_mult_needs_rule_and_rise_known_two_months_later():
    sm = pd.Series([0.1, 0.2, 0.3, 0.6, 0.7, 0.6, 0.5], index=pd.date_range("2000-01-01", periods=7, freq="MS"))   # 04·05 월 켜짐(≥ 0.5·석 달 전보다 큼), 06 월 0.6 > 03 월 0.3 켜짐, 07 월 0.5 < 04 월 0.6 꺼짐
    d = np.array(["2000-05-31", "2000-06-01", "2000-08-01", "2000-09-01", "2000-10-31", "2000-11-01"], dtype="datetime64[D]")
    assert lab.sahm_mult(sm, d, mult=1.2).tolist() == [1.0, 1.2, 1.2, 1.0, 1.0, 1.0]                          # 04 월 값은 06-01 부터, 07 월(꺼짐)은 09-01 부터
    assert lab.sahm_mult(sm.iloc[:6], np.array(["2000-10-02", "2000-10-03"], dtype="datetime64[D]"), mult=1.2).tolist() == [1.2, 1.0]   # 06 월 값(08-01)에서 62·63일 — 62일까지, 그 뒤 1
    assert lab.sahm_mult(sm, d, mult=1.5)[1] == 1.5 and lab.sahm_mult(None, d).tolist() == [1.0] * 6
    assert lab.sahm_mult(sm.iloc[:3], d).tolist() == [1.0] * 6 and lab.sahm_mult(pd.Series([0.9, 0.9, 0.9, 0.9], index=pd.date_range("2000-01-01", periods=4, freq="MS")), d[:2]).tolist() == [1.0, 1.0]   # 문턱 아래 · 오르지 않으면 1


def test_own_trend_and_mult():
    d = pd.bdate_range("2000-01-03", periods=600)
    up, dn = pd.Series(0.001, index=d), pd.Series(0.001, index=d)
    dn.iloc[400:] = -0.004                                                                             # 400 일째부터 떨어짐
    ret = pd.DataFrame({"A": up, "B": dn})
    ret.iloc[100:110, 0] = np.nan                                                                      # 빈 날은 건너뜀
    asset = np.array([0, 0, 1, 1, 1, 0])
    date = np.array([d[150], d[599], d[350], d[599], d[599] + pd.Timedelta(days=30), d[599]], dtype="datetime64[ns]")
    ot = lab.own_trend(ret, ["A", "B"], asset, date)
    assert np.isnan(ot[0]) and ot[1] == 0.0 and ot[2] == 0.0 and ot[3] == 1.0 and np.isnan(ot[4]) and ot[5] == 0.0   # 150일째는 창이 모자람, 30일 묵으면 모름
    lp = np.log1p(dn).cumsum()
    assert np.array_equal(ot[asset == 1], lab.trend_down(lp, date[asset == 1]), equal_nan=True)        # 시장 추세와 같은 규칙
    assert np.isnan(lab.own_trend(ret, ["X", "B"], asset, date)[asset == 0]).all() and np.isnan(lab.own_trend(None, ["A"], asset, date)).all()
    tau = lab.own_mult(np.array([1.0, 0.0, np.nan]))
    assert np.allclose(tau, [1.1, 1 / 1.1, 1.0])
    assert np.allclose(lab.ip_cs(np.array([1.2, np.nan, 0.9]), tau), [1.32, 1 / 1.1, 0.9])            # c̃ 를 모르면 1 · τ, τ = 1 이면 그대로


def test_calm_mult():
    q = lab.calm_mult(np.array([0.0, 1.0, np.nan]))
    assert np.allclose(q, [1 / 1.1, 1.0, 1.0]) and np.allclose(lab64.calm_mult(np.array([0.0, 1.0, np.nan])), [1 / 1.05, 1.0, 1.0])


def test_v78_stock_lower_power_and_desk_is_v77(sets):
    s = sets["stock"]
    P = s["base"]
    walks = {t: lab.walk_one(s[t], t) for t in lab6.walk_tags("stock")}
    base = lab6.merge6("stock", walks)
    ci, cip = run.industry_ctx(s, sets["fr"], sets["mk"]), run77.industry_ctx(s, sets["fr"], sets["mk"])
    cs, csp = run.stock_ctx(s, True, sets["mk"], sets["fr"]), run77.stock_ctx(s, True, sets["mk"], sets["fr"])
    assert (cs["q_pow"], cs["q_hi_frac"]) == (2.0, 0.0) and (csp["q_pow"], csp["q_hi_frac"]) == (1.5, 0.0)
    assert _same_ctx(ci, cip) and _same_ctx({k: x for k, x in cs.items() if k != "q_pow"}, {k: x for k, x in csp.items() if k != "q_pow"})   # 국면 입력은 77판 그대로
    for c, cp, layer in ((ci, cip, "industry"), (cs, csp, "stock")):
        o = lab.extend78(base, P, dict(c, q_pow=lab.QW_POW_IND_NARROW if layer == "industry" else lab.QW_POW_STK_LO))
        op = lab77.extend77(base, P, cp)
        for k in ("FP", "FQ", "LB", "LQ"):
            assert np.array_equal(o[k], op[k], equal_nan=True), k                                       # 판단판 비교 = 77판 계산
        o1 = lab.extend78(base, P, c)
        for k in ("FP", "LB"):
            assert np.array_equal(o1[k], o[k], equal_nan=True), k                                       # 확률은 77판 그대로
        if layer == "industry":
            for k in ("FQ", "LQ"):
                assert np.array_equal(o1[k], op[k], equal_nan=True), k                                  # 업종은 77판과 같다
            continue
        assert np.allclose(o1["qscale"], op["qscale"] ** (2.0 / 1.5), equal_nan=True)                  # 종목 s = min(r, 1) ** 2
        q6 = o["FQ"][:, lab.I_V6].astype(float)
        fq = o1["FQ"][:, lab.I_V78].astype(float)
        ok = np.isfinite(q6).all(axis=(1, 2))
        s1 = o1["qscale"][ok][..., None]
        assert np.allclose(fq[ok][..., :2] - q6[ok][..., 2:3], (q6[ok][..., :2] - q6[ok][..., 2:3]) * s1, atol=1e-5)   # 아래쪽은 s 배
        assert np.allclose(fq[ok][..., 2:], q6[ok][..., 2:], atol=1e-6)                                  # 중앙값·위쪽은 6판 그대로
        assert (np.diff(fq[ok], axis=-1) >= -1e-6).all()
        lq = np.stack([lab.V.pinball(P["RET"][:, hi], fq[:, hi]) for hi in range(lab.H)], axis=1)
        assert np.allclose(o1["LQ"][:, lab.I_V78], lq, equal_nan=True)                                   # 손실은 새 분위수의 핀볼
    dc = lab.desk_cells78(P, o, [("S", str(P["date"][0])[:10], str(P["date"][-1])[:10])], "2100-01-01", 0.05, ["63:dd15", "63:q"])
    assert set(dc) == {"63:dd15", "63:q"}
    assert not hasattr(run, "market_ctx")                                                             # 시장 층은 10판 그대로


def test_regime_quantiles_asym_and_qside_summary():
    q = np.array([[[-0.2, -0.1, 0.0, 0.1, 0.2]]])
    out = lab.regime_quantiles_asym(q, np.array([[0.5]]), np.array([[0.8]]))
    assert np.allclose(out[0, 0], [-0.16, -0.08, 0.0, 0.05, 0.1])                                      # 아래쪽 0.8 배, 위쪽 0.5 배
    assert np.array_equal(lab.regime_quantiles_asym(q, np.array([[np.nan]]), np.array([[0.0]])), q)     # 모르거나 0 이하이면 그대로
    n = 4
    P = {"date": np.array(["2000-01-03"] * n, dtype="datetime64[ns]"), "END": np.array([["2000-04-03"] * 4] * n, dtype="datetime64[ns]")}
    y = np.array([0.0, 0.0, 0.0, 0.0])
    f10 = np.tile([-0.2, -0.1, 0.0, 0.1, 0.2], (n, 1))
    fd = np.tile([-0.1, -0.05, 0.0, 0.05, 0.1], (n, 1))
    fc = np.tile([-0.2, -0.1, 0.0, 0.05, 0.1], (n, 1))
    res = run.qside_summary(P, y, fc, fd, f10, np.array([0.5, 0.5, 1.5, 1.5]), np.array([True] * n))
    assert res["all"]["n"] == 4 and res["calm"]["n"] == 2 and res["rough"]["n"] == 2
    assert res["calm"]["lower"]["cand_vs_v10"] == 0.0 and abs(res["calm"]["lower"]["desk_vs_v10"] - 0.5) < 1e-9   # 아래쪽: 후보 = 10판, 판단판은 반 손실
    assert abs(res["calm"]["upper"]["cand_vs_desk"]) < 1e-12 and abs(res["calm"]["upper"]["cand_vs_v10"] - 0.5) < 1e-9


def test_qloss_summary_splits_rough_and_calm():
    n = 6
    P = {"date": np.array(["2000-01-03"] * n, dtype="datetime64[ns]"), "END": np.array([["2000-04-03"] * 4] * n, dtype="datetime64[ns]")}
    lc = np.array([1.0, 1.0, 2.0, 2.0, 3.0, np.nan])
    l10 = np.array([2.0, 2.0, 2.0, 2.0, 3.0, 1.0])
    ld = np.array([1.5, 1.5, 2.0, 2.0, 3.0, 1.0])
    r = np.array([1.5, 1.2, 0.8, 0.9, np.nan, 1.0])
    known = np.array([True, True, True, True, False, True])
    res = run.qloss_summary(P, lc, l10, ld, r, known)
    assert res["all"]["n"] == 5 and res["rough"]["n"] == 2 and res["calm"]["n"] == 2 and res["unknown"]["n"] == 1
    assert abs(res["rough"]["cand_vs_v10"] - 0.5) < 1e-9 and abs(res["rough"]["desk_vs_v10"] - 0.25) < 1e-9 and abs(res["rough"]["cand_vs_desk"] - 1 / 3) < 1e-6
    assert res["calm"]["cand_vs_v10"] == 0.0 and res["unknown"]["cand_vs_desk"] == 0.0


def test_q_ratio_and_regime_quantiles():
    assert lab.QW_POW == lab.QW_POW_DESK == lab68.QW_POW == 0.5 and lab.QW_POW_IND == lab69.QW_POW == 1.0 and lab.QW_CAP_IND == 1.0 and lab.QW_POW_UP_STK == 1.0 and lab.QW_CAP_STK == 1.0 and lab.QW_POW_STK == 1.0 and lab.QW_POW_IND_NARROW == 1.5 and lab.QW_LO_FRAC == 0.5 and lab.QW_HI_FRAC_STK == 0.0 and lab.QW_POW_STK_LO == 1.5 and lab.QW_POW_STK_LO2 == 2.0 and lab.TAUS == (0.1, 0.25, 0.5, 0.75, 0.9)
    w = np.array([0.5, 0.0, np.nan, 1.0])
    kap = np.array([[2.0, 1.0], [3.0, 3.0], [2.0, 2.0], [0.5, np.nan]])
    r = lab.q_ratio(w, kap)
    assert np.allclose(r, [[np.sqrt(2.5), 1.0], [1.0, 1.0], [1.0, 1.0], [0.5, 1.0]])                    # √(w·κ² + 1 − w), 모르면 1
    q = np.array([[[-0.2, -0.1, 0.01, 0.1, 0.2], [-0.3, -0.15, 0.02, 0.15, 0.3]]])
    s = np.array([[2.0, 1.0]])
    out = lab.regime_quantiles(q, s)
    assert np.allclose(out[0, 0], 0.01 + 2.0 * (q[0, 0] - 0.01)) and np.array_equal(out[0, 1], q[0, 1])   # 중앙값 둘레로 폭만, s = 1 이면 그대로
    assert np.array_equal(lab.regime_quantiles(q, np.array([[np.nan, 0.0]])), q)                         # 모르거나 0 이하이면 그대로
    qn = q.copy()
    qn[0, 0, 0] = np.nan
    assert np.isnan(lab.regime_quantiles(qn, s)[0, 0, 0]) and np.isfinite(lab.regime_quantiles(qn, s)[0, 0, 1:]).all()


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


def test_tail_scales_keep_variance_and_set_kurtosis():
    lo, hi = lab.tail_scales()
    w = lab.TAIL_PI
    assert lo.shape == hi.shape == (lab.H,) and (lo > 0).all() and (lo < 1).all() and (hi > 1).all()
    assert np.allclose((1 - w) * lo ** 2 + w * hi ** 2, 1.0)                                          # 평균 분산 1
    kurt = 3 * ((1 - w) * lo ** 4 + w * hi ** 4) - 3
    assert np.allclose(kurt, 1.5 * np.sqrt(21 / np.asarray(lab.HORIZONS, float)))                      # 초과 첨도 1.5·√(21/h)
    lo32, hi32 = lab32.tail_scales()
    assert np.isclose(lo[0], lo32[0]) and np.isclose(hi[0], hi32[0]) and (hi[1:] > hi32[1:]).all()       # 21일은 32판과 같고 긴 기간은 꼬리가 더 두껍다
    assert np.isclose(lab.match_scale()[0], lab32.match_scale()[0]) and (lab.match_scale()[1:] > lab32.match_scale()[1:]).all()
    assert np.all(np.diff(hi) < 0) and np.all(np.diff(lo) > 0)                                        # 긴 기간일수록 정규에 가깝다


def test_pool_dd_logit_average_and_fallbacks():
    p6 = np.array([[0.2, 0.1, np.nan, 0.3], [0.2, 0.1, 0.4, np.nan]])
    pr = np.array([[0.05, 0.4, 0.5, np.nan], [0.05, 0.4, 0.5, np.nan]])
    use = np.array([[True] * 4, [False] * 4])
    out = lab.pool_dd(p6, pr, use)
    lg = lambda a, b: 1 / (1 + np.exp(-(0.5 * np.log(a / (1 - a)) + 0.5 * np.log(b / (1 - b)))))
    assert np.isclose(out[0, 0], lg(0.2, 0.05)) and np.isclose(out[0, 1], lg(0.1, 0.4))
    assert np.isclose(out[0, 2], max(lg(0.1, 0.4), 0.5)) and np.isclose(out[0, 3], max(out[0, 2], 0.3))   # 한쪽만 알면 그쪽, 누적 최댓값
    assert np.allclose(out[1], lab10.v10_dd(p6[1], pr[1]), equal_nan=True)                                # 국면 입력이 없으면 10판
    assert out[0, 0] < 0.5 * (0.2 + 0.05)                                                                # 크게 다르면 작은 쪽으로
    assert np.allclose(lab.pool_dd(np.array([0.0, 1.0]), np.array([0.0, 1.0]), np.array([True, True])), [lab.POOL_EPS, 1 - lab.POOL_EPS])
    lw = lambda a, b, w: 1 / (1 + np.exp(-((1 - w) * np.log(a / (1 - a)) + w * np.log(b / (1 - b)))))
    o9 = lab.pool_dd(p6, pr, use, 0.9)                                                                     # 44판: REG 무게
    assert np.isclose(o9[0, 0], lw(0.2, 0.05, 0.9)) and np.isclose(o9[0, 1], max(lw(0.2, 0.05, 0.9), lw(0.1, 0.4, 0.9)))
    assert np.allclose(o9[1], out[1], equal_nan=True)                                                     # 국면 입력이 없는 점은 무게와 무관(10판)
    assert np.allclose(lab.pool_dd(p6, pr, use, 0.5), out, equal_nan=True) and np.allclose(lab.pool_dd(p6[:1, :2], pr[:1, :2], use[:1, :2], 1.0), [[0.05, 0.4]])


def test_match_scale_restores_normal_decile_width():
    lo, hi = lab.tail_scales()
    assert np.isclose(lo[0], lab30.tail_scales()[0][0]) and not np.allclose(lo[1:], lab30.tail_scales()[0][1:])   # 21일만 30판 혼합 그대로
    a = lab.match_scale()
    w, z = lab.TAIL_PI, lab.L10.Z90
    v = (1 - w) * lab.L10._ncdf(z / (a * lo)) + w * lab.L10._ncdf(z / (a * hi))
    assert np.allclose(v, 0.9, atol=1e-9)                                                             # 혼합의 0.9 분위수 = z0.9
    assert (a > 1).all() and np.all(np.diff(a) < 0) and a[0] < 1.1                                   # 넓히고, 긴 기간일수록 1 에 가깝다
    ml, mh = lab.matched_scales()
    assert np.allclose(ml, a * lo) and np.allclose(mh, a * hi)


def test_mix_dd_is_weighted_barrier_and_fattens_deep_tail():
    lo, hi = lab.matched_scales()
    mu = np.zeros((3, lab.H))
    sig = np.array([[0.04] * lab.H, [0.10] * lab.H, [np.nan] * lab.H])
    p = lab.mix_dd(mu, sig)
    want = 0.8 * lab.factor_dd(mu, sig * lo) + 0.2 * lab.factor_dd(mu, sig * hi)
    assert np.allclose(p, want, equal_nan=True) and np.isnan(p[2]).all()
    k21 = lab.HORIZONS.index(21)
    assert p[0, k21] > 1.3 * lab.factor_dd(mu, sig)[0, k21]                                          # 깊은 문턱(15% ≈ 4σ)에서 오른다
    assert ((p[:2] >= 0) & (p[:2] <= 1)).all()
    assert (p[:2] >= lab30.mix_dd(mu, sig)[:2]).all()                                                 # 분위수 맞춤은 30판보다 넓다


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
    assert a["propose_switch"] and a["prefer_v78_over_v10"] and (a["n_pass"], a["n_pass_v10"], a["n_judged"]) == (4, 4, 8)
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", -0.006, 0.0, "FAIL")})["propose_switch"]
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, -0.006, "FAIL")})["prefer_v78_over_v10"]
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, 0.0, "BEATS_V1")})["prefer_v78_over_v10"]
    zero = {k: dict(x, skill_vs_v10=0.0) for k, x in v.items()}
    assert not run.switch_advice(zero)["prefer_v78_over_v10"]                                      # 10판과 똑같으면 권하지 않는다(평균 > 0)


def test_auto_switch_compares_with_desk_in_same_run():
    v = {f"K{i}": _verdict() | {"layer": "stock", "cell": f"c{i}"} for i in range(4)} | {f"F{i}": _verdict("FAIL", 0.0, 0.0, "FAIL") for i in range(4)}
    a = run.switch_advice(v)
    assert a["prefer_v78_over_v10"] and a["mean_skill_vs_v10_desk"] is None and not a["beats_desk"] and not a["auto_switch"]     # 판단판을 모르면 바꾸지 않는다
    a = run.switch_advice(v, {"stock": {f"c{i}": {"vs_v10": {"skill": 0.0005}} for i in range(4)}})
    assert a["beats_desk"] and a["auto_switch"] and a["stop_layers"] == [] and abs(a["mean_skill_vs_v10_desk"] - 0.00025) < 1e-12 and a["desk_study"] == "desk-engine-v77"
    a = run.switch_advice(v, {"stock": {"c0": {"vs_v10": {"skill": 0.0014}}}})                                   # 없는 칸은 그 열쇠 값(판단판과 같음)
    assert a["stop_layers"] == ["stock"] and not a["auto_switch"]                                                # 한 칸이 판단판보다 0.0003 넘게 나쁨
    assert not run.switch_advice(v, {"stock": {f"c{i}": {"vs_v10": {"skill": 0.002}} for i in range(4)}})["beats_desk"]
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, -0.006, "FAIL")}, {"stock": {}})["auto_switch"]   # 권함이 없으면 바꾸지 않는다
    desk = {"stock": {f"c{i}": {"vs_v10": {"skill": 0.0005}} for i in range(4)}}
    ho = lambda x: {f"c{i}": {"skill_vs_v10": x} for i in range(4)}                                    # noqa: E731
    a = run.switch_advice(v, desk, {"stock": (ho(0.010), ho(0.012))})
    assert a["auto_switch"] and a["holdout_stop_layers"] == []                                          # 표본 밖 0.002 안쪽으로 나쁨은 괜찮다
    a = run.switch_advice(v, desk, {"stock": (ho(0.010), ho(0.0121))})
    assert a["beats_desk"] and a["holdout_stop_layers"] == ["stock"] and not a["auto_switch"]            # 0.002 넘게 나쁘면 멈춤
    a = run.switch_advice(v, desk, {"stock": (ho(0.010), None)})
    assert a["auto_switch"] and a["holdout_stop_layers"] == []                                          # 판단판 표본 밖을 모르면 멈추지 않는다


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
    om = lab.extend78(lab6.merge6("market", walks), s_mkt["base"])
    ind = pd.DataFrame({k: np.expm1(lp.diff()) for k, lp in assets.items()})
    fr = {"mlp": m, "ind": ind}
    fr["cs"] = run.credit_spread(True, fr)
    fr["ts"] = run.term_spread(True, fr)
    fr["ip"] = run.industrial_production(True, fr)
    fr["sahm"] = run.sahm_rule(True, fr)
    market = {"mq": {"date": s_mkt["base"]["date"], "q": om["FQ"][:, lab.I_V6].astype(np.float32),
                     "p": om["FP"][:, lab.I_V10, :, lab.I_DD].astype(np.float32)}}
    return {"market": s_mkt, "stock": s_stock, "om": om, "fr": fr, "mk": market}


def test_extend78_changes_only_drawdown_with_regime_inputs(sets):
    """종목 가짜 층을 업종처럼 써서(자산 일 수익 = 업종 표) 국면 경로를 돈다."""
    s = sets["stock"]
    P = s["base"]
    walks = {t: lab.walk_one(s[t], t) for t in lab6.walk_tags("stock")}
    base = lab6.merge6("stock", walks)
    ctx = {k: v for k, v in run.industry_ctx(s, sets["fr"], sets["mk"]).items() if k not in ("cs_desk", "q_regime", "q_pow", "q_cap", "q_pow_up", "q_lo_frac", "q_hi_frac", "mu", "lam", "hv", "cs", "cs_pow", "wreg")}      # 35판까지와 견줄 때는 자기 μ·ρ_v·c̃ 없음
    assert ctx.pop("down") == "rel"                                                                  # 34판 업종 ctx — 아래는 대칭 바탕 경로(33판과 같음)
    assert set(ctx) == {"w", "kt", "kr", "ks"} and np.isfinite(ctx["w"]).any()
    assert np.array_equal(ctx["kt"], lab.combine_ratio(ctx["kr"], ctx["ks"]), equal_nan=True) and np.isfinite(ctx["ks"]).any() and ((ctx["w"][np.isfinite(ctx["w"])] >= 0) & (ctx["w"][np.isfinite(ctx["w"])] <= 1)).all()
    same = np.isin(P["date"], sets["mk"]["mq"]["date"])
    assert same.any() and (~same).any() and np.isnan(ctx["kt"][~same]).all()                      # 같은 기준일이 없으면 배율 없음
    o = lab.extend78(base, P, ctx)
    o22 = lab22.extend22(base, P, dict(ctx, kt=lab.fill_kappa(ctx["kt"])))
    k63 = lab.HORIZONS.index(63)
    assert np.array_equal(o["sigma_r"][:, k63], o22["sigma_r"][:, k63], equal_nan=True)                # 업종 63일은 22판과 같다
    q6 = o["FQ"][:, lab.I_V6].astype(float)
    known = np.isfinite(o["FP"][:, lab.I_V6, :, lab.I_DD])
    assert np.allclose(o["sigma_r"], np.where(known, lab.regime_sigma(lab.sigma_anchor63(q6), ctx["w"], lab.fill_kappa(ctx["kt"])), np.nan), equal_nan=True)
    ref = lab10.extend10(base, P)
    for key in ("FQ", "FP", "LQ", "LB"):
        assert o[key].shape[1] == lab.M78 and np.array_equal(o[key][:, :lab10.M10], ref[key], equal_nan=True)
    e = lab.I_DD
    for i in (lab.I_REG78, lab.I_V78):
        assert np.array_equal(o["FQ"][:, i], o["FQ"][:, lab.I_V6], equal_nan=True)
        assert np.array_equal(np.delete(o["FP"][:, i], e, axis=2), np.delete(o["FP"][:, lab.I_V6], e, axis=2), equal_nan=True)
    fp6 = o["FP"][:, lab.I_V6, :, e].astype(float)
    pr, pb = o["FP"][:, lab.I_REG78, :, e].astype(float), o["FP"][:, lab.I_BAR10, :, e].astype(float)
    assert np.allclose(o["FP"][:, lab.I_V78, :, e], lab.pool_dd(fp6, pr, np.isfinite(o["sigma_r"])), atol=1e-6, equal_nan=True)
    o32 = lab32.extend32(base, P, dict(ctx, kt=lab.fill_kappa(ctx["kt"])))
    assert np.array_equal(o["FP"][:, lab.I_REG78, 0], o32["FP"][:, lab32.I_REG32, 0], equal_nan=True)    # 21일은 32판과 같다(첨도 같음)
    assert np.array_equal(o["FP"][:, lab.I_V78, 0], o32["FP"][:, lab32.I_V32, 0], equal_nan=True)
    assert not np.allclose(o["FP"][:, lab.I_REG78, 1:, e], o32["FP"][:, lab32.I_REG32, 1:, e], equal_nan=True)
    o27 = lab27.extend27(base, P, dict(ctx, kt=lab.fill_kappa(ctx["kt"])))
    assert np.array_equal(o["sigma_r"], o27["sigma_r"], equal_nan=True)                                # 폭은 27판 그대로
    ff = np.isfinite(o["sigma_r"])
    assert np.allclose(pr[ff], lab.mix_dd(q6[:, :, 2], o["sigma_r"])[ff], atol=1e-6)                  # 식만 혼합
    assert not np.allclose(pr[ff], o27["FP"][:, lab27.I_REG27, :, e][ff])
    o30 = lab30.extend30(base, P, dict(ctx, kt=lab.fill_kappa(ctx["kt"])))
    o34f = lab34.extend34(base, P, dict(ctx, kt=lab.fill_kappa(ctx["kt"])))
    assert np.allclose(pr[ff], o34f["FP"][:, lab34.I_REG34, :, e][ff], atol=1e-6)                     # κ 를 1 로 채워 넘긴 34판과 같다
    nor = ~np.isfinite(o["sigma_r"])
    assert np.allclose(pr[nor], pb[nor], equal_nan=True)                                            # 입력을 모르면 BAR10
    f = np.isfinite(o["sigma_r"])
    one = f & np.isclose(ctx["kt"], 1.0)
    one[:, [i for i in range(lab.H) if i != k63]] = False
    assert np.allclose(pr[one], lab.mix_dd(q6[:, :, 2], lab.sigma_of(q6))[one], atol=1e-6)   # 63일 k̃ = 1 이면 BAR10 폭의 혼합 식
    moved = f & ~np.isclose(ctx["kt"], 1.0) & (ctx["w"][:, None] > 0.05)
    assert moved.any() and not np.allclose(pr[moved], pb[moved])
    eras = [("S1", "2000-01-01", "2004-12-31"), ("S2", "2005-01-01", "2030-12-31")]
    fx = lab.regime_stats78(P, o, eras, "2030-01-01")
    assert set(fx["63"]) >= {"n", "regime_share", "w", "kt", "kt_hi", "kt_lo", "sigma_r", "sigma_v6", "realized", "down_ratio", "ks_share", "kr", "ks", "ks_hi", "ks_lo", "corr_kr_ks", "by_era"} and fx["63"]["regime_share"] == 1.0 and 0 <= fx["63"]["kt_share"] < 1
    dd = lab.dd_stats78(P, o, eras, "2030-01-01")
    assert set(dd["63"]) >= {"rate", "V6", "BAR10", "REG78", "V10", "V78", "by_era"}
    k = int(np.flatnonzero(moved[:, 1])[-1])
    prl, p78 = lab.reg_live(o["FQ"][k, lab.I_V6], o["FP"][k, lab.I_V6], ctx["w"][k], ctx["kt"][k])
    assert np.allclose(p78, o["FP"][k, lab.I_V78], atol=1e-6, equal_nan=True) and np.allclose(prl, pr[k], atol=1e-6, equal_nan=True)
    _, p10 = lab10.v10_live(o["FQ"][k, lab.I_V6], o["FP"][k, lab.I_V6])
    assert np.allclose(lab.reg_live(o["FQ"][k, lab.I_V6], o["FP"][k, lab.I_V6], np.nan, ctx["kt"][k])[1], p10, equal_nan=True)


def test_rel_skew_is_same_day_relative_and_clipped():
    k = lab.HORIZONS.index(63)
    def q(lo):   # 63일 분위수 [q0.1, q0.25, q0.5, q0.75, q0.9], 대칭 폭 0.1·z0.9 기준
        z = lab.L10.Z90
        out = np.tile(np.array([-0.1 * z, -0.05, 0.0, 0.05, 0.1 * z]), (lab.H, 1))
        out[k, 0] = -lo * z
        out[k, 4] = (0.2 - lo) * z
        return out
    lows = [0.10, 0.11, 0.12, 0.09, 0.10, 0.10]
    qs = np.stack([q(x) for x in lows] + [q(0.10), q(0.12)])
    dates = np.array(["2000-01-03"] * 6 + ["2000-02-01"] * 2, dtype="datetime64[D]")
    rel = lab.rel_skew(qs, dates)
    rho = np.array(lows) / 0.10
    assert np.allclose(rel[:6], rho / np.median(rho)) and np.isclose(np.median(rel[:6]), 1.0)   # 같은 날 중앙값으로 나눔
    assert np.allclose(rel[6:], 1.0)                                                             # 그날 REL_MIN 개 미만이면 1
    bad = qs.copy()
    bad[0, k] = np.nan
    assert lab.rel_skew(bad, dates)[0] == 1.0                                                    # ρ 를 모르면 1
    far = qs.copy()
    far[1, k, 0], far[1, k, 4] = -0.5 * lab.L10.Z90, -0.3 * lab.L10.Z90
    assert lab.rel_skew(far, dates)[1] == lab.K_HI                                               # 자름
    a = lab.anchor34(qs, "rel", rel)
    assert np.allclose(a, lab.sigma_anchor63(qs, False) * rel[:, None])
    assert np.allclose(lab.anchor34(qs, True), lab.sigma_anchor63(qs, True)) and np.allclose(lab.anchor34(qs, False), lab.sigma_anchor63(qs, False))


def test_industry_ctx_rel_changes_only_regime_width(sets):
    s = sets["stock"]                                     # 가짜 층(업종 ctx 를 붙여 본다 — 아래 down 시험과 같은 방식)
    P = s["base"]
    walks = {t: lab.walk_one(s[t], t) for t in lab6.walk_tags("stock")}
    base = lab6.merge6("stock", walks)
    ctx = {k: v for k, v in run.industry_ctx(s, sets["fr"], sets["mk"]).items() if k not in ("cs_desk", "q_regime", "q_pow", "q_cap", "q_pow_up", "q_lo_frac", "q_hi_frac", "mu", "lam", "hv", "cs", "cs_pow", "wreg")}      # 35판까지와 견줄 때는 자기 μ·ρ_v·c̃ 없음
    assert ctx["down"] == "rel"
    o = lab.extend78(base, P, ctx)
    q6 = o["FQ"][:, lab.I_V6].astype(float)
    rel = lab.rel_skew(q6, P["date"])
    want = lab.regime_sigma(lab.sigma_anchor63(q6, False) * rel[:, None], ctx["w"], lab.fill_kappa(ctx["kt"]))
    known = np.isfinite(o["FP"][:, lab.I_V6, :, lab.I_DD])
    assert np.allclose(o["sigma_r"], np.where(known, want, np.nan), equal_nan=True) and o["regime"]["down"] is False
    assert np.allclose(o["regime"]["rel"], rel)
    o33 = lab33.extend33(base, P, {k: (lab.fill_kappa(v) if k == "kt" else v) for k, v in ctx.items() if k != "down"})
    same = np.isclose(rel, 1.0)
    assert np.allclose(o["FP"][same][:, lab.I_REG78], o33["FP"][same][:, lab33.I_REG33], atol=1e-6, equal_nan=True)   # ρ_rel = 1 이면 33판과 같다
    f = np.isfinite(o["sigma_r"][:, 1])
    k = int(np.flatnonzero(f)[-1])
    prl, p78 = lab.reg_live(o["FQ"][k, lab.I_V6], o["FP"][k, lab.I_V6], ctx["w"][k], ctx["kt"][k], down="rel", rel=rel[k])
    assert np.allclose(p78, o["FP"][k, lab.I_V78], atol=1e-6, equal_nan=True)


def test_down_ctx_uses_downside_half_width(sets):
    s = sets["stock"]
    P = s["base"]
    walks = {t: lab.walk_one(s[t], t) for t in lab6.walk_tags("stock")}
    base = lab6.merge6("stock", walks)
    ctx = {k: v for k, v in run.industry_ctx(s, sets["fr"], sets["mk"]).items() if k not in ("cs_desk", "q_regime", "q_pow", "q_cap", "q_pow_up", "q_lo_frac", "q_hi_frac", "mu", "lam", "hv", "cs", "cs_pow", "wreg")}      # 35판까지와 견줄 때는 자기 μ·ρ_v·c̃ 없음
    o = lab.extend78(base, P, dict(ctx, down=True))
    q6 = o["FQ"][:, lab.I_V6].astype(float)
    want = lab.regime_sigma(lab.sigma_anchor63(q6, down=True), ctx["w"], lab.fill_kappa(ctx["kt"]))
    known = np.isfinite(o["FP"][:, lab.I_V6, :, lab.I_DD])
    assert np.allclose(o["sigma_r"], np.where(known, want, np.nan), equal_nan=True) and o["regime"]["down"] is True
    e = lab.I_DD
    pr, pb = o["FP"][:, lab.I_REG78, :, e].astype(float), o["FP"][:, lab.I_BAR10, :, e].astype(float)
    assert np.allclose(pr[~np.isfinite(o["sigma_r"])], pb[~np.isfinite(o["sigma_r"])], equal_nan=True)   # 입력을 모르면 BAR10(대칭)
    f = np.isfinite(o["sigma_r"])
    assert np.allclose(pr[f], lab.mix_dd(q6[:, :, 2], o["sigma_r"])[f], atol=1e-6)
    k = int(np.flatnonzero(f[:, 1])[-1])
    prl, p78 = lab.reg_live(o["FQ"][k, lab.I_V6], o["FP"][k, lab.I_V6], ctx["w"][k], ctx["kt"][k], down=True)
    assert np.allclose(p78, o["FP"][k, lab.I_V78], atol=1e-6, equal_nan=True) and np.allclose(prl, pr[k], atol=1e-6, equal_nan=True)
    eras = [("S1", "2000-01-01", "2004-12-31"), ("S2", "2005-01-01", "2030-12-31")]
    fx = lab.regime_stats78(P, o, eras, "2030-01-01")
    assert fx["63"]["down_ratio"] is not None and fx["63"]["down_ratio"] > 0
    assert math.isclose(fx["63"]["base_ratio"], fx["63"]["down_ratio"], rel_tol=1e-3)                  # 63일은 같다
    assert all(fx[h]["base_ratio"] > 0 for h in fx)


def test_stock_ctx_uses_latest_market_origin(sets, monkeypatch):
    m, assets = t6._panel()
    monkeypatch.setattr(run, "stock_returns", lambda smoke, names: (pd.DataFrame({k: np.expm1(assets[k].diff()) for k in names}), m))
    s = sets["stock"]
    P = s["base"]
    ctx = run.stock_ctx(s, True, sets["mk"], sets["fr"])
    assert set(ctx) == {"w", "kt", "kr", "ks", "down", "mu", "cs", "cs_desk", "cs_pow", "wreg", "q_regime", "q_pow", "q_cap", "q_hi_frac"} and ctx["q_hi_frac"] == 0.0 and ctx["q_pow"] == 2.0 and ctx["q_cap"] == 1.0 and ctx["cs_pow"] == 1.0 and ctx["wreg"] == 0.9 and ctx["down"] is True and ctx["mu"] == "own" and np.isfinite(ctx["w"]).any() and np.isfinite(ctx["kt"]).any()
    md, kt = lab.market_ratio(sets["mk"]["mq"]["date"], sets["mk"]["mq"]["q"], sets["fr"]["mlp"])
    _, ks = lab.market_tail_ratio(sets["mk"]["mq"]["date"], sets["mk"]["mq"]["q"], sets["mk"]["mq"]["p"])
    assert np.array_equal(ctx["kr"], lab.ratio_asof(P["date"], md, kt), equal_nan=True)
    assert np.array_equal(ctx["kt"], lab.combine_ratio(ctx["kr"], lab.ratio_asof(P["date"], md, ks)), equal_nan=True)
    assert run.stock_ctx(None, True, sets["mk"], sets["fr"]) is None and run.stock_ctx(s, True, None, sets["fr"]) is None
    monkeypatch.setattr(run, "stock_returns", lambda smoke, names: (None, None))
    assert run.stock_ctx(s, True, sets["mk"], sets["fr"]) is None


def test_extend78_without_regime_equals_v10(sets):
    o = sets["om"]
    assert np.array_equal(o["FP"][:, lab.I_V78], o["FP"][:, lab.I_V10], equal_nan=True)
    assert np.array_equal(o["FP"][:, lab.I_REG78], o["FP"][:, lab.I_BAR10], equal_nan=True) and o["regime"] is None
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
    d = tmp_path_factory.mktemp("v78") / "run"                                 # 걸음 공용 캐시(d 의 부모)를 다른 시험 파일과 나누지 않는다
    d.mkdir()
    walk0, ext0 = lab.walk_one, lab.extend78
    try:
        def flaky(out, P, ctx=None):
            if len(P["names"]) > 1:
                raise KeyboardInterrupt
            return ext0(out, P, ctx)

        mp.setattr(lab, "extend78", flaky)
        with pytest.raises(KeyboardInterrupt):
            run.main(["--smoke", "--out", str(d / "o0"), "--checkpoint", str(d / "c")])
        saved = sorted(p.name for p in (d / "c").iterdir())
        mp.setattr(lab, "extend78", ext0)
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
    assert "prefer_v78_over_v10" in res["switch_advice"] and res["layers"]["industry"] is None and "auto_switch" in res["switch_advice"]
    assert res["desk"]["study"] == "desk-engine-v77" and set(res["desk"]["cells"]) == {"stock"} and set(res["desk"]["cells"]["stock"]) == {"63:q", "63:dd15", "63:beat"}
    assert "mean_skill_vs_v10_desk" in res["switch_advice"]
    rg = res["layers"]["stock"]["regime"]
    assert rg["63"]["regime_share"] > 0.2 and 0 < rg["63"]["w"] <= 1 and set(res["layers"]["stock"]["dd"]) == {str(h) for h in lab.HORIZONS}
    cs = json.loads((out / "cells_stock.json").read_text(encoding="utf-8"))
    c = cs["cells"]["63:dd15"]
    assert set(c) >= {nm for nm, _, _ in lab.COMPARES} | {"expert_skill"} and set(c["expert_skill"]) == set(lab.MODELS78[1:])
    for k in ("63:beat", "63:up"):
        assert cs["cells"][k]["vs_v10"]["skill"] in (0.0, None)                                     # 낙폭·분위수 밖 칸은 10판 그대로
    assert res["layers"]["stock"]["qscale"]["cover80"]["63"]["all"]["n"] > 0 and "wreg" not in res["layers"]["stock"]
    qsd = res["layers"]["stock"]["qside"]
    assert qsd["all"]["n"] > 0 and set(qsd["all"]) == {"n", "lower", "upper"}                          # 75판: 쪽별 핀볼(보고만)
    ql = res["layers"]["stock"]["qloss"]
    assert ql["all"]["n"] > 0 and set(ql) <= {"all", "rough", "calm", "unknown"} and "cand_vs_desk" in ql["all"]               # 71판: 핀볼 진단(보고만)
    sp = res["data"]["stock_points"]
    assert sp["n"] == sum(sp["by_asset"].values()) and sp["n_assets"] == len(sp["by_asset"]) > 0                  # 69판: 종목별 점 개수(보고)
    cm = json.loads((out / "cells_market.json").read_text(encoding="utf-8"))
    assert cm["cells"]["63:dd15"]["vs_v10"]["skill"] in (0.0, None)                                  # 시장 층은 10판 그대로
    assert res["now"] and all(len(r["p_v10"]) == 3 for r in res["now"]["rows"])
    rep = (out / "REPORT.md").read_text(encoding="utf-8")
    assert "스모크" in rep and "## 판정 (V78 대 1판)" in rep and "REG78 대 BAR10" in rep and "10판보다 78판을 권하는 기준" in rep and "아래쪽(q0.1·q0.25)·위쪽" in rep and "핀볼 기량(보고만" in rep and "분위수 폭 배율 s" in rep and "80% 구간 적중" in rep and "{lab." not in rep and "지금 판단판(desk-engine-v77" in rep and "업종·종목 시장 평온 배율 q" in rep and "실업 배율 s" in rep and "실물 배율 h" in rep and "다시 가팔라짐" in rep and "바탕/대칭" in rep and "로짓 평균" in rep and "√(21/h)" in rep and "ρ_rel" in rep and "κ = 1" in rep and "표류 μ = 업종 m + 2" in rep and "신용 스프레드" in rep and "c̃" in rep and "종목 자기 μ" in rep and "k̃*" in rep and "아래/대칭" in rep and "평가 불가" in rep
    assert len(res["limits"]) == len(run.LIMITS) and "일흔여덟 번째" in res["limits"][0]
    for name in ("results.json", "model.json", "cells_market.json", "cells_stock.json"):
        assert (out / name).stat().st_size < 256 * 1024, name
    for name in ("results.json", "model.json", "REPORT.md", "cells_stock.json", "cells_market.json", "library_stock.csv"):
        assert (out / name).read_bytes() == (d / "o3" / name).read_bytes(), name
    assert sorted(p.name for p in (d / "c").iterdir()) == ["layer_market.pkl", "layer_stock.pkl", "walk_seconds.json"]


def test_small_model_has_regime_rule(small):
    d, _, m, assets, lv = small
    model = json.loads((d / "o" / "model.json").read_text(encoding="utf-8"))
    assert set(model["layers"]) == {"market", "stock"} and model["dd_rule"]["mix"] == lab10.MIX and model["tail_rule"]["weight_high"] == 0.2 and model["tail_rule"]["excess_kurtosis_21d"] == 1.5 and len(model["tail_rule"]["c_low"]) == lab.H and len(model["tail_rule"]["match"]) == lab.H and "logit" in model["dd_rule"]["pool"] and "sqrt" in model["tail_rule"]["kurtosis"] and "rho_rel" in model["regime_rule"]["width_base"]["industry"] and model["regime_rule"]["kappa_unknown"] == 1.0 and "m + 2 * (own - m), stock own" in model["regime_rule"]["drift"] and model["regime_rule"]["drift_lam"] == {"industry": 2.0, "stock": 1.0} and model["regime_rule"]["credit_pow"] == {"industry": 1.0, "stock": 1.0} and model["dd_rule"]["reg_weight"] == {"industry": 0.65, "stock": 0.9} and "BAA10Y" in model["regime_rule"]["credit"] and "industry 756 days" in model["regime_rule"]["credit"] and "stock 252 days" in model["regime_rule"]["credit"] and model["regime_rule"]["credit_series"] == "BAA10Y" and model["regime_rule"]["credit_window"] == {"industry": [756, 600], "stock": [252, 200]} and model["regime_rule"]["term_series"] == "T10Y3M" and model["regime_rule"]["term_rule"] == {"win": [252, 200], "mult": {"industry": 1.0, "stock": 1.2}, "asof": 10, "steep": True} and "T10Y3M" in model["regime_rule"]["term"] and "re-steepened" in model["regime_rule"]["term"]
    rr = model["regime_rule"]
    assert rr["layers"] == ["industry", "stock"] and rr["stock_market"] == "SPY" and "sqrt(h / 63)" in rr["width_base"]["stock"] and "sqrt(h / 63)" in rr["width_base"]["industry"] and rr["anchor_h"] == 63 and "tail_ratio" in rr and rr["implied_bisection"] == [1e-4, 3.0, 60] and "31" in rr["match"]["stock"]
    assert rr["share_window"] == [252, 200] and rr["hist_windows"] == [[21, 15], [252, 200]] and rr["norm_window"] == [60, 24] and rr["k_clip"] == [0.5, 2.0]
    sl = model["layers"]["stock"]
    df = pd.read_csv(d / "o" / sl["library"])
    libs = {t: lab6.library_from_frame6(df, sl[t]["hx"]) for t in ("short", "long")}
    f = lab6.forecast_live6(libs, sl, lab6.latest_state6(assets["A01"], m, lv), None)
    pr, p78 = lab.reg_live(f["q"]["V6"], f["p"]["V6"], 0.6, np.full(lab.H, 1.3), down=True)
    assert np.isfinite(f["q"]["V6"]).all() and np.isfinite(pr).all() and ((p78[:, :2] >= 0) & (p78[:, :2] <= 1)).all()


def test_ledger_has_hypothesis():
    led = json.loads((ROOT / "research" / "frontier" / "hypotheses.json").read_text(encoding="utf-8"))
    hit = [h for h in led["hypotheses"] if h.get("study_id") == STUDY]
    assert len(hit) == 1 and hit[0]["id"] == "H-125" and hit[0]["parent"] == "desk-engine-v77"
    assert [h["status"] for h in led["hypotheses"] if h["id"] in ("H-122", "H-123", "H-124")] == ["failed", "passed", "passed"]
    ids = [h["id"] for h in led["hypotheses"]]
    assert len(ids) == len(set(ids))


def test_walk_cache_key_is_study_free_and_data_sensitive(sets, tmp_path):
    Q = sets["stock"]["base"]
    k = run.walk_cache_key("stock", "base", True, Q)
    assert k == run.walk_cache_key("stock", "base", True, dict(Q)) and k != run.walk_cache_key("stock", "v5", True, Q) and k != run.walk_cache_key("stock", "base", False, Q)
    f = next(x for x in sorted(Q) if isinstance(Q[x], np.ndarray) and Q[x].dtype.kind == "f" and np.isfinite(Q[x]).any())
    a = Q[f].copy()
    a[np.unravel_index(np.flatnonzero(np.isfinite(a))[0], a.shape)] += 1.0
    assert run.walk_cache_key("stock", "base", True, dict(Q, **{f: a})) != k                          # 자료가 한 값이라도 다르면 다른 걸음
    assert run.walk_cache_path(tmp_path / "job" / "checkpoint", "stock", "base") == tmp_path / run.WALK_CACHE / "walk_stock_base.pkl"   # 작업 폴더들 옆
    assert run.walk_cache_path(None, "stock", "base") is None and "STUDY" not in run.walk_cache_key.__doc__
