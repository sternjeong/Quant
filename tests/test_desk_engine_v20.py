"""desk-engine-v20 — 업종 낙폭 확률의 폭을 요인 구조 변동성으로(lab v20)의 성질(요인 입력은 기준일까지의 자료만·b 와 잔차 분산이 회귀와 같음·
같은 기준일 시장 층 폭만 씀·요인 값을 모르면 10판 그대로, V20 은 낙폭만 바뀜, 실시간 경로가 같은 계산), 사전 등록 상수·job.json, 판정·제안 규칙(10판과 견줌),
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
STUDY = "desk-engine-v20"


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
lab = _mod("desk_engine_lab_v20", "research/jobs/desk-engine-lab-v20/lab.py")
run6 = _mod("desk_engine_v6", "research/jobs/desk-engine-v6/run.py")
run19 = _mod("desk_engine_v19", "research/jobs/desk-engine-v19/run.py")
run = _mod("desk_engine_v20", f"research/jobs/{STUDY}/run.py")
t6 = _mod("desk_engine_v6_tests", "tests/test_desk_engine_v6.py")       # 가짜 자료 만들기(_panel·_lvix·_layers)만 빌려 쓴다


def test_constants_and_job_json():
    from core.research_jobs import validate_job

    assert run.FAMILY == run19.FAMILY == run6.FAMILY and run.ALPHA == 0.05 / 8 and run.LABELS == run6.LABELS
    assert (run.JUDGED_END, run.DATA_END) == (run19.JUDGED_END, run19.DATA_END)
    assert (run.SWITCH_MIN_PASS, run.SWITCH_WORST, run.PREFER_WORST_VS_V6) == (run19.SWITCH_MIN_PASS, run19.SWITCH_WORST, run19.PREFER_WORST_VS_V6)
    assert (lab.BETA_WIN, lab.BETA_MIN, lab.RESID_WIN, lab.RESID_MIN) == (252, 200, 63, 45)
    assert lab.MODELS20 == lab10.MODELS10 + ("FAC20", "V20") and (lab.I_V10, lab.I_FAC20, lab.I_V20) == (13, 14, 15)
    data = json.loads((ROOT / "research" / "jobs" / STUDY / "job.json").read_text(encoding="utf-8"))
    job, err = validate_job(data, STUDY, ROOT)
    assert not err and job is not None and data["resumable"] is True and data["max_runs"] >= 300
    assert {"results.json", "REPORT.md", "model.json", "cells_market.json", "cells_industry.json", "cells_stock.json"} <= set(data["outputs"])


# ---------------------------------------------------------------- 요인 입력
def _two():
    rng = np.random.default_rng(1)
    idx = pd.bdate_range("2001-01-01", periods=600)
    rm = rng.normal(0, 0.01, len(idx))
    ra = 1.3 * rm + rng.normal(0, 0.006, len(idx))
    mlp = pd.Series(np.cumsum(rm), index=idx)
    mlp.iloc[0] = 0.0
    ind = pd.DataFrame({"X": np.expm1(ra), "Y": np.expm1(0.5 * rm)}, index=idx)
    return idx, mlp, ind


def test_factor_inputs_match_regression_and_never_look_ahead():
    idx, mlp, ind = _two()
    date = np.array([idx[150], idx[400], idx[599], idx[400]], dtype="datetime64[ns]")
    asset = np.array([0, 0, 0, 1])
    b, se2 = lab.factor_inputs(ind, mlp, ["X", "Y"], asset, date)
    assert np.isnan(b[0]) and np.isnan(se2[0])                                                   # 252일 창에 200일 미만
    rm, ra = mlp.diff(), np.log1p(ind["X"])
    w = slice(400 - 251, 401)
    want_b = np.cov(ra.iloc[w], rm.iloc[w])[0, 1] / rm.iloc[w].var()
    s = slice(400 - 62, 401)
    want_e = (ra.iloc[s] - want_b * rm.iloc[s]).var()
    assert math.isclose(b[1], want_b, rel_tol=1e-9) and math.isclose(se2[1], want_e, rel_tol=1e-9) and 1.1 < b[1] < 1.5
    assert math.isclose(b[3], 0.5, rel_tol=1e-6) and se2[3] < 1e-12                               # 시장과 똑같이 움직이면 잔차 0
    late = ind.copy()
    late.iloc[401:] *= 5.0                                                                          # 기준일 뒤 자료를 바꿔도 그대로
    b2, e2 = lab.factor_inputs(late, mlp, ["X", "Y"], asset[:2], date[:2])
    assert np.allclose(b2, b[:2], equal_nan=True) and np.allclose(e2, se2[:2], equal_nan=True)
    assert np.isnan(lab.factor_inputs(ind, mlp, ["Z"], np.array([0]), date[:1])[0]).all()


def test_market_sigma_needs_the_same_origin():
    md = np.array(["2001-01-02", "2001-02-01"], dtype="datetime64[ns]")
    mq = np.zeros((2, lab.H, 5))
    mq[:, :, 0], mq[:, :, 4] = -0.1, 0.1
    mq[1] *= 2
    d = np.array(["2001-02-01", "2001-01-15", "2001-01-02", "2002-01-01"], dtype="datetime64[ns]")
    sm = lab.market_sigma_at(d, md[::-1].copy(), mq[::-1].copy())
    z = 0.1 / lab.L10.Z90
    assert np.allclose(sm[0], 2 * z) and np.allclose(sm[2], z) and np.isnan(sm[[1, 3]]).all()


def test_factor_dd_is_barrier_with_factor_width():
    b, se2 = np.array([1.2, np.nan]), np.array([1e-4, 1e-4])
    sm = np.full((2, lab.H), 0.08)
    sf = lab.factor_sigma(b, se2, sm)
    assert np.allclose(sf[0], np.sqrt(1.44 * 0.0064 + 1e-4 * np.asarray(lab.HORIZONS))) and np.isnan(sf[1]).all()
    mu = np.full(lab.H, 0.01)
    q = np.stack([mu - lab.L10.Z90 * sf[0], mu, mu, mu, mu + lab.L10.Z90 * sf[0]], axis=-1)
    assert np.allclose(lab.factor_dd(mu, sf[0]), lab.L10.barrier_dd(q))
    assert lab.factor_dd(mu, sf[0])[1] > lab.factor_dd(mu, 0.5 * sf[0])[1]


def _verdict(label="BEATS_V1", skill=0.01, vs10=0.001, v10_label="BEATS_V1"):
    return {"label": label, "skill": skill, "skill_vs_v10": vs10, "skill_vs_v6": 0.0, "v10_label": v10_label, "v6_label": label,
            "v5_label": label, "v3_label": label}


def test_switch_and_prefer_advice_compares_with_v10():
    v = {f"K{i}": _verdict() for i in range(4)} | {f"F{i}": _verdict("FAIL", 0.0, 0.0, "FAIL") for i in range(4)}
    a = run.switch_advice(v)
    assert a["propose_switch"] and a["prefer_v20_over_v10"] and (a["n_pass"], a["n_pass_v10"], a["n_judged"]) == (4, 4, 8)
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", -0.006, 0.0, "FAIL")})["propose_switch"]
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, -0.006, "FAIL")})["prefer_v20_over_v10"]
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, 0.0, "BEATS_V1")})["prefer_v20_over_v10"]
    zero = {k: dict(x, skill_vs_v10=0.0) for k, x in v.items()}
    assert not run.switch_advice(zero)["prefer_v20_over_v10"]                                      # 10판과 똑같으면 권하지 않는다(평균 > 0)


def test_verdicts_read_every_compare_key():
    stub = {"skill": 0.01, "p": 0.001, "grade": "강함", "evaluable": True, "eras": {"A": {"skill": 0.01}, "B": {"skill": 0.02}}}
    cells = {"cells": {cell: {nm: dict(stub) for nm, _, _ in lab.COMPARES} for _, _, cell in run.FAMILY}}
    v = run.verdicts_of({"market": cells, "industry": cells, "stock": cells})
    assert all(x["label"] == "BEATS_V1" and x["v10_label"] == "BEATS_V1" and x["skill_vs_fac"] == 0.01 and x["fac_skill_vs_bar"] == 0.01 for x in v.values())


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
    om = lab.extend20(lab6.merge6("market", walks), s_mkt["base"])
    ind = pd.DataFrame({k: np.expm1(lp.diff()) for k, lp in assets.items()})
    fr = {"mlp": m, "ind": ind}
    market = {"mq": {"date": s_mkt["base"]["date"], "q": om["FQ"][:, lab.I_V6].astype(np.float32)}}
    return {"market": s_mkt, "stock": s_stock, "om": om, "fr": fr, "mk": market}


def test_extend20_changes_only_drawdown_with_factor_inputs(sets):
    """종목 가짜 층을 업종처럼 써서(자산 일 수익 = 업종 표) 요인 경로를 돈다."""
    s = sets["stock"]
    P = s["base"]
    walks = {t: lab.walk_one(s[t], t) for t in lab6.walk_tags("stock")}
    base = lab6.merge6("stock", walks)
    ctx = run.industry_ctx(s, sets["fr"], sets["mk"])
    assert set(ctx) == {"b", "se2", "sig_m"} and np.isfinite(ctx["b"]).any()
    same = np.isin(P["date"], sets["mk"]["mq"]["date"])
    assert same.any() and (~same).any() and np.isnan(ctx["sig_m"][~same]).all()                  # 같은 기준일이 없으면 요인 값 없음
    o = lab.extend20(base, P, ctx)
    ref = lab10.extend10(base, P)
    for key in ("FQ", "FP", "LQ", "LB"):
        assert o[key].shape[1] == lab.M20 and np.array_equal(o[key][:, :lab10.M10], ref[key], equal_nan=True)
    e = lab.I_DD
    for i in (lab.I_FAC20, lab.I_V20):
        assert np.array_equal(o["FQ"][:, i], o["FQ"][:, lab.I_V6], equal_nan=True)
        assert np.array_equal(np.delete(o["FP"][:, i], e, axis=2), np.delete(o["FP"][:, lab.I_V6], e, axis=2), equal_nan=True)
    fp6 = o["FP"][:, lab.I_V6, :, e].astype(float)
    pf, pb = o["FP"][:, lab.I_FAC20, :, e].astype(float), o["FP"][:, lab.I_BAR10, :, e].astype(float)
    assert np.allclose(o["FP"][:, lab.I_V20, :, e], lab10.v10_dd(fp6, pf), atol=1e-6, equal_nan=True)
    nof = ~np.isfinite(o["sigma_f"])
    assert np.allclose(pf[nof], pb[nof], equal_nan=True)                                            # 요인 값을 모르면 BAR10
    f = np.isfinite(o["sigma_f"])
    assert f.any() and not np.allclose(pf[f], pb[f])
    eras = [("S1", "2000-01-01", "2004-12-31"), ("S2", "2005-01-01", "2030-12-31")]
    fx = lab.factor_stats20(P, o, eras, "2030-01-01")
    assert set(fx["63"]) >= {"n", "factor_share", "b", "sigma_f", "sigma_v6", "realized", "by_era"} and 0 < fx["63"]["factor_share"] < 1
    dd = lab.dd_stats20(P, o, eras, "2030-01-01")
    assert set(dd["63"]) >= {"rate", "V6", "BAR10", "FAC20", "V10", "V20", "by_era"}
    k = int(np.flatnonzero(f[:, 1])[-1])
    pfl, p20 = lab.fac_live(o["FQ"][k, lab.I_V6], o["FP"][k, lab.I_V6], ctx["b"][k], ctx["se2"][k], ctx["sig_m"][k])
    assert np.allclose(p20, o["FP"][k, lab.I_V20], atol=1e-6, equal_nan=True) and np.allclose(pfl, pf[k], atol=1e-6, equal_nan=True)
    _, p10 = lab10.v10_live(o["FQ"][k, lab.I_V6], o["FP"][k, lab.I_V6])
    assert np.allclose(lab.fac_live(o["FQ"][k, lab.I_V6], o["FP"][k, lab.I_V6], np.nan, np.nan, ctx["sig_m"][k])[1], p10, equal_nan=True)


def test_extend20_without_factor_equals_v10(sets):
    o = sets["om"]
    assert np.array_equal(o["FP"][:, lab.I_V20], o["FP"][:, lab.I_V10], equal_nan=True)
    assert np.array_equal(o["FP"][:, lab.I_FAC20], o["FP"][:, lab.I_BAR10], equal_nan=True) and o["factor"] is None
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
    d = tmp_path_factory.mktemp("v20")
    walk0, ext0 = lab.walk_one, lab.extend20
    try:
        def flaky(out, P, ctx=None):
            if len(P["names"]) > 1:
                raise KeyboardInterrupt
            return ext0(out, P, ctx)

        mp.setattr(lab, "extend20", flaky)
        with pytest.raises(KeyboardInterrupt):
            run.main(["--smoke", "--out", str(d / "o0"), "--checkpoint", str(d / "c")])
        saved = sorted(p.name for p in (d / "c").iterdir())
        mp.setattr(lab, "extend20", ext0)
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
    assert "prefer_v20_over_v10" in res["switch_advice"] and res["layers"]["industry"] is None
    assert res["layers"]["stock"]["factor"] == {} and set(res["layers"]["stock"]["dd"]) == {str(h) for h in lab.HORIZONS}
    cs = json.loads((out / "cells_stock.json").read_text(encoding="utf-8"))
    c = cs["cells"]["63:dd15"]
    assert set(c) >= {nm for nm, _, _ in lab.COMPARES} | {"expert_skill"} and set(c["expert_skill"]) == set(lab.MODELS20[1:])
    for k in ("63:q", "63:dd15", "63:beat"):
        assert cs["cells"][k]["vs_v10"]["skill"] in (0.0, None)                                     # 업종 밖 층은 10판 그대로
    assert res["now"] and all(len(r["p_v10"]) == 3 for r in res["now"]["rows"])
    rep = (out / "REPORT.md").read_text(encoding="utf-8")
    assert "스모크" in rep and "## 판정 (V20 대 1판)" in rep and "FAC20 대 BAR10" in rep and "10판보다 20판을 권하는 기준" in rep and "평가 불가" in rep
    assert len(res["limits"]) == len(run.LIMITS) and "스무 번째" in res["limits"][0]
    for name in ("results.json", "model.json", "cells_market.json", "cells_stock.json"):
        assert (out / name).stat().st_size < 256 * 1024, name
    for name in ("results.json", "model.json", "REPORT.md", "cells_stock.json", "cells_market.json", "library_stock.csv"):
        assert (out / name).read_bytes() == (d / "o3" / name).read_bytes(), name
    assert sorted(p.name for p in (d / "c").iterdir()) == ["layer_market.pkl", "layer_stock.pkl", "walk_seconds.json"]


def test_small_model_has_factor_rule(small):
    d, _, m, assets, lv = small
    model = json.loads((d / "o" / "model.json").read_text(encoding="utf-8"))
    assert set(model["layers"]) == {"market", "stock"} and model["dd_rule"]["mix"] == lab10.MIX
    assert model["factor_rule"]["beta_window"] == [252, 200] and model["factor_rule"]["resid_window"] == [63, 45]
    sl = model["layers"]["stock"]
    df = pd.read_csv(d / "o" / sl["library"])
    libs = {t: lab6.library_from_frame6(df, sl[t]["hx"]) for t in ("short", "long")}
    f = lab6.forecast_live6(libs, sl, lab6.latest_state6(assets["A01"], m, lv), None)
    pf, p20 = lab.fac_live(f["q"]["V6"], f["p"]["V6"], 1.1, 1e-4, np.full(lab.H, 0.08))
    assert np.isfinite(f["q"]["V6"]).all() and np.isfinite(pf).all() and ((p20[:, :2] >= 0) & (p20[:, :2] <= 1)).all()


def test_ledger_has_hypothesis():
    led = json.loads((ROOT / "research" / "frontier" / "hypotheses.json").read_text(encoding="utf-8"))
    hit = [h for h in led["hypotheses"] if h.get("study_id") == STUDY]
    assert len(hit) == 1 and hit[0]["id"] == "H-062" and hit[0]["parent"] == "desk-engine-v19"
    assert [h["status"] for h in led["hypotheses"] if h["id"] == "H-061"] == ["failed"]
    ids = [h["id"] for h in led["hypotheses"]]
    assert len(ids) == len(set(ids))
