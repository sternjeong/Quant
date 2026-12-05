"""desk-engine-v16 — 업종·종목 변동성 회귀에 VIX 를 더한 6판(V6X) + 10판 낙폭 규칙(lab v16)의 성질(x16 묶음의 열, 시장 층은 그대로,
V6X·V16 이 6판·10판 계산과 같음), 사전 등록 상수·job.json, 판정·제안 규칙(10판과 견줌), 작은 가짜 층으로 전 경로·체크포인트 이어받기·실시간 모형, 장부.

스모크 전체 실행(약 8분)은 여기서 돌리지 않는다."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
STUDY = "desk-engine-v16"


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
lab = _mod("desk_engine_lab_v16", "research/jobs/desk-engine-lab-v16/lab.py")
run6 = _mod("desk_engine_v6", "research/jobs/desk-engine-v6/run.py")
run15 = _mod("desk_engine_v15", "research/jobs/desk-engine-v15/run.py")
run = _mod("desk_engine_v16", f"research/jobs/{STUDY}/run.py")
t6 = _mod("desk_engine_v6_tests", "tests/test_desk_engine_v6.py")       # 가짜 자료 만들기(_panel·_lvix·_layers)만 빌려 쓴다


def test_constants_and_job_json():
    from core.research_jobs import validate_job

    assert run.FAMILY == run15.FAMILY == run6.FAMILY and run.ALPHA == 0.05 / 8 and run.LABELS == run6.LABELS
    assert (run.JUDGED_END, run.DATA_END) == (run15.JUDGED_END, run15.DATA_END)
    assert (run.SWITCH_MIN_PASS, run.SWITCH_WORST, run.PREFER_WORST_VS_V6) == (run15.SWITCH_MIN_PASS, run15.SWITCH_WORST, run15.PREFER_WORST_VS_V6)
    assert lab.X16_LAYERS == ("industry", "stock") and lab.X16_ADD == lab6.ADD5 + lab6.VIX_ADD == lab6.SHORT_ADD["market"]
    assert lab.MODELS16 == lab10.MODELS10 + ("V6X", "V16") and (lab.I_V10, lab.I_V6X, lab.I_V16) == (13, 14, 15)
    data = json.loads((ROOT / "research" / "jobs" / STUDY / "job.json").read_text(encoding="utf-8"))
    job, err = validate_job(data, STUDY, ROOT)
    assert not err and job is not None and data["resumable"] is True and data["max_runs"] >= 300
    assert {"results.json", "REPORT.md", "model.json", "cells_market.json", "cells_industry.json", "cells_stock.json"} <= set(data["outputs"])


def _verdict(label="BEATS_V1", skill=0.01, vs10=0.001, v10="BEATS_V1"):
    return {"label": label, "skill": skill, "skill_vs_v10": vs10, "v10_label": v10, "skill_vs_v6": -0.5, "v6_label": "FAIL",
            "v5_label": "FAIL", "v3_label": "FAIL"}


def test_switch_and_prefer_advice_compares_with_v10():
    v = {f"K{i}": _verdict() for i in range(4)} | {f"F{i}": _verdict("FAIL", 0.0, 0.0, "FAIL") for i in range(4)}
    a = run.switch_advice(v)
    assert a["propose_switch"] and a["prefer_v16_over_v10"] and (a["n_pass"], a["n_pass_v10"], a["n_judged"]) == (4, 4, 8)
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", -0.006, 0.0, "FAIL")})["propose_switch"]
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, -0.006, "FAIL")})["prefer_v16_over_v10"]
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, 0.0, "BEATS_V1")})["prefer_v16_over_v10"]
    zero = {k: dict(x, skill_vs_v10=0.0) for k, x in v.items()}
    assert not run.switch_advice(zero)["prefer_v16_over_v10"]                                      # 10판과 똑같으면 권하지 않는다(평균 > 0)


def test_verdicts_read_every_compare_key():
    stub = {"skill": 0.01, "p": 0.001, "grade": "강함", "evaluable": True, "eras": {"A": {"skill": 0.01}, "B": {"skill": 0.02}}}
    cells = {"cells": {cell: {nm: dict(stub) for nm, _, _ in lab.COMPARES} for _, _, cell in run.FAMILY}}
    v = run.verdicts_of({"market": cells, "industry": cells, "stock": cells})
    assert all(x["label"] == "BEATS_V1" and x["v10_label"] == "BEATS_V1" and x["v6x_skill_vs_v6"] == 0.01 for x in v.values())


@pytest.fixture(scope="module")
def sets():
    m, _ = t6._panel()
    lv = t6._lvix(m)
    with lab6.extended_frames6(lv):
        _, _, mkt, stock = t6._layers()
    s_stock = lab.variants16("stock", stock)
    return {"market": lab.variants16("market", mkt, s_stock), "stock": s_stock}


def test_x16_adds_vix_columns_only_to_industry_stock(sets):
    s, mk = sets["stock"], sets["market"]
    assert "x16" in s and "x16" not in mk and lab.walk_tags16("stock") == lab6.walk_tags("stock") + ("x16",)
    assert lab.walk_tags16("market") == lab6.walk_tags("market")
    x, v5 = s["x16"], s["v5"]
    assert tuple(x["hx"]) == tuple(v5["hx"]) + ("vgap", "vknown")
    assert np.array_equal(x["HX"][:, :len(v5["hx"])], v5["HX"], equal_nan=True)
    known = np.isfinite(s["base"]["XE"][:, 2])
    assert 0 < known.mean() < 1 and np.array_equal(x["HX"][:, -1], known.astype(float))
    assert (x["HX"][~known, -2] == 0).all() and np.abs(x["HX"][known, -2]).max() <= lab6.VIX_CLIP
    assert x["calibrate"] is False and x["borrow"] is None


def test_merge16_appends_v6x_and_v16(sets):
    """작은 종목 층: V6·V10 은 6판·10판 그대로, V6X·V16 은 짧은 묶음을 x16 으로 바꾼 같은 계산. 긴 기간은 V6X = V6."""
    s = sets["stock"]
    walks = {t: lab.walk_one(s[t], t) for t in lab.walk_tags16("stock")}
    P = s["base"]
    o = lab.merge16("stock", walks, P)
    ref = lab10.extend10(lab6.merge6("stock", {k: v for k, v in walks.items() if k != "x16"}), P)
    refx = lab10.extend10(lab6.merge6("stock", {"base": walks["base"], "v5": walks["v5"], "long": walks["long"], "short": walks["x16"]}), P)
    for key in ("FQ", "FP", "LQ", "LB"):
        assert o[key].shape[1] == lab.M16
        assert np.array_equal(o[key][:, :lab10.M10], ref[key], equal_nan=True)
        assert np.array_equal(o[key][:, lab.I_V6X], refx[key][:, lab.I_V6], equal_nan=True)
        assert np.array_equal(o[key][:, lab.I_V16], refx[key][:, lab.I_V10], equal_nan=True)
        long = list(lab6.LONG_H)
        assert np.array_equal(o[key][:, lab.I_V6X, long], o[key][:, lab.I_V6, long], equal_nan=True)
    assert not np.array_equal(o["FQ"][:, lab.I_V6X, 0], o["FQ"][:, lab.I_V6, 0], equal_nan=True)   # 짧은 기간은 바뀐다
    assert o["S_HARX6X"].shape == o["S_HARX6"].shape and set(o["stats_x16"]) == set(o["stats_short"])
    eras = [("S1", "2000-01-01", "2004-12-31"), ("S2", "2005-01-01", "2030-12-31")]
    sc = lab.scale16(P, o, eras, "2030-01-01", 0.05)
    assert set(sc) == {"21", "63"} and set(sc["21"]) == {"log2", "qlike"}
    vx = lab.vix_share(P, "2030-01-01")
    assert 0 < vx["all"] < 1
    dd = lab.dd_stats16(P, o, eras, "2030-01-01")
    assert set(dd["63"]) >= {"rate", "V10", "V16", "by_era"}
    pbar, p16 = lab.v16_live(o["FQ"][-1, lab.I_V6X], o["FP"][-1, lab.I_V6X])
    assert np.allclose(p16, o["FP"][-1, lab.I_V16], atol=1e-6, equal_nan=True)
    om = lab.merge16("market", {t: lab.walk_one(sets["market"][t], t) for t in lab.walk_tags16("market")}, sets["market"]["base"])
    for key in ("FQ", "FP"):
        assert np.array_equal(om[key][:, lab.I_V16], om[key][:, lab.I_V10], equal_nan=True)


# ---------------------------------------------------------------- 작은 가짜 층으로 전 경로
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
    d = tmp_path_factory.mktemp("v16")
    walk0, merge0 = lab.walk_one, lab.merge16
    try:
        def flaky(name, walks, P):
            if name == "stock":
                raise KeyboardInterrupt
            return merge0(name, walks, P)

        mp.setattr(lab, "merge16", flaky)
        with pytest.raises(KeyboardInterrupt):
            run.main(["--smoke", "--out", str(d / "o0"), "--checkpoint", str(d / "c")])
        saved = sorted(p.name for p in (d / "c").iterdir())
        mp.setattr(lab, "merge16", merge0)
        mp.setattr(lab, "walk_one", lambda *a, **k: pytest.fail("끝난 걸음을 다시 계산함"))
        assert run.main(["--smoke", "--out", str(d / "o"), "--checkpoint", str(d / "c")]) == 0
        mp.setattr(lab, "walk_one", walk0)
        assert run.main(["--smoke", "--out", str(d / "o3"), "--checkpoint", str(d / "c3")]) == 0
    finally:
        mp.undo()
    return d, saved, m, assets, lv


def test_small_end_to_end(small):
    d, saved, _, _, _ = small
    assert saved == ["layer_market.pkl", "walk_seconds.json", "walk_stock_base.pkl", "walk_stock_long.pkl", "walk_stock_v5.pkl",
                     "walk_stock_x16.pkl"]
    out = d / "o"
    res = json.loads((out / "results.json").read_text(encoding="utf-8"))
    assert res["study"] == STUDY and res["lab_version"] == lab.LAB_VERSION and set(res["verdicts"]) == {k for k, _, _ in run.FAMILY}
    assert "prefer_v16_over_v10" in res["switch_advice"] and res["layers"]["industry"] is None
    assert res["layers"]["stock"]["scale"] and res["layers"]["market"]["scale"] is None and 0 < res["layers"]["stock"]["vix"]["all"] < 1
    cs = json.loads((out / "cells_stock.json").read_text(encoding="utf-8"))
    c = cs["cells"]["63:dd15"]
    assert set(c) >= {nm for nm, _, _ in lab.COMPARES} | {"expert_skill"} and set(c["expert_skill"]) == set(lab.MODELS16[1:])
    assert cs["cells"]["252:q"]["vs_v10"]["skill"] in (0.0, None)                                 # 긴 기간은 10판 그대로
    cm = json.loads((out / "cells_market.json").read_text(encoding="utf-8"))
    assert all(x["vs_v10"]["skill"] in (0.0, None) for x in cm["cells"].values())                 # 시장 층은 10판 그대로
    assert res["now"] and all(len(r["p_v16"]) == 3 for r in res["now"]["rows"])
    rep = (out / "REPORT.md").read_text(encoding="utf-8")
    assert "스모크" in rep and "## 판정 (V16 대 1판)" in rep and "변동성 예측 자체의 오차" in rep and "10판보다 16판을 권하는 기준" in rep and "평가 불가" in rep
    assert len(res["limits"]) == len(run.LIMITS) and "열여섯 번째" in res["limits"][0]
    for name in ("results.json", "model.json", "cells_market.json", "cells_stock.json"):
        assert (out / name).stat().st_size < 256 * 1024, name
    for name in ("results.json", "model.json", "REPORT.md", "cells_stock.json", "cells_market.json", "library_stock.csv"):
        assert (out / name).read_bytes() == (d / "o3" / name).read_bytes(), name
    assert sorted(p.name for p in (d / "c").iterdir()) == ["layer_market.pkl", "layer_stock.pkl", "walk_seconds.json"]


def test_small_model_drives_live_v16(small):
    """저장한 모형(업종·종목 짧은 묶음 = x16)으로 실시간 경로가 돈다 — 종목 층은 VIX 를 쓴다."""
    d, _, m, assets, lv = small
    out = d / "o"
    model = json.loads((out / "model.json").read_text(encoding="utf-8"))
    assert model["x16"]["layers"] == ["industry", "stock"] and set(model["layers"]) == {"market", "stock"}
    sl = model["layers"]["stock"]
    assert sl["short"]["hx"][-2:] == ["vgap", "vknown"] and "vgap" not in sl["long"]["hx"]
    df = pd.read_csv(out / sl["library"])
    libs = {t: lab6.library_from_frame6(df, sl[t]["hx"]) for t in ("short", "long")}
    lp = assets["A01"]
    fa = lab6.forecast_live6(libs, sl, lab6.latest_state6(lp, m, lv), None)
    fb = lab6.forecast_live6(libs, sl, lab6.latest_state6(lp, m, None), None)
    _, p16 = lab.v16_live(fa["q"]["V6"], fa["p"]["V6"])
    assert np.isfinite(fa["q"]["V6"]).all() and ((p16[:, :2] >= 0) & (p16[:, :2] <= 1)).all()
    assert not np.allclose(fa["q"]["V6"][:2], fb["q"]["V6"][:2]) and np.allclose(fa["q"]["V6"][2:], fb["q"]["V6"][2:])


def test_ledger_has_hypothesis():
    led = json.loads((ROOT / "research" / "frontier" / "hypotheses.json").read_text(encoding="utf-8"))
    hit = [h for h in led["hypotheses"] if h.get("study_id") == STUDY]
    assert len(hit) == 1 and hit[0]["id"] == "H-058" and hit[0]["parent"] == "desk-engine-v15"
    assert [h["status"] for h in led["hypotheses"] if h["id"] == "H-052"] == ["failed"]
