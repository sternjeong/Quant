"""desk-engine-v9 — 눈금 고치기(lab v9)의 성질(처음엔 6판 그대로·미래를 보지 않음·넓은 구간은 좁히고 과신은 당김·분위수 순서 유지),
사전 등록 상수·job.json, 판정·제안 규칙, 작은 가짜 층으로 전 경로(결과·보고서·모형 → 실시간 눈금)와 체크포인트 이어받기, 장부.

스모크 전체 실행(약 6분)은 여기서 돌리지 않는다."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
STUDY = "desk-engine-v9"


def _mod(name, rel):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


lab6 = _mod("desk_engine_lab_v6", "research/jobs/desk-engine-lab-v6/lab.py")
lab = _mod("desk_engine_lab_v9", "research/jobs/desk-engine-lab-v9/lab.py")
run6 = _mod("desk_engine_v6", "research/jobs/desk-engine-v6/run.py")
run8 = _mod("desk_engine_v8", "research/jobs/desk-engine-v8/run.py")
run = _mod("desk_engine_v9", f"research/jobs/{STUDY}/run.py")
t6 = _mod("desk_engine_v6_tests", "tests/test_desk_engine_v6.py")       # 가짜 자료 만들기(_panel·_lvix·_layers)만 빌려 쓴다


# ---------------------------------------------------------------- 사전 등록 상수
def test_constants_and_job_json():
    from core.research_jobs import validate_job

    assert run.FAMILY == run8.FAMILY == run6.FAMILY and run.ALPHA == 0.05 / 8 and run.LABELS == run6.LABELS
    assert (run.JUDGED_END, run.DATA_END) == (run8.JUDGED_END, run8.DATA_END)
    assert (run.SWITCH_MIN_PASS, run.SWITCH_WORST, run.PREFER_WORST_VS_V6) == (run8.SWITCH_MIN_PASS, run8.SWITCH_WORST, run8.PREFER_WORST_VS_V6)
    assert lab.FORGET == 0.99 and (lab.LOW, lab.HIGH) == ((0, 1), (3, 4)) and lab.TAUS == (0.1, 0.25, 0.5, 0.75, 0.9)
    assert len(lab.GRID_S) == 31 and (lab.GRID_S[0], lab.GRID_S[-1]) == (0.70, 1.30) and 1.0 in lab.GRID_S
    assert len(lab.GRID_T) == 21 and (lab.GRID_T[0], lab.GRID_T[-1]) == (0.50, 1.50) and 1.0 in lab.GRID_T
    assert lab.MODELS9 == lab6.MODELS6 + ("V9",) and lab.I_V9 == 12
    data = json.loads((ROOT / "research" / "jobs" / STUDY / "job.json").read_text(encoding="utf-8"))
    job, err = validate_job(data, STUDY, ROOT)
    assert not err and job is not None and data["resumable"] is True and data["max_runs"] >= 300
    assert {"results.json", "REPORT.md", "model.json", "cells_market.json", "cells_industry.json", "cells_stock.json"} <= set(data["outputs"])


def _verdict(label="BEATS_V1", skill=0.01, vs6=0.001, v6="BEATS_V1"):
    return {"label": label, "skill": skill, "skill_vs_v6": vs6, "v6_label": v6, "v5_label": "FAIL", "v3_label": "FAIL"}


def test_switch_and_prefer_advice():
    v = {f"K{i}": _verdict() for i in range(4)} | {f"F{i}": _verdict("FAIL", 0.0, 0.0, "FAIL") for i in range(4)}
    a = run.switch_advice(v)
    assert a["propose_switch"] and a["prefer_v9_over_v6"] and (a["n_pass"], a["n_pass_v6"], a["n_judged"]) == (4, 4, 8)
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", -0.006, 0.0, "FAIL")})["propose_switch"]
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, -0.006, "FAIL")})["prefer_v9_over_v6"]
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, 0.0, "BEATS_V1")})["prefer_v9_over_v6"]


# ---------------------------------------------------------------- 눈금
def test_spread_and_temper():
    q = np.array([[-0.2, -0.1, 0.0, 0.1, 0.2]])
    s = lab.spread(q, 0.5, 1.2)
    assert np.allclose(s, [[-0.1, -0.05, 0.0, 0.12, 0.24]]) and np.all(np.diff(s, axis=-1) > 0)
    assert np.allclose(lab.spread(q, 1.0, 1.0), q)
    p = np.array([0.1, 0.5, 0.9, np.nan])
    assert np.allclose(lab.temper(p, 1.0)[:3], p[:3]) and np.isnan(lab.temper(p, 0.5)[3])
    t = lab.temper(p, 0.5)
    assert t[0] > 0.1 and t[1] == pytest.approx(0.5) and t[2] < 0.9                                     # t < 1 이면 50% 쪽으로


def _toy(n_dates=300, per=3, seed=1, width=2.0, slope=0.5):
    """참 분포 N(0, 1) 인데 6판 분위수는 width 배 넓고, 6판 확률은 참 logit 의 1/slope 배(과신)."""
    rng = np.random.default_rng(seed)
    d0 = np.datetime64("2000-01-03")
    dates = np.repeat(d0 + np.arange(n_dates) * 7, per).astype("datetime64[D]")
    n = len(dates)
    hd = np.array(lab.HORIZONS) * 7 // 5
    END = dates[:, None] + hd[None, :].astype("timedelta64[D]")
    z = np.array([-1.2816, -0.6745, 0.0, 0.6745, 1.2816])
    FQ6 = np.broadcast_to(width * z, (n, lab.H, 5)).copy()
    RET = rng.normal(size=(n, lab.H))
    lat = rng.normal(0, 1.0, n)
    p_true = lab.sigmoid(lat)
    FP6 = np.full((n, lab.H, len(lab.EVENTS)), np.nan)
    FP6[:, :, 1] = lab.sigmoid(lat / slope)[:, None]
    MN = np.where(rng.random((n, lab.H)) < p_true[:, None], -0.5, -0.01)
    EX = np.full((n, lab.H), np.nan)
    P = {"date": dates, "END": END, "RET": RET, "MN": MN, "EX": EX}
    return P, FQ6, FP6


def test_calib_starts_at_v6_and_learns_width_and_temperature():
    P, FQ6, FP6 = _toy()
    c = lab.calib_walk(P, FQ6, FP6)
    assert c["s_lo"][0, 0] == c["s_hi"][0, 0] == 1.0 and c["t"][0, 0, 1] == 1.0                        # 처음은 6판 그대로
    assert np.allclose(c["FQ9"][:3], FQ6[:3]) and np.allclose(c["FP9"][:3], FP6[:3].astype(np.float32), equal_nan=True)
    assert c["s_lo"][-1, 0] == c["s_hi"][-1, 0] == 0.70                                         # 두 배 넓으면 좁힌다(격자 끝 0.70 쪽)
    assert c["t"][-1, 0, 1] <= 0.65                                                                     # 과신이면 당긴다
    assert np.all(c["t"][:, :, 0] == 1.0) and np.isnan(c["FP9"][:, :, 0]).all()                          # 확률이 없는 사건은 그대로
    assert np.all(np.diff(c["FQ9"], axis=-1) > 0)


def test_calib_ties_prefer_one_and_uses_only_resolved_outcomes():
    P, FQ6, FP6 = _toy(width=1.0, slope=1.0)
    c = lab.calib_walk(P, FQ6, FP6)
    assert 0.9 <= np.median(c["s_lo"][-50:, 0]) <= 1.1 and 0.85 <= np.median(c["t"][-50:, 0, 1]) <= 1.15
    k = 150 * 3
    D = P["date"][k]
    P2 = {kk: v.copy() for kk, v in P.items()}
    late = P["END"][:, 0] > D
    P2["RET"][late] *= 3.0
    c2 = lab.calib_walk(P2, FQ6, FP6)
    same = P["date"] <= D
    assert np.array_equal(c2["FQ9"][same, 0], c["FQ9"][same, 0])
    assert not np.array_equal(c2["FQ9"][~same, 0], c["FQ9"][~same, 0])
    zero = lab.calib_walk({**P, "END": np.full(P["END"].shape, np.datetime64("NaT", "D"))}, FQ6, FP6)
    assert np.all(zero["s_lo"] == 1.0) and np.all(zero["t"] == 1.0)                                     # 실현된 점이 없으면 끝까지 6판


def test_extend9_and_stats_and_live():
    P, FQ6, FP6 = _toy(n_dates=80)
    n = len(P["date"])
    rng = np.random.default_rng(2)
    out = {"FQ": np.repeat(FQ6[:, None], lab6.M6, 1).astype(np.float32), "FP": np.repeat(FP6[:, None], lab6.M6, 1).astype(np.float32),
           "LQ": rng.random((n, lab6.M6, lab.H)), "LB": rng.random((n, lab6.M6, lab.H, len(lab.EVENTS)))}
    c = lab.calib_walk(P, out["FQ"][:, lab.I_V6], out["FP"][:, lab.I_V6])
    o = lab.extend9(out, c, P)
    assert o["FQ"].shape[1] == lab.M9 and np.array_equal(o["FQ"][:, lab.I_V9], c["FQ9"]) and np.array_equal(o["FP"][:, lab.I_V9], c["FP9"], equal_nan=True)
    assert np.allclose(o["LQ"][:, lab.I_V9, 1], lab.V.pinball(P["RET"][:, 1], c["FQ9"][:, 1].astype(float)))
    assert np.allclose(o["LB"][:, lab.I_V9], (c["FP9"].astype(float) - c["truth"]) ** 2, equal_nan=True)
    has = np.isfinite(out["FP"][:, lab.I_V6]).any(axis=0)
    st = lab.calib_stats(c, [("A", "2000-01-01", "2000-12-31"), ("B", "2001-01-01", "2030-12-31")], has)
    assert set(st["spread"]) == {str(h) for h in lab.HORIZONS} and set(st["temper"]) == {f"{h}:dd15" for h in lab.HORIZONS}
    assert set(st["spread"]["21"]["s_lo"]["by_era"]) == {"A", "B"}
    q9, p9 = lab.calib_live(FQ6[-1], FP6[-1], st)
    assert np.allclose(q9, c["FQ9"][-1], atol=1e-5) and np.allclose(p9[:, 1], c["FP9"][-1, :, 1], atol=1e-5)
    q0, p0 = lab.calib_live(FQ6[-1], FP6[-1], {"spread": {}, "temper": {}})
    assert np.array_equal(q0, FQ6[-1]) and np.array_equal(p0, FP6[-1], equal_nan=True)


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
    d = tmp_path_factory.mktemp("v9")
    walk0, cal0 = lab.walk_one, lab.calib_walk
    try:
        # 첫 실행은 종목 층 눈금에서 끊긴다 — 종목 걸음은 모두 저장돼 있어야 한다
        def flaky(P, FQ6, FP6, progress=None):
            if len(P["names"]) == len(stock["names"]) and len(stock["names"]) > 1:
                raise KeyboardInterrupt
            return cal0(P, FQ6, FP6, progress)

        mp.setattr(lab, "calib_walk", flaky)
        with pytest.raises(KeyboardInterrupt):
            run.main(["--smoke", "--out", str(d / "o0"), "--checkpoint", str(d / "c")])
        saved = sorted(p.name for p in (d / "c").iterdir())
        mp.setattr(lab, "calib_walk", cal0)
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
    cb = res["layers"]["stock"]["calib"]
    assert set(cb["spread"]) == {str(h) for h in lab.HORIZONS} and "63:beat" in cb["temper"]
    assert "63:beat" not in res["layers"]["market"]["calib"]["temper"]                                  # 시장 층에는 시장 초과가 없다
    cs = json.loads((out / "cells_stock.json").read_text(encoding="utf-8"))
    c = cs["cells"]["63:q"]
    assert set(c["coverage80"]) == set(c["coverage50"]) == {"ENS1", "V6", "V9"}
    assert set(cs["cells"]["63:dd15"]) >= {nm for nm, _, _ in lab.COMPARES} | {"expert_skill"}
    assert set(cs["cells"]["63:dd15"]["expert_skill"]) == set(lab.MODELS9[1:])
    assert res["now"] and len(res["now"]["rows"]) == 4 and all(len(r["p_v9"]) == 3 and len(r["q_v9"]) == 5 for r in res["now"]["rows"])
    rep = (out / "REPORT.md").read_text(encoding="utf-8")
    assert "스모크" in rep and "## 판정 (V9 대 1판)" in rep and "구간 적중" in rep and "확률 온도" in rep and "지금 읽기" in rep and "평가 불가" in rep
    assert len(res["limits"]) == len(run.LIMITS) and "아홉 번째" in res["limits"][0]
    for name in ("results.json", "model.json", "cells_market.json", "cells_stock.json"):
        assert (out / name).stat().st_size < 256 * 1024, name
    for name in ("results.json", "model.json", "REPORT.md", "cells_stock.json", "cells_market.json", "library_stock.csv"):
        assert (out / name).read_bytes() == (d / "o3" / name).read_bytes(), name                    # 이어받은 결과 = 처음부터
    assert sorted(p.name for p in (d / "c").iterdir()) == ["layer_market.pkl", "layer_stock.pkl", "walk_seconds.json"]


def test_small_model_carries_calibration(small):
    d, _ = small
    model = json.loads((d / "o" / "model.json").read_text(encoding="utf-8"))
    assert model["study"] == STUDY and set(model["layers"]) == {"market", "stock"}
    for layer in model["layers"].values():
        assert layer["calib"]["spread"] and layer["calib"]["temper"] and {"short", "long", "calibrate", "dd_harx"} <= set(layer)


def test_ledger_has_hypothesis():
    led = json.loads((ROOT / "research" / "frontier" / "hypotheses.json").read_text(encoding="utf-8"))
    hit = [h for h in led["hypotheses"] if h.get("study_id") == STUDY]
    assert len(hit) == 1 and hit[0]["id"] == "H-046" and hit[0]["parent"] == "desk-engine-v8"
    assert [h["status"] for h in led["hypotheses"] if h["id"] == "H-045"] == ["failed"]
