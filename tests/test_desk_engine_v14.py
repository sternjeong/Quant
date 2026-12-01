"""desk-engine-v14 — 걸어 나가는 다시 맞추기(lab v14)의 성질(결과가 난 점만 쓰는 절편, 점 수 하한·절편 한계, 업종·종목의 낙폭·시장 초과만),
사전 등록 상수·job.json, 판정·제안 규칙(10판과 견줌), 작은 가짜 층으로 전 경로와 체크포인트 이어받기, 장부.

스모크 전체 실행(약 6분)은 여기서 돌리지 않는다."""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
STUDY = "desk-engine-v14"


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
lab11 = _mod("desk_engine_lab_v11", "research/jobs/desk-engine-lab-v11/lab.py")
lab12 = _mod("desk_engine_lab_v12", "research/jobs/desk-engine-lab-v12/lab.py")
lab13 = _mod("desk_engine_lab_v13", "research/jobs/desk-engine-lab-v13/lab.py")
lab = _mod("desk_engine_lab_v14", "research/jobs/desk-engine-lab-v14/lab.py")
run6 = _mod("desk_engine_v6", "research/jobs/desk-engine-v6/run.py")
run13 = _mod("desk_engine_v13", "research/jobs/desk-engine-v13/run.py")
run = _mod("desk_engine_v14", f"research/jobs/{STUDY}/run.py")
t6 = _mod("desk_engine_v6_tests", "tests/test_desk_engine_v6.py")       # 가짜 자료 만들기(_panel·_lvix·_layers)만 빌려 쓴다


def test_constants_and_job_json():
    from core.research_jobs import validate_job

    assert run.FAMILY == run13.FAMILY == run6.FAMILY and run.ALPHA == 0.05 / 8 and run.LABELS == run6.LABELS
    assert (run.JUDGED_END, run.DATA_END) == (run13.JUDGED_END, run13.DATA_END)
    assert (run.SWITCH_MIN_PASS, run.SWITCH_WORST, run.PREFER_WORST_VS_V6) == (run13.SWITCH_MIN_PASS, run13.SWITCH_WORST, run13.PREFER_WORST_VS_V6)
    assert lab.RECAL_LAYERS == ("industry", "stock") and lab.N_MIN == {"industry": 1000, "stock": 2000} and lab.A_MAX == 0.5
    assert lab.RECAL_EVENTS == (lab.EVENTS.index("dd15"), lab.EVENTS.index("beat"))
    assert lab.MODELS14 == lab13.MODELS13 + ("V14",) and (lab.I_V10, lab.I_V13, lab.I_V14) == (13, 17, 18)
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
    assert a["propose_switch"] and a["prefer_v14_over_v10"] and (a["n_pass"], a["n_pass_v10"], a["n_judged"]) == (4, 4, 8)
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", -0.006, 0.0, "FAIL")})["propose_switch"]
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, -0.006, "FAIL")})["prefer_v14_over_v10"]
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, 0.0, "BEATS_V1")})["prefer_v14_over_v10"]
    zero = {k: dict(x, skill_vs_v10=0.0) for k, x in v.items()}
    assert not run.switch_advice(zero)["prefer_v14_over_v10"]                                      # 10판과 똑같으면 권하지 않는다(평균 > 0)


def test_verdicts_read_every_compare_key():
    stub = {"skill": 0.01, "p": 0.001, "grade": "강함", "evaluable": True, "eras": {"A": {"skill": 0.01}, "B": {"skill": 0.02}}}
    cells = {"cells": {cell: {nm: dict(stub) for nm, _, _ in lab.COMPARES} for _, _, cell in run.FAMILY}}
    v = run.verdicts_of({"market": cells, "industry": cells, "stock": cells})
    assert all(x["label"] == "BEATS_V1" and x["v10_label"] == "BEATS_V1" and x["skill_vs_v10"] == 0.01 for x in v.values())
    assert run.switch_advice(v)["n_pass"] == 8


def test_intercept_matches_mean_and_is_clipped():
    rng = np.random.default_rng(0)
    p = rng.uniform(0.3, 0.7, 5000)
    y = (rng.random(5000) < np.clip(p - 0.05, 0, 1)).astype(float)
    a = lab.solve_intercept(lab._logit(p), y)
    assert a < 0 and abs(lab.recal(p, a).mean() - y.mean()) < 1e-6
    assert lab.solve_intercept(lab._logit(np.full(100, 0.5)), np.zeros(100)) == -lab.A_MAX


def test_recal_intercepts_use_only_matured_points():
    day = np.datetime64("2000-01-03")
    date = np.repeat(day + np.arange(10) * 10, 300).astype("datetime64[D]")
    end = date + np.timedelta64(15, "D")
    p = np.full(len(date), 0.5)
    y = np.where(date < day + np.timedelta64(30, "D"), 0.0, 1.0)                        # 앞 세 기준일은 모두 0, 뒤는 모두 1
    a = lab.recal_intercepts(p, y, date, end, n_min=500)
    by = {d: set(a[date == d]) for d in np.unique(date)}
    assert all(len(v) == 1 for v in by.values())                                         # 같은 기준일은 같은 절편
    vals = [by[d].pop() for d in np.unique(date)]
    assert vals[:3] == [0.0, 0.0, 0.0]                                                   # 결과가 난 점 0·0·300개 < 500 → 0 (기준일 i 에서는 i−2 번째까지만 결과가 났다)
    assert vals[3] == -lab.A_MAX and vals[5] == -lab.A_MAX                               # 결과가 난 점 비율 0 · 1/4 → 한계에서 자름
    assert abs(vals[6] - np.log(0.4 / 0.6)) < 1e-6 and abs(vals[7]) < 1e-6               # 0.4 · 0.5(아직 나지 않은 결과는 안 쓴다)
    p2 = p.copy()
    p2[:5] = np.nan
    assert np.isnan(lab.recal(p2, a)[:5]).all() and np.isfinite(lab.recal(p2, a)[5:]).all()


def _out(n=60, seed=2, assets=3):
    rng = np.random.default_rng(seed)
    dates = np.repeat((np.datetime64("2000-01-03") + np.arange(n // assets) * 30).astype("datetime64[D]"), assets)
    END = dates[:, None] + (np.array(lab.HORIZONS) * 7 // 5)[None, :].astype("timedelta64[D]")
    hd = np.asarray(lab.HORIZONS, float)
    Z = np.array([-1.2815515655446004, -0.6744897501960817, 0.0, 0.6744897501960817, 1.2815515655446004])
    q = 0.0003 * hd[:, None] + 0.012 * np.sqrt(hd)[:, None] * Z[None, :]
    FQ = np.broadcast_to(q, (n, lab6.M6, lab.H, 5)).astype(np.float32).copy()
    FP = rng.random((n, lab6.M6, lab.H, len(lab.EVENTS))).astype(np.float32)
    FP[:5, lab.I_V6, :, lab.I_DD] = np.nan
    P = {"date": dates, "END": END, "RET": rng.normal(0, 0.1, (n, lab.H)), "MN": -np.abs(rng.normal(0, 0.12, (n, lab.H))),
         "EX": rng.normal(0, 0.05, (n, lab.H)), "feats": ("dd", "mom"), "X": rng.normal(0, 1, (n, 2)),
         "FR": np.where(rng.random((n, 4)) < 0.3, np.nan, rng.random((n, 4)))}
    out = {"FQ": FQ, "FP": FP, "LQ": rng.random((n, lab6.M6, lab.H)), "LB": rng.random((n, lab6.M6, lab.H, len(lab.EVENTS)))}
    return P, out


def test_extend14_keeps_v13_and_changes_only_dd_beat_of_industry_stock():
    P, out = _out(n=3000, assets=30)
    for layer in ("market", "industry", "stock"):
        o13 = lab13.extend13(out, P, layer)
        o = lab.extend14(out, P, layer)
        assert o["FP"].shape[1] == o["LB"].shape[1] == o["FQ"].shape[1] == lab.M14
        assert np.array_equal(o["FP"][:, :lab13.M13], o13["FP"], equal_nan=True)
        assert np.array_equal(o["LQ"][:, lab.I_V14], out["LQ"][:, lab.I_V6])
        for e in range(len(lab.EVENTS)):
            same = np.array_equal(o["FP"][:, lab.I_V14, :, e], o13["FP"][:, lab.I_V10, :, e], equal_nan=True)
            assert same == (e not in lab.RECAL_EVENTS or layer == "market")
        assert (o["A14"] == 0).all() == (layer == "market")
        assert np.abs(o["A14"]).max() <= lab.A_MAX
    truth = lab.V.event_truth(P["RET"], P["MN"], P["EX"])
    assert np.allclose(o["LB"][:, lab.I_V14], (o["FP"][:, lab.I_V14].astype(float) - truth) ** 2, atol=1e-5, equal_nan=True)
    st = lab.calib_stats14(P, o, [("A", "2000-01-01", "2003-06-30"), ("B", "2003-07-01", "2030-12-31")], "2030-01-01")
    assert set(st) == {f"{h}:{ev}" for h in lab.HORIZONS for ev in ("dd15", "beat")} and set(st["63:beat"]["eras"]) == {"A", "B"}
    assert st["63:beat"]["a_last"] == round(float(o["A14"][-1, 1, lab.I_BEAT]), 4)
    k = len(P["date"]) - 1
    p14 = lab.v14_live(out["FQ"][k, lab.I_V6], out["FP"][k, lab.I_V6], o["A14"][k])
    assert np.allclose(p14, o["FP"][k, lab.I_V14], atol=1e-5, equal_nan=True)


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
    d = tmp_path_factory.mktemp("v14")
    walk0, ext0 = lab.walk_one, lab.extend14
    try:
        def flaky(out, P, layer):
            if layer == "stock":
                raise KeyboardInterrupt
            return ext0(out, P, layer)

        mp.setattr(lab, "extend14", flaky)
        with pytest.raises(KeyboardInterrupt):
            run.main(["--smoke", "--out", str(d / "o0"), "--checkpoint", str(d / "c")])
        saved = sorted(p.name for p in (d / "c").iterdir())
        mp.setattr(lab, "extend14", ext0)
        mp.setattr(lab, "walk_one", lambda *a, **k: pytest.fail("끝난 걸음을 다시 계산함"))
        assert run.main(["--smoke", "--out", str(d / "o"), "--checkpoint", str(d / "c")]) == 0
        mp.setattr(lab, "walk_one", walk0)
        assert run.main(["--smoke", "--out", str(d / "o3"), "--checkpoint", str(d / "c3")]) == 0
    finally:
        mp.undo()
    return d, saved


def test_small_end_to_end(small):
    d, saved = small
    assert saved == ["layer_market.pkl", "walk_seconds.json", "walk_stock_base.pkl", "walk_stock_long.pkl", "walk_stock_v5.pkl"]
    out = d / "o"
    res = json.loads((out / "results.json").read_text(encoding="utf-8"))
    assert res["study"] == STUDY and res["lab_version"] == lab.LAB_VERSION and set(res["verdicts"]) == {k for k, _, _ in run.FAMILY}
    assert "prefer_v14_over_v10" in res["switch_advice"] and res["layers"]["industry"] is None
    cs = json.loads((out / "cells_stock.json").read_text(encoding="utf-8"))
    c = cs["cells"]["63:beat"]
    assert set(c) >= {nm for nm, _, _ in lab.COMPARES} | {"expert_skill"} and set(c["expert_skill"]) == set(lab.MODELS14[1:])
    assert cs["cells"]["63:q"]["vs_v10"]["skill"] in (0.0, None)
    assert res["layers"]["stock"]["calib"] and res["layers"]["market"]["calib"]
    assert res["now"] and all(len(r["p_v14"]) == 3 and r["p_v14"] == r["p_v10"] for r in res["now"]["rows"])
    rep = (out / "REPORT.md").read_text(encoding="utf-8")
    assert "스모크" in rep and "## 판정 (V14 대 1판)" in rep and "다시 맞추기의 눈금" in rep and "10판보다 14판을 권하는 기준" in rep and "평가 불가" in rep
    assert len(res["limits"]) == len(run.LIMITS) and "열네 번째" in res["limits"][0]
    for name in ("results.json", "model.json", "cells_market.json", "cells_stock.json"):
        assert (out / name).stat().st_size < 256 * 1024, name
    for name in ("results.json", "model.json", "REPORT.md", "cells_stock.json", "cells_market.json", "library_stock.csv"):
        assert (out / name).read_bytes() == (d / "o3" / name).read_bytes(), name
    model = json.loads((out / "model.json").read_text(encoding="utf-8"))
    assert model["recal_rule"]["a_max"] == 0.5 and set(model["recal_rule"]["a_last"]) == {"market", "stock"} and set(model["layers"]) == {"market", "stock"}


def test_ledger_has_hypothesis():
    led = json.loads((ROOT / "research" / "frontier" / "hypotheses.json").read_text(encoding="utf-8"))
    hit = [h for h in led["hypotheses"] if h.get("study_id") == STUDY]
    assert len(hit) == 1 and hit[0]["id"] == "H-051" and hit[0]["parent"] == "desk-engine-v13"
    assert [h["status"] for h in led["hypotheses"] if h["id"] == "H-050"] == ["failed"]
