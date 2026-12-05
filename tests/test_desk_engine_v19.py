"""desk-engine-v19 — 업종·종목의 시장 초과 확률을 변동성 끌림으로 기울이기(lab v19)의 성질(같은 날 평균을 빼 시장 몫이 지워짐·σ 가 크면 낮아짐·
δ 를 모르면 10판 그대로·Φ⁻¹ 정확도, V19 는 시장 초과만 바뀜, 실시간 경로가 같은 계산), 사전 등록 상수·job.json, 판정·제안 규칙(10판과 견줌),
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
STUDY = "desk-engine-v19"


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
lab = _mod("desk_engine_lab_v19", "research/jobs/desk-engine-lab-v19/lab.py")
run6 = _mod("desk_engine_v6", "research/jobs/desk-engine-v6/run.py")
run18 = _mod("desk_engine_v18", "research/jobs/desk-engine-v18/run.py")
run = _mod("desk_engine_v19", f"research/jobs/{STUDY}/run.py")
t6 = _mod("desk_engine_v6_tests", "tests/test_desk_engine_v6.py")       # 가짜 자료 만들기(_panel·_lvix·_layers)만 빌려 쓴다


def test_constants_and_job_json():
    from core.research_jobs import validate_job

    assert run.FAMILY == run18.FAMILY == run6.FAMILY and run.ALPHA == 0.05 / 8 and run.LABELS == run6.LABELS
    assert (run.JUDGED_END, run.DATA_END) == (run18.JUDGED_END, run18.DATA_END)
    assert (run.SWITCH_MIN_PASS, run.SWITCH_WORST, run.PREFER_WORST_VS_V6) == (run18.SWITCH_MIN_PASS, run18.SWITCH_WORST, run18.PREFER_WORST_VS_V6)
    assert (lab.FLOOR, lab.P_CLIP, lab.N_BINS) == (0.5, 1e-3, 5)
    assert lab.MODELS19 == lab10.MODELS10 + ("V19",) and (lab.I_V10, lab.I_V19) == (13, 14) and lab.EVENTS[lab.I_BEAT] == "beat"
    data = json.loads((ROOT / "research" / "jobs" / STUDY / "job.json").read_text(encoding="utf-8"))
    job, err = validate_job(data, STUDY, ROOT)
    assert not err and job is not None and data["resumable"] is True and data["max_runs"] >= 300
    assert {"results.json", "REPORT.md", "model.json", "cells_market.json", "cells_industry.json", "cells_stock.json"} <= set(data["outputs"])


# ---------------------------------------------------------------- 변동성 끌림
def test_nppf_inverts_ncdf():
    p = np.array([1e-3, 0.01, 0.02425, 0.1, 0.3, 0.5, 0.7, 0.9, 0.97575, 0.99, 0.999])
    z = lab._nppf(p)
    assert np.allclose(lab._ncdf(z), p, atol=1e-10, rtol=0) and abs(z[5]) < 1e-12
    assert np.isnan(lab._nppf(np.array([0.0, 1.0, np.nan]))).all()


def test_drag_shift_is_relative_and_lowers_high_vol():
    date = np.array(["2001-01-02"] * 3 + ["2001-02-01"] * 2 + ["2001-03-01"], dtype="datetime64[D]")
    sig = np.array([0.1, 0.2, 0.3, 0.15, np.nan, 0.2])[:, None]
    sm = np.full((6, 1), 0.08)
    d = lab.drag_shift(date, sig, sm)[:, 0]
    s2 = sig[:3, 0] ** 2
    rel = np.sqrt(np.maximum(s2 - 0.08 ** 2, 0.25 * s2))
    assert np.allclose(d[:3], -(s2 - s2.mean()) / (2 * rel)) and d[0] > 0 > d[2]
    assert np.isnan(d[3:]).all()                                          # 그날 σ 를 아는 점이 하나뿐이면 nan, σ 모르면 nan
    # 시장 몫(σ_m)은 같은 날 평균을 빼면 지워진다 — σ_rel 에만 들어간다
    big = lab.drag_shift(date[:3], sig[:3], np.full((3, 1), 0.5))[:, 0]
    assert np.allclose(big, -(s2 - s2.mean()) / (2 * 0.5 * sig[:3, 0]))  # σ_m 이 크면 σ_rel 은 바닥 0.5·σ
    assert np.isnan(lab.drag_shift(date[:3], sig[:3], np.full((3, 1), np.nan))).all()


def test_v19_beat_shifts_in_z_and_keeps_unknowns():
    p10 = np.array([0.5, 0.5, 0.3, np.nan, 0.9995])
    dl = np.array([0.1, np.nan, -0.2, 0.1, 0.0])
    p = lab.v19_beat(p10, dl)
    assert math.isclose(p[0], lab._ncdf(np.array([0.1]))[0], abs_tol=1e-12) and p[1] == 0.5
    assert math.isclose(p[2], lab._ncdf(lab._nppf(np.array([0.3])) - 0.2)[0], abs_tol=1e-12)
    assert np.isnan(p[3]) and p[4] == 1 - lab.P_CLIP


def test_market_sigma_reads_market_columns():
    P = {"date": np.array(["2001-01-02"], dtype="datetime64[D]"), "hx": ("h21", "m21", "m252"), "HX": np.array([[-4.0, math.log(0.01), math.log(0.0121)]])}
    sm = lab.market_sigma(P)
    assert sm.shape == (1, len(lab.HORIZONS)) and np.allclose(sm[0], 0.011 * np.sqrt(lab.HORIZONS))
    assert np.isnan(lab.market_sigma(dict(P, hx=("h21", "h63", "h252")))).all()


def _verdict(label="BEATS_V1", skill=0.01, vs10=0.001, v10_label="BEATS_V1"):
    return {"label": label, "skill": skill, "skill_vs_v10": vs10, "skill_vs_v6": 0.0, "v10_label": v10_label, "v6_label": label,
            "v5_label": label, "v3_label": label}


def test_switch_and_prefer_advice_compares_with_v10():
    v = {f"K{i}": _verdict() for i in range(4)} | {f"F{i}": _verdict("FAIL", 0.0, 0.0, "FAIL") for i in range(4)}
    a = run.switch_advice(v)
    assert a["propose_switch"] and a["prefer_v19_over_v10"] and (a["n_pass"], a["n_pass_v10"], a["n_judged"]) == (4, 4, 8)
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", -0.006, 0.0, "FAIL")})["propose_switch"]
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, -0.006, "FAIL")})["prefer_v19_over_v10"]
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, 0.0, "BEATS_V1")})["prefer_v19_over_v10"]
    zero = {k: dict(x, skill_vs_v10=0.0) for k, x in v.items()}
    assert not run.switch_advice(zero)["prefer_v19_over_v10"]                                      # 10판과 똑같으면 권하지 않는다(평균 > 0)


def test_verdicts_read_every_compare_key():
    stub = {"skill": 0.01, "p": 0.001, "grade": "강함", "evaluable": True, "eras": {"A": {"skill": 0.01}, "B": {"skill": 0.02}}}
    cells = {"cells": {cell: {nm: dict(stub) for nm, _, _ in lab.COMPARES} for _, _, cell in run.FAMILY}}
    v = run.verdicts_of({"market": cells, "industry": cells, "stock": cells})
    assert all(x["label"] == "BEATS_V1" and x["v10_label"] == "BEATS_V1" and x["skill_vs_v10"] == 0.01 for x in v.values())


# ---------------------------------------------------------------- 작은 가짜 층
@pytest.fixture(scope="module")
def sets():
    m, _ = t6._panel()
    lv = t6._lvix(m)
    with lab6.extended_frames6(lv):
        _, _, mkt, stock = t6._layers()
    s_stock = lab6.variants("stock", stock)
    return {"market": lab6.variants("market", mkt, s_stock), "stock": s_stock}


def test_extend19_changes_only_beat(sets):
    s = sets["stock"]
    P = s["base"]
    walks = {t: lab.walk_one(s[t], t) for t in lab6.walk_tags("stock")}
    base = lab6.merge6("stock", walks)
    o = lab.extend19(base, P)
    ref = lab10.extend10(base, P)
    for key in ("FQ", "FP", "LQ", "LB"):
        assert o[key].shape[1] == lab.M19 and np.array_equal(o[key][:, :lab10.M10], ref[key], equal_nan=True)
    assert np.array_equal(o["FQ"][:, lab.I_V19], o["FQ"][:, lab.I_V10], equal_nan=True)
    e = lab.I_BEAT
    assert np.array_equal(np.delete(o["FP"][:, lab.I_V19], e, axis=2), np.delete(o["FP"][:, lab.I_V10], e, axis=2), equal_nan=True)
    p10 = o["FP"][:, lab.I_V10, :, e].astype(float)
    assert np.allclose(o["FP"][:, lab.I_V19, :, e], lab.v19_beat(p10, o["delta"]), atol=1e-6, equal_nan=True)
    ok = np.isfinite(o["delta"])
    assert ok.any() and np.array_equal(np.isfinite(o["FP"][:, lab.I_V19, :, e]), np.isfinite(p10))
    # 같은 날 δ·2σ_rel 의 합(= −Σ(σ² − 평균 σ²))은 0 — 그날 평균을 뺐다
    s2, sm = o["sigma"][:, 1] ** 2, lab.market_sigma(P)[:, 1]
    num = o["delta"][:, 1] * 2 * np.sqrt(np.maximum(s2 - sm ** 2, lab.FLOOR ** 2 * s2))
    d = pd.DataFrame({"date": P["date"][ok[:, 1]], "x": num[ok[:, 1]]})
    assert np.allclose(d.groupby("date")["x"].sum(), 0, atol=1e-9)
    hi_vol = o["sigma"][:, 1] > np.nanmedian(o["sigma"][:, 1])
    assert np.nanmean(o["delta"][hi_vol, 1]) < 0 < np.nanmean(o["delta"][~hi_vol & ok[:, 1], 1])
    eras = [("S1", "2000-01-01", "2004-12-31"), ("S2", "2005-01-01", "2030-12-31")]
    bs = lab.beat_stats19(P, o, eras, "2030-01-01")
    assert set(bs["63"]) >= {"n", "delta_abs_mean", "delta_sd", "bins"} and len(bs["63"]["bins"]) == lab.N_BINS
    assert np.allclose(lab.v19_live(o["FP"][-1, lab.I_V10], o["delta"][-1]), o["FP"][-1, lab.I_V19], atol=1e-6, equal_nan=True)


def test_extend19_market_layer_equals_v10(sets):
    s = sets["market"]
    P = s["base"]
    walks = {t: lab.walk_one(s[t], t) for t in lab6.walk_tags("market")}
    o = lab.extend19(lab6.merge6("market", walks), P)
    assert np.array_equal(o["FP"][:, lab.I_V19], o["FP"][:, lab.I_V10], equal_nan=True) and not np.isfinite(o["delta"]).any()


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
    mp.setattr(run6, "build_points", lambda smoke: ({"mlp": m, "lvix": lv}, sets, info))
    d = tmp_path_factory.mktemp("v19")
    walk0, ext0 = lab.walk_one, lab.extend19
    try:
        def flaky(out, P):
            if len(P["names"]) > 1:
                raise KeyboardInterrupt
            return ext0(out, P)

        mp.setattr(lab, "extend19", flaky)
        with pytest.raises(KeyboardInterrupt):
            run.main(["--smoke", "--out", str(d / "o0"), "--checkpoint", str(d / "c")])
        saved = sorted(p.name for p in (d / "c").iterdir())
        mp.setattr(lab, "extend19", ext0)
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
    assert "prefer_v19_over_v10" in res["switch_advice"] and res["layers"]["industry"] is None
    assert set(res["layers"]["stock"]["beat"]) == {str(h) for h in lab.HORIZONS} and res["layers"]["market"]["beat"] == {}
    cs = json.loads((out / "cells_stock.json").read_text(encoding="utf-8"))
    c = cs["cells"]["63:beat"]
    assert set(c) >= {nm for nm, _, _ in lab.COMPARES} | {"expert_skill"} and set(c["expert_skill"]) == set(lab.MODELS19[1:])
    for k in ("63:q", "63:dd15", "63:up"):
        assert cs["cells"][k]["vs_v10"]["skill"] in (0.0, None)                                     # 시장 초과가 아닌 칸은 10판 그대로
    assert res["now"] and all(len(r["p_v10"]) == 3 for r in res["now"]["rows"])
    rep = (out / "REPORT.md").read_text(encoding="utf-8")
    assert "스모크" in rep and "## 판정 (V19 대 1판)" in rep and "σ 순위 다섯 등분" in rep and "10판보다 19판을 권하는 기준" in rep and "평가 불가" in rep
    assert "시장 초과 사건이 없는 층" in rep
    assert len(res["limits"]) == len(run.LIMITS) and "열아홉 번째" in res["limits"][0]
    for name in ("results.json", "model.json", "cells_market.json", "cells_stock.json"):
        assert (out / name).stat().st_size < 256 * 1024, name
    for name in ("results.json", "model.json", "REPORT.md", "cells_stock.json", "cells_market.json", "library_stock.csv"):
        assert (out / name).read_bytes() == (d / "o3" / name).read_bytes(), name
    assert sorted(p.name for p in (d / "c").iterdir()) == ["layer_market.pkl", "layer_stock.pkl", "walk_seconds.json"]


def test_small_model_drives_live_v19(small):
    """저장한 모형(층 설정·서고 = 6판, beat_rule)으로 실시간 경로가 돈다."""
    d, _, m, assets, lv = small
    model = json.loads((d / "o" / "model.json").read_text(encoding="utf-8"))
    assert set(model["layers"]) == {"market", "stock"} and model["beat_rule"]["floor"] == lab.FLOOR and model["dd_rule"]["mix"] == lab10.MIX
    sl = model["layers"]["stock"]
    df = pd.read_csv(d / "o" / sl["library"])
    libs = {t: lab6.library_from_frame6(df, sl[t]["hx"]) for t in ("short", "long")}
    f = lab6.forecast_live6(libs, sl, lab6.latest_state6(assets["A01"], m, lv), None)
    _, p10 = lab10.v10_live(f["q"]["V6"], f["p"]["V6"])
    p19 = lab.v19_live(p10, np.full(len(lab.HORIZONS), -0.05))
    assert np.isfinite(f["q"]["V6"]).all() and (p19[:, lab.I_BEAT] < p10[:, lab.I_BEAT]).all()


def test_ledger_has_hypothesis():
    led = json.loads((ROOT / "research" / "frontier" / "hypotheses.json").read_text(encoding="utf-8"))
    hit = [h for h in led["hypotheses"] if h.get("study_id") == STUDY]
    assert len(hit) == 1 and hit[0]["id"] == "H-061" and hit[0]["parent"] == "desk-engine-v18"
    assert [h["status"] for h in led["hypotheses"] if h["id"] == "H-060"] == ["failed"]
    ids = [h["id"] for h in led["hypotheses"]]
    assert len(ids) == len(set(ids))
