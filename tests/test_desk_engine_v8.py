"""desk-engine-v8 — 동적 모형 평균(lab v8)의 성질(처음엔 같은 무게·미래를 보지 않음·좋은 후보로 무게가 감·V8 = V6 분위수), 사전 등록 상수·job.json,
판정·제안 규칙, 작은 가짜 층으로 전 경로(결과·보고서·모형 → 실시간 섞기)와 체크포인트 이어받기, 장부.

스모크 전체 실행(약 6분)은 여기서 돌리지 않는다."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
STUDY = "desk-engine-v8"


def _mod(name, rel):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


lab6 = _mod("desk_engine_lab_v6", "research/jobs/desk-engine-lab-v6/lab.py")
lab7 = _mod("desk_engine_lab_v7", "research/jobs/desk-engine-lab-v7/lab.py")
lab = _mod("desk_engine_lab_v8", "research/jobs/desk-engine-lab-v8/lab.py")
run6 = _mod("desk_engine_v6", "research/jobs/desk-engine-v6/run.py")
run7 = _mod("desk_engine_v7", "research/jobs/desk-engine-v7/run.py")
run = _mod("desk_engine_v8", f"research/jobs/{STUDY}/run.py")
t6 = _mod("desk_engine_v6_tests", "tests/test_desk_engine_v6.py")       # 가짜 자료 만들기(_panel·_lvix·_layers)만 빌려 쓴다


# ---------------------------------------------------------------- 사전 등록 상수
def test_constants_and_job_json():
    from core.research_jobs import validate_job

    assert run.FAMILY == run7.FAMILY == run6.FAMILY and run.ALPHA == 0.05 / 8 and run.LABELS == run6.LABELS
    assert (run.JUDGED_END, run.DATA_END) == (run7.JUDGED_END, run7.DATA_END)
    assert (run.SWITCH_MIN_PASS, run.SWITCH_WORST, run.PREFER_WORST_VS_V6) == (run7.SWITCH_MIN_PASS, run7.SWITCH_WORST, run7.PREFER_WORST_VS_V6)
    assert (lab.FORGET, lab.OVERLAP_UNIT, lab.P_CLIP) == (0.99, 21, 1e-3)
    assert lab.POOL_NAMES == ("ENS1", "HARX6", "ENS6", "V6", "V7")
    assert lab.MODELS8 == lab7.MODELS7 + ("EQ8", "V8") and (lab.I_EQ8, lab.I_V8) == (13, 14) and lab.I_V7 == lab7.I_V7
    data = json.loads((ROOT / "research" / "jobs" / STUDY / "job.json").read_text(encoding="utf-8"))
    job, err = validate_job(data, STUDY, ROOT)
    assert not err and job is not None and data["resumable"] is True and data["max_runs"] >= 300
    assert {"results.json", "REPORT.md", "model.json", "cells_market.json", "cells_industry.json", "cells_stock.json"} <= set(data["outputs"])


def _verdict(label="BEATS_V1", skill=0.01, vs6=0.001, v6="BEATS_V1"):
    return {"label": label, "skill": skill, "skill_vs_v6": vs6, "v6_label": v6, "v5_label": "FAIL", "v3_label": "FAIL", "v7_label": "FAIL",
            "eq_label": label}


def test_switch_and_prefer_advice():
    v = {f"K{i}": _verdict() for i in range(4)} | {f"F{i}": _verdict("FAIL", 0.0, 0.0, "FAIL") for i in range(4)}
    a = run.switch_advice(v)
    assert a["propose_switch"] and a["prefer_v8_over_v6"] and (a["n_pass"], a["n_pass_v6"], a["n_pass_eq"], a["n_judged"]) == (4, 4, 4, 8)
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", -0.006, 0.0, "FAIL")})["propose_switch"]
    b = run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, -0.006, "FAIL")})
    assert b["propose_switch"] and not b["prefer_v8_over_v6"]
    c = run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, 0.0, "BEATS_V1")})
    assert c["propose_switch"] and not c["prefer_v8_over_v6"]
    assert not run.switch_advice({k: dict(x, skill_vs_v6=-0.001) for k, x in v.items()})["prefer_v8_over_v6"]


# ---------------------------------------------------------------- 동적 모형 평균
def _toy(n_dates=300, per=3, seed=1):
    """기준일 n_dates 개 × 자산 per 개. 참 확률 q 를 아는 후보(V6 자리)와 0.5 만 내는 후보들. END = 기준일 + 기간(일)."""
    rng = np.random.default_rng(seed)
    d0 = np.datetime64("2000-01-03")
    dates = np.repeat(d0 + np.arange(n_dates) * 7, per).astype("datetime64[D]")
    n = len(dates)
    hd = np.array(lab.HORIZONS) * 7 // 5
    END = dates[:, None] + hd[None, :].astype("timedelta64[D]")
    q = np.clip(0.5 + 0.35 * rng.normal(size=n), 0.05, 0.95)
    RET = np.where(rng.random((n, lab.H)) < q[:, None], 0.05, -0.05)
    MN = np.where(rng.random((n, lab.H)) < 0.3, -0.5, -0.01)
    EX = np.where(rng.random((n, lab.H)) < 0.5, 0.02, -0.02)
    FP = np.full((n, lab7.M7, lab.H, len(lab.EVENTS)), 0.5, dtype=np.float32)
    FP[:, lab.I_V6, :, 0] = q[:, None]
    P = {"date": dates, "END": END, "RET": RET, "MN": MN, "EX": EX}
    return P, FP


def test_dma_starts_equal_and_moves_to_the_better_candidate():
    P, FP = _toy()
    d = lab.dma_walk(P, FP)
    W = d["W"]
    k6 = lab.POOL.index(lab.I_V6)
    assert np.allclose(W[0, :, 0], 1.0 / len(lab.POOL))                                              # 처음은 같은 무게
    assert np.allclose(d["FP8"][:3], d["EQ8"][:3])
    assert W[-1, 0, 0, k6] > 0.6 and W[-1, 0, 0, k6] > W[-1, 3, 0, k6]                                  # 21일 칸이 252일 칸(21/252 배)보다 빨리 옮겨 간다
    truth = d["truth"][:, 0, 0]
    late = np.arange(len(truth)) > len(truth) // 2
    b8 = np.nanmean((d["FP8"][late, 0, 0] - truth[late]) ** 2)
    beq = np.nanmean((d["EQ8"][late, 0, 0] - truth[late]) ** 2)
    assert b8 < beq
    assert np.allclose(W[-1, 0, 1], 1.0 / len(lab.POOL))                                               # 모두 같은 확률이면 무게도 같다


def test_dma_uses_only_resolved_outcomes():
    P, FP = _toy()
    d = lab.dma_walk(P, FP)
    k = 150 * 3
    D = P["date"][k]
    P2 = {kk: v.copy() for kk, v in P.items()}
    late = P["END"][:, 0] > D
    P2["RET"][late] *= -1
    d2 = lab.dma_walk(P2, FP)
    same = P["date"] <= D
    assert np.array_equal(d2["FP8"][same, 0], d["FP8"][same, 0])
    assert not np.array_equal(d2["FP8"][~same, 0], d["FP8"][~same, 0])


def test_dma_renormalises_over_known_candidates_and_skips_absent_ones():
    P, FP = _toy(n_dates=60)
    FP[:, lab.I_HARX6, :, 2] = np.nan                                                                   # 시장 초과를 한 번도 안 내는 후보
    FP[:5, lab.I_ENS1, 0, 0] = np.nan                                                                   # 몇 점에서만 모르는 후보
    d = lab.dma_walk(P, FP)
    kh = lab.POOL.index(lab.I_HARX6)
    assert np.all(d["W"][:, :, 2, kh] == 0) and np.allclose(d["W"][:, :, 2].sum(axis=-1), 1.0)
    assert np.isfinite(d["FP8"][:5, 0, 0]).all() and np.isfinite(d["EQ8"]).all()
    FPn = FP.copy()
    FPn[:, list(lab.POOL), :, 1] = np.nan
    dn = lab.dma_walk(P, FPn)
    assert np.isnan(dn["FP8"][:, :, 1]).all() and np.isnan(dn["W"][:, :, 1]).all()
    st = lab.dma_stats(dn, [("A", "2000-01-01", "2010-12-31")])
    assert "21:dd15" not in st["mean"] and "21:up" in st["mean"] and st["pool"] == list(lab.POOL_NAMES)


def test_extend8_keeps_v6_quantiles_and_scores_mixtures():
    P, FP = _toy(n_dates=80)
    n = len(P["date"])
    rng = np.random.default_rng(2)
    o7 = {"FQ": rng.normal(size=(n, lab7.M7, lab.H, len(lab.TAUS))).astype(np.float32), "FP": FP,
          "LQ": rng.random((n, lab7.M7, lab.H)), "LB": rng.random((n, lab7.M7, lab.H, len(lab.EVENTS)))}
    d = lab.dma_walk(P, FP)
    o = lab.extend8(o7, d)
    assert o["FQ"].shape[1] == lab.M8 and np.array_equal(o["FQ"][:, lab.I_V8], o7["FQ"][:, lab.I_V6])
    assert np.array_equal(o["LQ"][:, lab.I_EQ8], o7["LQ"][:, lab.I_V6]) and np.array_equal(o["FP"][:, lab.I_V8], d["FP8"])
    assert np.allclose(o["LB"][:, lab.I_V8], (d["FP8"].astype(float) - d["truth"]) ** 2, equal_nan=True)
    assert np.array_equal(o["LB"][:, : lab7.M7], o7["LB"])
    st = lab.dma_stats(d, [("A", "2000-01-01", "2000-12-31"), ("B", "2001-01-01", "2030-12-31")])
    w = st["last"]["21:up"]
    live = lab.dma_live({nm: FP[-1, i] for nm, i in zip(lab.POOL_NAMES, lab.POOL)}, st["last"])
    assert live[0, 0] == pytest.approx(float(d["FP8"][-1, 0, 0]), abs=1e-3) and len(w) == len(lab.POOL)
    assert set(st["by_era"]["21:up"]) == {"A", "B"}
    eq = lab.dma_live({"V6": FP[-1, lab.I_V6], "ENS1": FP[-1, lab.I_ENS1]}, {})                         # 무게가 없으면 아는 후보끼리 같은 무게
    assert eq[0, 0] == pytest.approx(float((FP[-1, lab.I_V6, 0, 0] + FP[-1, lab.I_ENS1, 0, 0]) / 2))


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
    mp.setattr(lab7, "MIN_ROWS", 60)
    mp.setattr(lab7, "MIN_CLASS", 5)
    d = tmp_path_factory.mktemp("v8")
    walk0, dma0 = lab.walk_one, lab.dma_walk
    try:
        # 첫 실행은 종목 층 섞기에서 끊긴다 — 종목 걸음은 모두 저장돼 있어야 한다
        def flaky(P, FP, progress=None):
            if len(P["names"]) == len(stock["names"]) and len(stock["names"]) > 1:
                raise KeyboardInterrupt
            return dma0(P, FP, progress)

        mp.setattr(lab, "dma_walk", flaky)
        with pytest.raises(KeyboardInterrupt):
            run.main(["--smoke", "--out", str(d / "o0"), "--checkpoint", str(d / "c")])
        saved = sorted(p.name for p in (d / "c").iterdir())
        mp.setattr(lab, "dma_walk", dma0)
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
    dm = res["layers"]["stock"]["dma"]
    assert dm["pool"] == list(lab.POOL_NAMES) and all(abs(sum(w) - 1) < 1e-3 for w in dm["last"].values())
    assert "21:beat" not in res["layers"]["market"]["dma"]["mean"]                                     # 시장 층에는 시장 초과가 없다
    cs = json.loads((out / "cells_stock.json").read_text(encoding="utf-8"))
    c = cs["cells"]["63:q"]
    assert c["vs_v6"]["skill"] == pytest.approx(0.0, abs=1e-12) and c["vs_eq"]["skill"] == pytest.approx(0.0, abs=1e-12)
    assert set(cs["cells"]["63:dd15"]) >= {nm for nm, _, _ in lab.COMPARES} | {"expert_skill"}
    assert set(cs["cells"]["63:dd15"]["expert_skill"]) == set(lab.MODELS8[1:])
    assert res["now"] and len(res["now"]["rows"]) == 4 and all(len(r["p_v8"]) == 3 for r in res["now"]["rows"])
    cells = {k: dict(c, vs_v1=dict(c["vs_v1"], evaluable=True, p=c["vs_v1"]["p"] if c["vs_v1"]["p"] is not None else 1.0)) for k, c in cs["cells"].items()}
    v = run.verdicts_of({"stock": {"cells": cells}})["STK_DD63"]                                      # 가짜 자료는 평가 불가라 칸을 평가 가능으로 바꿔 본다
    assert v["label"] in ("BEATS_V1", "FAIL") and {"skill_vs_v7", "skill_vs_eq", "v7_label", "eq_label", "eq_skill_vs_v1"} <= set(v)
    rep = (out / "REPORT.md").read_text(encoding="utf-8")
    assert "스모크" in rep and "## 판정 (V8 대 1판)" in rep and "섞기 무게" in rep and "지금 읽기" in rep and "평가 불가" in rep
    assert len(res["limits"]) == len(run.LIMITS) and "여덟 번째" in res["limits"][0]
    for name in ("results.json", "model.json", "cells_market.json", "cells_stock.json"):
        assert (out / name).stat().st_size < 256 * 1024, name
    for name in ("results.json", "model.json", "REPORT.md", "cells_stock.json", "cells_market.json", "library_stock.csv"):
        assert (out / name).read_bytes() == (d / "o3" / name).read_bytes(), name                    # 이어받은 결과 = 처음부터
    assert sorted(p.name for p in (d / "c").iterdir()) == ["layer_market.pkl", "layer_stock.pkl", "walk_seconds.json"]


def test_small_model_carries_weights(small):
    d, _ = small
    model = json.loads((d / "o" / "model.json").read_text(encoding="utf-8"))
    assert model["study"] == STUDY and set(model["layers"]) == {"market", "stock"}
    for layer in model["layers"].values():
        assert layer["dma"]["last"] and layer["recal"]["fits"] and {"short", "long", "calibrate", "dd_harx"} <= set(layer)


def test_ledger_has_hypothesis():
    led = json.loads((ROOT / "research" / "frontier" / "hypotheses.json").read_text(encoding="utf-8"))
    hit = [h for h in led["hypotheses"] if h.get("study_id") == STUDY]
    assert len(hit) == 1 and hit[0]["id"] == "H-045" and hit[0]["parent"] == "desk-engine-v7"
    assert [h["status"] for h in led["hypotheses"] if h["id"] == "H-044"] == ["failed"]
