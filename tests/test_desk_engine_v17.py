"""desk-engine-v17 — 10판 낙폭 섞기 비율을 층·기간마다 걸어 나가며 배운 것(lab v17)의 성질(끝난 기준일만 씀·초기 0.5·1970 전 날짜,
V17 은 낙폭만 바뀜, 실시간 경로가 같은 계산), 사전 등록 상수·job.json, 판정·제안 규칙(10판과 견줌), 작은 가짜 층으로 전 경로·체크포인트 이어받기·실시간 모형, 장부.

스모크 전체 실행은 여기서 돌리지 않는다."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
STUDY = "desk-engine-v17"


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
lab = _mod("desk_engine_lab_v17", "research/jobs/desk-engine-lab-v17/lab.py")
run6 = _mod("desk_engine_v6", "research/jobs/desk-engine-v6/run.py")
run16 = _mod("desk_engine_v16", "research/jobs/desk-engine-v16/run.py")
run = _mod("desk_engine_v17", f"research/jobs/{STUDY}/run.py")
t6 = _mod("desk_engine_v6_tests", "tests/test_desk_engine_v6.py")       # 가짜 자료 만들기(_panel·_lvix·_layers)만 빌려 쓴다


def test_constants_and_job_json():
    from core.research_jobs import validate_job

    assert run.FAMILY == run16.FAMILY == run6.FAMILY and run.ALPHA == 0.05 / 8 and run.LABELS == run6.LABELS
    assert (run.JUDGED_END, run.DATA_END) == (run16.JUDGED_END, run16.DATA_END)
    assert (run.SWITCH_MIN_PASS, run.SWITCH_WORST, run.PREFER_WORST_VS_V6) == (run16.SWITCH_MIN_PASS, run16.SWITCH_WORST, run16.PREFER_WORST_VS_V6)
    assert lab.GRID == tuple(round(0.1 * k, 1) for k in range(11)) and lab.W0 == lab10.MIX == 0.5 and lab.MIN_DATES == 120
    assert lab.MODELS17 == lab10.MODELS10 + ("V17",) and (lab.I_V10, lab.I_V17) == (13, 14)
    data = json.loads((ROOT / "research" / "jobs" / STUDY / "job.json").read_text(encoding="utf-8"))
    job, err = validate_job(data, STUDY, ROOT)
    assert not err and job is not None and data["resumable"] is True and data["max_runs"] >= 300
    assert {"results.json", "REPORT.md", "model.json", "cells_market.json", "cells_industry.json", "cells_stock.json"} <= set(data["outputs"])


# ---------------------------------------------------------------- 섞기 비율
def _toy(n_dates=400, per=3, start="1950-01-02", lag=30, good="p6"):
    rng = np.random.default_rng(0)
    d0 = np.datetime64(start, "D")
    date = np.repeat(d0 + np.arange(n_dates) * 7, per)
    end = date + np.timedelta64(lag, "D")
    truth = (rng.random(len(date)) < 0.2).astype(float)
    sharp, flat = np.clip(truth * 0.9 + 0.05, 0, 1), np.full(len(date), 0.2)
    p6, pbar = (sharp, flat) if good == "p6" else (flat, sharp)
    return date, end, p6, pbar, truth


def test_learn_mix_uses_only_matured_dates():
    date, end, p6, pbar, truth = _toy()
    w, w_last, share = lab.learn_mix(date, end, p6, pbar, truth)
    ud = np.unique(date)
    n_done = np.array([(ud + np.timedelta64(30, "D") < d).sum() for d in date])                 # 결과 날짜 < 기준일
    assert (w[n_done < lab.MIN_DATES] == lab.W0).all() and (w[n_done >= lab.MIN_DATES] == 1.0).all()
    assert w_last == 1.0 and share == pytest.approx(float((n_done >= lab.MIN_DATES).mean()))
    _, _, p6b, pbarb, _ = _toy(good="bar")
    assert lab.learn_mix(date, end, p6b, pbarb, truth)[1] == 0.0
    # 결과 날짜 뒤의 실제를 바꿔도 그 전 w 는 그대로(앞날을 보지 않는다)
    cut = date[len(date) // 2]
    t2 = truth.copy()
    t2[end >= cut] = 1 - t2[end >= cut]
    w2, _, _ = lab.learn_mix(date, end, p6, pbar, t2)
    assert np.array_equal(w2[date <= cut], w[date <= cut])


def test_learn_mix_edge_cases():
    date, end, p6, pbar, truth = _toy(n_dates=100)                         # 끝난 기준일이 모자라면 0.5
    w, w_last, share = lab.learn_mix(date, end, p6, pbar, truth)
    assert (w == 0.5).all() and w_last == 0.5 and share == 0.0
    nan = np.full(len(date), np.nan)
    assert lab.learn_mix(date, end, nan, pbar, truth)[1:] == (0.5, 0.0)
    a, b = _toy(start="1927-07-01"), _toy()                                # 1970 전(음수 날짜)도 같은 결과
    wa, wb = lab.learn_mix(*a)[0], lab.learn_mix(*b)[0]
    assert np.array_equal(wa, wb) and (wa == 1.0).any()


def test_mix17_matches_v10_at_half_and_is_monotone():
    rng = np.random.default_rng(1)
    p6, pb = rng.random((50, 4)), rng.random((50, 4))
    p6[0, 1], pb[1, 2], p6[2, 0], pb[2, 0] = np.nan, np.nan, np.nan, np.nan
    assert np.allclose(lab.mix17(p6, pb, 0.5), lab10.v10_dd(p6, pb), equal_nan=True)
    m = lab.mix17(p6, pb, rng.random((50, 4)))
    fin = m[3:]
    assert (np.diff(fin, axis=1) >= -1e-12).all()
    assert np.allclose(lab.mix17(p6, pb, 1.0)[3:], np.fmax.accumulate(p6[3:], axis=1))


def _verdict(label="BEATS_V1", skill=0.01, vs10=0.001, v10="BEATS_V1"):
    return {"label": label, "skill": skill, "skill_vs_v10": vs10, "v10_label": v10, "skill_vs_v6": -0.5, "v6_label": "FAIL",
            "v5_label": "FAIL", "v3_label": "FAIL"}


def test_switch_and_prefer_advice_compares_with_v10():
    v = {f"K{i}": _verdict() for i in range(4)} | {f"F{i}": _verdict("FAIL", 0.0, 0.0, "FAIL") for i in range(4)}
    a = run.switch_advice(v)
    assert a["propose_switch"] and a["prefer_v17_over_v10"] and (a["n_pass"], a["n_pass_v10"], a["n_judged"]) == (4, 4, 8)
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", -0.006, 0.0, "FAIL")})["propose_switch"]
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, -0.006, "FAIL")})["prefer_v17_over_v10"]
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, 0.0, "BEATS_V1")})["prefer_v17_over_v10"]
    zero = {k: dict(x, skill_vs_v10=0.0) for k, x in v.items()}
    assert not run.switch_advice(zero)["prefer_v17_over_v10"]                                      # 10판과 똑같으면 권하지 않는다(평균 > 0)


def test_verdicts_read_every_compare_key():
    stub = {"skill": 0.01, "p": 0.001, "grade": "강함", "evaluable": True, "eras": {"A": {"skill": 0.01}, "B": {"skill": 0.02}}}
    cells = {"cells": {cell: {nm: dict(stub) for nm, _, _ in lab.COMPARES} for _, _, cell in run.FAMILY}}
    v = run.verdicts_of({"market": cells, "industry": cells, "stock": cells})
    assert all(x["label"] == "BEATS_V1" and x["v10_label"] == "BEATS_V1" and x["skill_vs_bar"] == 0.01 for x in v.values())


# ---------------------------------------------------------------- 작은 가짜 층
@pytest.fixture(scope="module")
def sets():
    m, _ = t6._panel()
    lv = t6._lvix(m)
    with lab6.extended_frames6(lv):
        _, _, mkt, stock = t6._layers()
    s_stock = lab6.variants("stock", stock)
    return {"market": lab6.variants("market", mkt, s_stock), "stock": s_stock}


def test_extend17_changes_only_drawdown(sets):
    s = sets["stock"]
    P = s["base"]
    walks = {t: lab.walk_one(s[t], t) for t in lab6.walk_tags("stock")}
    base = lab6.merge6("stock", walks)
    o = lab.extend17(base, P)
    ref = lab10.extend10(base, P)
    for key in ("FQ", "FP", "LQ", "LB"):
        assert o[key].shape[1] == lab.M17 and np.array_equal(o[key][:, :lab10.M10], ref[key], equal_nan=True)
    assert np.array_equal(o["FQ"][:, lab.I_V17], o["FQ"][:, lab.I_V6], equal_nan=True)
    e = lab.I_DD
    assert np.array_equal(np.delete(o["FP"][:, lab.I_V17], e, axis=2), np.delete(o["FP"][:, lab.I_V6], e, axis=2), equal_nan=True)
    fp6, pb = o["FP"][:, lab.I_V6, :, e].astype(float), o["FP"][:, lab.I_BAR10, :, e].astype(float)
    assert np.allclose(o["FP"][:, lab.I_V17, :, e], lab.mix17(fp6, pb, o["W"]), atol=1e-6, equal_nan=True)
    assert set(o["mix"]) == {str(h) for h in lab.HORIZONS} and all(x["w_last"] in lab.GRID for x in o["mix"].values())
    eras = [("S1", "2000-01-01", "2004-12-31"), ("S2", "2005-01-01", "2030-12-31")]
    ms = lab.mix_stats(P, o, eras)
    assert set(ms["63"]) >= {"w_last", "learned_share", "by_era"}
    dd = lab.dd_stats17(P, o, eras, "2030-01-01")
    assert set(dd["63"]) >= {"rate", "V10", "V17", "BAR10", "by_era"}
    w = [o["mix"][str(h)]["w_last"] for h in lab.HORIZONS]
    _, p17 = lab.v17_live(o["FQ"][-1, lab.I_V6], o["FP"][-1, lab.I_V6], w)
    want = lab.mix17(fp6[-1], pb[-1], np.asarray(w))
    assert np.allclose(p17[:, e], want, atol=1e-6, equal_nan=True)
    _, p10 = lab10.v10_live(o["FQ"][-1, lab.I_V6], o["FP"][-1, lab.I_V6])
    assert np.allclose(lab.v17_live(o["FQ"][-1, lab.I_V6], o["FP"][-1, lab.I_V6], [0.5] * 4)[1], p10, equal_nan=True)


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
    d = tmp_path_factory.mktemp("v17")
    walk0, ext0 = lab.walk_one, lab.extend17
    try:
        def flaky(out, P):
            if len(P["names"]) > 1:
                raise KeyboardInterrupt
            return ext0(out, P)

        mp.setattr(lab, "extend17", flaky)
        with pytest.raises(KeyboardInterrupt):
            run.main(["--smoke", "--out", str(d / "o0"), "--checkpoint", str(d / "c")])
        saved = sorted(p.name for p in (d / "c").iterdir())
        mp.setattr(lab, "extend17", ext0)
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
    assert "prefer_v17_over_v10" in res["switch_advice"] and res["layers"]["industry"] is None
    assert set(res["layers"]["stock"]["mix"]) == {str(h) for h in lab.HORIZONS}
    cs = json.loads((out / "cells_stock.json").read_text(encoding="utf-8"))
    c = cs["cells"]["63:dd15"]
    assert set(c) >= {nm for nm, _, _ in lab.COMPARES} | {"expert_skill"} and set(c["expert_skill"]) == set(lab.MODELS17[1:])
    assert cs["cells"]["63:q"]["vs_v10"]["skill"] in (0.0, None)                                  # 낙폭이 아닌 칸은 10판 그대로
    assert res["now"] and all(len(r["p_v17"]) == 3 for r in res["now"]["rows"])
    rep = (out / "REPORT.md").read_text(encoding="utf-8")
    assert "스모크" in rep and "## 판정 (V17 대 1판)" in rep and "배운 섞기 비율" in rep and "10판보다 17판을 권하는 기준" in rep and "평가 불가" in rep
    assert len(res["limits"]) == len(run.LIMITS) and "열일곱 번째" in res["limits"][0]
    for name in ("results.json", "model.json", "cells_market.json", "cells_stock.json"):
        assert (out / name).stat().st_size < 256 * 1024, name
    for name in ("results.json", "model.json", "REPORT.md", "cells_stock.json", "cells_market.json", "library_stock.csv"):
        assert (out / name).read_bytes() == (d / "o3" / name).read_bytes(), name
    assert sorted(p.name for p in (d / "c").iterdir()) == ["layer_market.pkl", "layer_stock.pkl", "walk_seconds.json"]


def test_small_model_drives_live_v17(small):
    """저장한 모형(층 설정·서고 = 6판, mix_w)으로 실시간 경로가 돈다."""
    d, _, m, assets, lv = small
    model = json.loads((d / "o" / "model.json").read_text(encoding="utf-8"))
    assert set(model["layers"]) == {"market", "stock"} and model["dd_rule"]["w0"] == 0.5
    sl = model["layers"]["stock"]
    assert len(sl["mix_w"]) == len(lab.HORIZONS) and all(w in lab.GRID for w in sl["mix_w"])
    df = pd.read_csv(d / "o" / sl["library"])
    libs = {t: lab6.library_from_frame6(df, sl[t]["hx"]) for t in ("short", "long")}
    f = lab6.forecast_live6(libs, sl, lab6.latest_state6(assets["A01"], m, lv), None)
    _, p17 = lab.v17_live(f["q"]["V6"], f["p"]["V6"], sl["mix_w"])
    assert np.isfinite(f["q"]["V6"]).all() and ((p17[:, :2] >= 0) & (p17[:, :2] <= 1)).all()


def test_ledger_has_hypothesis():
    led = json.loads((ROOT / "research" / "frontier" / "hypotheses.json").read_text(encoding="utf-8"))
    hit = [h for h in led["hypotheses"] if h.get("study_id") == STUDY]
    assert len(hit) == 1 and hit[0]["id"] == "H-059" and hit[0]["parent"] == "desk-engine-v16"
    assert [h["status"] for h in led["hypotheses"] if h["id"] == "H-058"] == ["failed"]
