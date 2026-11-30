"""desk-engine-v10 — 이론 낙폭 확률(lab v10)의 성질(모의실험과 맞음·배우는 값 없음·6판이 모르는 점은 모름·기간 정합),
사전 등록 상수·job.json, 판정·제안 규칙, 작은 가짜 층으로 전 경로(결과·보고서·모형 → 실시간)와 체크포인트 이어받기, 장부.

스모크 전체 실행(약 6분)은 여기서 돌리지 않는다."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
STUDY = "desk-engine-v10"


def _mod(name, rel):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


lab6 = _mod("desk_engine_lab_v6", "research/jobs/desk-engine-lab-v6/lab.py")
lab = _mod("desk_engine_lab_v10", "research/jobs/desk-engine-lab-v10/lab.py")
run6 = _mod("desk_engine_v6", "research/jobs/desk-engine-v6/run.py")
run9 = _mod("desk_engine_v9", "research/jobs/desk-engine-v9/run.py")
run = _mod("desk_engine_v10", f"research/jobs/{STUDY}/run.py")
t6 = _mod("desk_engine_v6_tests", "tests/test_desk_engine_v6.py")       # 가짜 자료 만들기(_panel·_lvix·_layers)만 빌려 쓴다
Z = np.array([-1.2815515655446004, -0.6744897501960817, 0.0, 0.6744897501960817, 1.2815515655446004])


# ---------------------------------------------------------------- 사전 등록 상수
def test_constants_and_job_json():
    from core.research_jobs import validate_job

    assert run.FAMILY == run9.FAMILY == run6.FAMILY and run.ALPHA == 0.05 / 8 and run.LABELS == run6.LABELS
    assert (run.JUDGED_END, run.DATA_END) == (run9.JUDGED_END, run9.DATA_END)
    assert (run.SWITCH_MIN_PASS, run.SWITCH_WORST, run.PREFER_WORST_VS_V6) == (run9.SWITCH_MIN_PASS, run9.SWITCH_WORST, run9.PREFER_WORST_VS_V6)
    assert (lab.MIX, lab.BETA_DISCRETE) == (0.5, 0.5826) and lab.Z90 == pytest.approx(1.2815515655)
    assert lab.MODELS10 == lab6.MODELS6 + ("BAR10", "V10") and (lab.I_BAR10, lab.I_V10) == (12, 13)
    data = json.loads((ROOT / "research" / "jobs" / STUDY / "job.json").read_text(encoding="utf-8"))
    job, err = validate_job(data, STUDY, ROOT)
    assert not err and job is not None and data["resumable"] is True and data["max_runs"] >= 300
    assert {"results.json", "REPORT.md", "model.json", "cells_market.json", "cells_industry.json", "cells_stock.json"} <= set(data["outputs"])


def _verdict(label="BEATS_V1", skill=0.01, vs6=0.001, v6="BEATS_V1"):
    return {"label": label, "skill": skill, "skill_vs_v6": vs6, "v6_label": v6, "v5_label": "FAIL", "v3_label": "FAIL"}


def test_switch_and_prefer_advice():
    v = {f"K{i}": _verdict() for i in range(4)} | {f"F{i}": _verdict("FAIL", 0.0, 0.0, "FAIL") for i in range(4)}
    a = run.switch_advice(v)
    assert a["propose_switch"] and a["prefer_v10_over_v6"] and (a["n_pass"], a["n_pass_v6"], a["n_judged"]) == (4, 4, 8)
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", -0.006, 0.0, "FAIL")})["propose_switch"]
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, -0.006, "FAIL")})["prefer_v10_over_v6"]
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, 0.0, "BEATS_V1")})["prefer_v10_over_v6"]


# ---------------------------------------------------------------- 이론 낙폭 확률
def _q(mu_d, sd_d):
    """기간마다 정규 분위수: 하루 표류 mu_d·하루 σ sd_d."""
    hd = np.asarray(lab.HORIZONS, float)
    return mu_d * hd[:, None] + sd_d * np.sqrt(hd)[:, None] * Z[None, :]


@pytest.mark.parametrize("mu_d,sd_d", [(0.0, 0.02), (0.0004, 0.012), (-0.0005, 0.015)])
def test_barrier_matches_daily_simulation(mu_d, sd_d):
    rng = np.random.default_rng(3)
    p = lab.barrier_dd(_q(mu_d, sd_d))
    for hi, h in enumerate(lab.HORIZONS):
        c = np.cumsum(rng.normal(mu_d, sd_d, (20000, h)), axis=1)
        emp = (c.min(axis=1) <= lab.V.DD_LOG).mean()
        assert abs(p[hi] - emp) < 0.01 + 0.08 * emp, (h, p[hi], emp)


def test_barrier_shape_and_unknowns():
    q = _q(0.0003, 0.012)
    p = lab.barrier_dd(q)
    assert np.all(np.diff(p) > 0) and np.all((p >= 0) & (p <= 1))                                  # 긴 기간일수록 크다
    assert np.all(lab.barrier_dd(_q(0.0003, 0.02)) > p)                                             # 폭이 크면 크다
    assert np.all(lab.barrier_dd(_q(0.001, 0.012)) < p)                                             # 위로 표류하면 작다
    bad = q.copy()
    bad[1, 2] = np.nan
    bad[2, 4] = bad[2, 0]                                                                            # σ = 0
    pb = lab.barrier_dd(bad)
    assert np.isnan(pb[1]) and np.isnan(pb[2]) and np.isfinite(pb[[0, 3]]).all()


def test_v10_mix_and_monotone():
    p6 = np.array([[0.10, 0.05, np.nan, 0.30], [np.nan] * 4])
    pb = np.array([[0.20, 0.10, 0.40, 0.20], [np.nan, 0.2, np.nan, np.nan]])
    out = lab.v10_dd(p6, pb)
    assert np.allclose(out[0], [0.15, 0.15, 0.40, 0.40])                                            # 섞고, 짧은 기간보다 작아지지 않게
    assert np.isnan(out[1, [0, 2, 3]]).all() and out[1, 1] == pytest.approx(0.2)
    rng = np.random.default_rng(1)
    a, b = rng.random((50, 4)), rng.random((50, 4))
    o = lab.v10_dd(a, b)
    assert np.all(np.diff(o, axis=-1) >= 0) and np.all(o >= 0.5 * a + 0.5 * b - 1e-12)


def _out(n=60, seed=2):
    rng = np.random.default_rng(seed)
    d0 = np.datetime64("2000-01-03")
    dates = (d0 + np.arange(n) * 30).astype("datetime64[D]")
    END = dates[:, None] + (np.array(lab.HORIZONS) * 7 // 5)[None, :].astype("timedelta64[D]")
    q = _q(0.0003, 0.012)
    FQ = np.broadcast_to(q, (n, lab6.M6, lab.H, 5)).astype(np.float32).copy()
    FP = rng.random((n, lab6.M6, lab.H, len(lab.EVENTS))).astype(np.float32)
    FP[:5, lab.I_V6, :, lab.I_DD] = np.nan                                                          # 6판이 모르는 점
    P = {"date": dates, "END": END, "RET": rng.normal(0, 0.1, (n, lab.H)), "MN": -np.abs(rng.normal(0, 0.12, (n, lab.H))),
         "EX": rng.normal(0, 0.05, (n, lab.H))}
    out = {"FQ": FQ, "FP": FP, "LQ": rng.random((n, lab6.M6, lab.H)), "LB": rng.random((n, lab6.M6, lab.H, len(lab.EVENTS)))}
    return P, out


def test_extend10_changes_only_drawdown():
    P, out = _out()
    o = lab.extend10(out, P)
    assert o["FQ"].shape[1] == o["FP"].shape[1] == o["LQ"].shape[1] == o["LB"].shape[1] == lab.M10
    for i in (lab.I_BAR10, lab.I_V10):
        assert np.array_equal(o["FQ"][:, i], out["FQ"][:, lab.I_V6]) and np.array_equal(o["LQ"][:, i], out["LQ"][:, lab.I_V6])
        for e in range(len(lab.EVENTS)):
            if e != lab.I_DD:
                assert np.array_equal(o["FP"][:, i, :, e], out["FP"][:, lab.I_V6, :, e], equal_nan=True)
    assert np.isnan(o["FP"][:5, lab.I_BAR10, :, lab.I_DD]).all() and np.isnan(o["FP"][:5, lab.I_V10, :, lab.I_DD]).all()
    pb = lab.barrier_dd(out["FQ"][5:, lab.I_V6].astype(float))
    assert np.allclose(o["FP"][5:, lab.I_BAR10, :, lab.I_DD], pb, atol=1e-6)
    truth = lab.V.event_truth(P["RET"], P["MN"], P["EX"])
    assert np.allclose(o["LB"][:, lab.I_V10], (o["FP"][:, lab.I_V10].astype(float) - truth) ** 2, equal_nan=True, atol=1e-6)
    st = lab.dd_stats(P, o, [("A", "2000-01-01", "2002-12-31"), ("B", "2003-01-01", "2030-12-31")], "2030-01-01")
    assert set(st) == {str(h) for h in lab.HORIZONS} and set(st["63"]["by_era"]) == {"A", "B"} and st["63"]["n"] == 55
    pbar, p10 = lab.v10_live(out["FQ"][-1, lab.I_V6], out["FP"][-1, lab.I_V6])
    assert np.allclose(p10, o["FP"][-1, lab.I_V10], atol=1e-6, equal_nan=True) and np.allclose(pbar, pb[-1], atol=1e-6)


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
    d = tmp_path_factory.mktemp("v10")
    walk0, ext0 = lab.walk_one, lab.extend10
    try:
        # 첫 실행은 종목 층 합치기에서 끊긴다 — 종목 걸음은 모두 저장돼 있어야 한다
        def flaky(out, P):
            if len(P["names"]) == len(stock["names"]) and len(stock["names"]) > 1:
                raise KeyboardInterrupt
            return ext0(out, P)

        mp.setattr(lab, "extend10", flaky)
        with pytest.raises(KeyboardInterrupt):
            run.main(["--smoke", "--out", str(d / "o0"), "--checkpoint", str(d / "c")])
        saved = sorted(p.name for p in (d / "c").iterdir())
        mp.setattr(lab, "extend10", ext0)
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
    assert res["layers"]["industry"] is None and "cells" not in res
    assert set(res["layers"]["stock"]["dd"]) <= {str(h) for h in lab.HORIZONS}
    cs = json.loads((out / "cells_stock.json").read_text(encoding="utf-8"))
    c = cs["cells"]["63:dd15"]
    assert set(c) >= {nm for nm, _, _ in lab.COMPARES} | {"expert_skill"} and set(c["expert_skill"]) == set(lab.MODELS10[1:])
    q = cs["cells"]["63:q"]
    assert q["vs_v6"]["skill"] in (0.0, None)                                                     # 분위수는 6판 그대로
    assert res["now"] and len(res["now"]["rows"]) == 4 and all(len(r["p_v10"]) == 3 and len(r["q_v6"]) == 5 for r in res["now"]["rows"])
    rep = (out / "REPORT.md").read_text(encoding="utf-8")
    assert "스모크" in rep and "## 판정 (V10 대 1판)" in rep and "낙폭 확률의 눈금" in rep and "지금 읽기" in rep and "평가 불가" in rep
    assert len(res["limits"]) == len(run.LIMITS) and "열 번째" in res["limits"][0]
    for name in ("results.json", "model.json", "cells_market.json", "cells_stock.json"):
        assert (out / name).stat().st_size < 256 * 1024, name
    for name in ("results.json", "model.json", "REPORT.md", "cells_stock.json", "cells_market.json", "library_stock.csv"):
        assert (out / name).read_bytes() == (d / "o3" / name).read_bytes(), name                    # 이어받은 결과 = 처음부터
    assert sorted(p.name for p in (d / "c").iterdir()) == ["layer_market.pkl", "layer_stock.pkl", "walk_seconds.json"]


def test_small_model_carries_rule(small):
    d, _ = small
    model = json.loads((d / "o" / "model.json").read_text(encoding="utf-8"))
    assert model["study"] == STUDY and set(model["layers"]) == {"market", "stock"}
    assert model["dd_rule"]["mix_v6"] == 0.5 and model["dd_rule"]["monotone_over_horizons"] is True
    for layer in model["layers"].values():
        assert {"short", "long", "calibrate", "dd_harx"} <= set(layer)


def test_ledger_has_hypothesis():
    led = json.loads((ROOT / "research" / "frontier" / "hypotheses.json").read_text(encoding="utf-8"))
    hit = [h for h in led["hypotheses"] if h.get("study_id") == STUDY]
    assert len(hit) == 1 and hit[0]["id"] == "H-047" and hit[0]["parent"] == "desk-engine-v9"
    assert [h["status"] for h in led["hypotheses"] if h["id"] == "H-046"] == ["failed"]
