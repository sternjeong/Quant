"""desk-engine-v13 — 종목 시장 초과의 재무 순위 기울이기(lab v13)의 성질(아는 재무 순위만 평균, 고정 폭, 종목 층만, 배우는 값 없음·모르는 점은 그대로),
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
STUDY = "desk-engine-v13"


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
lab = _mod("desk_engine_lab_v13", "research/jobs/desk-engine-lab-v13/lab.py")
run6 = _mod("desk_engine_v6", "research/jobs/desk-engine-v6/run.py")
run12 = _mod("desk_engine_v12", "research/jobs/desk-engine-v12/run.py")
run = _mod("desk_engine_v13", f"research/jobs/{STUDY}/run.py")
t6 = _mod("desk_engine_v6_tests", "tests/test_desk_engine_v6.py")       # 가짜 자료 만들기(_panel·_lvix·_layers)만 빌려 쓴다


def test_constants_and_job_json():
    from core.research_jobs import validate_job

    assert run.FAMILY == run12.FAMILY == run6.FAMILY and run.ALPHA == 0.05 / 8 and run.LABELS == run6.LABELS
    assert (run.JUDGED_END, run.DATA_END) == (run12.JUDGED_END, run12.DATA_END)
    assert (run.SWITCH_MIN_PASS, run.SWITCH_WORST, run.PREFER_WORST_VS_V6) == (run12.SWITCH_MIN_PASS, run12.SWITCH_WORST, run12.PREFER_WORST_VS_V6)
    assert lab.K_FUND == {"market": 0.0, "industry": 0.0, "stock": 0.04} and lab.FUND_ITEMS == ("gp_assets", "rev_yoy", "ni_yoy")
    assert lab.MODELS13 == lab12.MODELS12 + ("V13",) and (lab.I_V10, lab.I_V12, lab.I_V13) == (13, 16, 17)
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
    assert a["propose_switch"] and a["prefer_v13_over_v10"] and (a["n_pass"], a["n_pass_v10"], a["n_judged"]) == (4, 4, 8)
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", -0.006, 0.0, "FAIL")})["propose_switch"]
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, -0.006, "FAIL")})["prefer_v13_over_v10"]
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, 0.0, "BEATS_V1")})["prefer_v13_over_v10"]
    zero = {k: dict(x, skill_vs_v10=0.0) for k, x in v.items()}
    assert not run.switch_advice(zero)["prefer_v13_over_v10"]                                      # 10판과 똑같으면 권하지 않는다(평균 > 0)


def test_verdicts_read_every_compare_key():
    stub = {"skill": 0.01, "p": 0.001, "grade": "강함", "evaluable": True, "eras": {"A": {"skill": 0.01}, "B": {"skill": 0.02}}}
    cells = {"cells": {cell: {nm: dict(stub) for nm, _, _ in lab.COMPARES} for _, _, cell in run.FAMILY}}
    v = run.verdicts_of({"market": cells, "industry": cells, "stock": cells})
    assert all(x["label"] == "BEATS_V1" and x["v10_label"] == "BEATS_V1" and x["skill_vs_v10"] == 0.01 for x in v.values())
    assert run.switch_advice(v)["n_pass"] == 8


def test_fund_rank_averages_known_items_only():
    nan = np.nan
    FR = np.array([[0.2, 0.9, 0.4, 0.6], [nan, 0.3, 0.1, nan], [nan, nan, 0.7, nan], [nan, nan, nan, nan]])   # gp_assets·rev_yoy·rev_acc·ni_yoy
    r = lab.fund_rank({"date": np.zeros(4, "datetime64[D]"), "FR": FR})
    assert np.allclose(r[:2], [(0.2 + 0.9 + 0.6) / 3, 0.3]) and np.isnan(r[2]) and np.isnan(r[3])           # rev_acc 는 쓰지 않는다
    assert np.isnan(lab.fund_rank({"date": np.zeros(2, "datetime64[D]")})).all()


def test_tilt_is_v12_function():
    assert lab.beat_tilt is lab12.beat_tilt
    t = lab.beat_tilt(np.full((2, lab.H), 0.5), np.array([1.0, np.nan]), lab.K_FUND["stock"])
    assert np.allclose(t[0] - 0.5, 0.02 * np.sqrt(np.asarray(lab.HORIZONS, float) / 63)) and np.allclose(t[1], 0.5)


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


def test_extend13_keeps_v12_and_changes_only_stock_beat():
    P, out = _out()
    for layer in ("market", "industry", "stock"):
        o12 = lab12.extend12(out, P, layer)
        o = lab.extend13(out, P, layer)
        assert o["FP"].shape[1] == o["LB"].shape[1] == o["FQ"].shape[1] == lab.M13
        assert np.array_equal(o["FP"][:, :lab12.M12], o12["FP"], equal_nan=True)
        assert np.array_equal(o["LQ"][:, lab.I_V13], out["LQ"][:, lab.I_V6])
        for e in range(len(lab.EVENTS)):
            same = np.array_equal(o["FP"][:, lab.I_V13, :, e], o12["FP"][:, lab.I_V10, :, e], equal_nan=True)
            assert same == (e != lab.I_BEAT or layer != "stock")
    o = lab.extend13(out, P, "stock")
    u = lab.fund_rank(P)
    d = o["FP"][:, lab.I_V13, :, lab.I_BEAT] - o["FP"][:, lab.I_V10, :, lab.I_BEAT]
    assert np.allclose(d[~np.isfinite(u)], 0) and np.all(d[u > 0.5] >= -1e-6) and np.all(d[u < 0.5] <= 1e-6)
    truth = lab.V.event_truth(P["RET"], P["MN"], P["EX"])
    assert np.allclose(o["LB"][:, lab.I_V13], (o["FP"][:, lab.I_V13].astype(float) - truth) ** 2, atol=1e-5, equal_nan=True)
    st = lab.beat_stats13(P, o, [("A", "2000-01-01", "2000-06-30"), ("B", "2000-07-01", "2030-12-31")], "2030-01-01")
    assert set(st) == {str(h) for h in lab.HORIZONS} and len(st["63"]["bins"]) == 5 and sum(b["n"] for b in st["63"]["bins"]) == st["63"]["n_known"]
    assert 0 < st["63"]["known_share"] <= 1
    k = int(np.flatnonzero(np.isfinite(u))[-1])
    p13 = lab.v13_live(out["FQ"][k, lab.I_V6], out["FP"][k, lab.I_V6], u[k], "stock")
    assert np.allclose(p13, o["FP"][k, lab.I_V13], atol=1e-6, equal_nan=True)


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
    d = tmp_path_factory.mktemp("v13")
    walk0, ext0 = lab.walk_one, lab.extend13
    try:
        def flaky(out, P, layer):
            if layer == "stock":
                raise KeyboardInterrupt
            return ext0(out, P, layer)

        mp.setattr(lab, "extend13", flaky)
        with pytest.raises(KeyboardInterrupt):
            run.main(["--smoke", "--out", str(d / "o0"), "--checkpoint", str(d / "c")])
        saved = sorted(p.name for p in (d / "c").iterdir())
        mp.setattr(lab, "extend13", ext0)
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
    assert "prefer_v13_over_v10" in res["switch_advice"] and res["layers"]["industry"] is None
    cs = json.loads((out / "cells_stock.json").read_text(encoding="utf-8"))
    c = cs["cells"]["63:beat"]
    assert set(c) >= {nm for nm, _, _ in lab.COMPARES} | {"expert_skill"} and set(c["expert_skill"]) == set(lab.MODELS13[1:])
    assert cs["cells"]["63:q"]["vs_v10"]["skill"] in (0.0, None) and cs["cells"]["63:dd15"]["vs_v10"]["skill"] in (0.0, None)
    assert res["layers"]["stock"]["beat"] and res["layers"]["market"]["beat"] == {}
    assert res["now"] and all(len(r["p_v13"]) == 3 and r["p_v13"] == r["p_v10"] for r in res["now"]["rows"])
    rep = (out / "REPORT.md").read_text(encoding="utf-8")
    assert "스모크" in rep and "## 판정 (V13 대 1판)" in rep and "재무 순위 5분위별" in rep and "10판보다 13판을 권하는 기준" in rep and "평가 불가" in rep
    assert len(res["limits"]) == len(run.LIMITS) and "열세 번째" in res["limits"][0]
    for name in ("results.json", "model.json", "cells_market.json", "cells_stock.json"):
        assert (out / name).stat().st_size < 256 * 1024, name
    for name in ("results.json", "model.json", "REPORT.md", "cells_stock.json", "cells_market.json", "library_stock.csv"):
        assert (out / name).read_bytes() == (d / "o3" / name).read_bytes(), name
    model = json.loads((out / "model.json").read_text(encoding="utf-8"))
    assert model["beat_rule"]["k_tilt"]["stock"] == 0.04 and set(model["layers"]) == {"market", "stock"}


def test_ledger_has_hypothesis():
    led = json.loads((ROOT / "research" / "frontier" / "hypotheses.json").read_text(encoding="utf-8"))
    hit = [h for h in led["hypotheses"] if h.get("study_id") == STUDY]
    assert len(hit) == 1 and hit[0]["id"] == "H-050" and hit[0]["parent"] == "desk-engine-v12"
    assert [h["status"] for h in led["hypotheses"] if h["id"] == "H-049"] == ["failed"]
