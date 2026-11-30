"""desk-engine-v7 — 재보정 층(lab v7)의 성질(6판 쪽 능형·미래를 보지 않음·V7 = V6 분위수), 사전 등록 상수·job.json, 판정·제안 규칙,
작은 가짜 층으로 전 경로(결과·보고서·모형 → 실시간 재보정)와 체크포인트 이어받기, 장부.

스모크 전체 실행(약 6분)은 여기서 돌리지 않는다."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
STUDY = "desk-engine-v7"


def _mod(name, rel):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


lab6 = _mod("desk_engine_lab_v6", "research/jobs/desk-engine-lab-v6/lab.py")
lab = _mod("desk_engine_lab_v7", "research/jobs/desk-engine-lab-v7/lab.py")
run6 = _mod("desk_engine_v6", "research/jobs/desk-engine-v6/run.py")
run = _mod("desk_engine_v7", f"research/jobs/{STUDY}/run.py")
t6 = _mod("desk_engine_v6_tests", "tests/test_desk_engine_v6.py")       # 가짜 자료 만들기(_panel·_lvix·_layers)만 빌려 쓴다


# ---------------------------------------------------------------- 사전 등록 상수
def test_constants_and_job_json():
    from core.research_jobs import validate_job

    assert run.FAMILY == run6.FAMILY and run.ALPHA == 0.05 / 8 and run.LABELS == run6.LABELS
    assert (run.JUDGED_END, run.DATA_END) == (run6.JUDGED_END, run6.DATA_END)
    assert (run.SWITCH_MIN_PASS, run.SWITCH_WORST, run.PREFER_WORST_VS_V6) == (run6.SWITCH_MIN_PASS, run6.SWITCH_WORST, run6.PREFER_WORST_VS_V5)
    assert lab.FEATS_MKT == ("z", "ddp", "gap", "vgap") and lab.FEATS_XS == ("z", "ddp", "gap", "mom", "rev", "trend")
    assert (lab.RIDGE, lab.RIDGE_PER_H, lab.MIN_ROWS, lab.MIN_CLASS, lab.P_CLIP, lab.GAP_CLIP) == (50.0, 21, 240, 20, 1e-3, 2.0)
    assert [lab.ridge_of(i) for i in range(lab.H)] == [50.0, 150.0, 300.0, 600.0]
    assert lab.MODELS7 == lab6.MODELS6 + ("V7",) and lab.I_V7 == 12 and lab.I_V6 == lab6.I_V6
    data = json.loads((ROOT / "research" / "jobs" / STUDY / "job.json").read_text(encoding="utf-8"))
    job, err = validate_job(data, STUDY, ROOT)
    assert not err and job is not None and data["resumable"] is True and data["max_runs"] >= 300
    assert {"results.json", "REPORT.md", "model.json", "cells_market.json", "cells_industry.json", "cells_stock.json"} <= set(data["outputs"])


def _verdict(label="BEATS_V1", skill=0.01, vs6=0.001, v6="BEATS_V1"):
    return {"label": label, "skill": skill, "skill_vs_v6": vs6, "v6_label": v6, "v5_label": "FAIL", "v3_label": "FAIL"}


def test_switch_and_prefer_advice():
    v = {f"K{i}": _verdict() for i in range(4)} | {f"F{i}": _verdict("FAIL", 0.0, 0.0, "FAIL") for i in range(4)}
    a = run.switch_advice(v)
    assert a["propose_switch"] and a["prefer_v7_over_v6"] and (a["n_pass"], a["n_pass_v6"], a["n_judged"]) == (4, 4, 8)
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", -0.006, 0.0, "FAIL")})["propose_switch"]
    b = run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, -0.006, "FAIL")})
    assert b["propose_switch"] and not b["prefer_v7_over_v6"]
    c = run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, 0.0, "BEATS_V1")})
    assert c["propose_switch"] and not c["prefer_v7_over_v6"]
    assert not run.switch_advice({k: dict(x, skill_vs_v6=-0.001) for k, x in v.items()})["prefer_v7_over_v6"]
    d = {"p": 0.001, "eras": {"A": {"skill": 0.01}, "B": {"skill": -0.0001}}}
    assert not run._passes(d) and run._passes(dict(d, eras={"A": {"skill": 0.01}}))


# ---------------------------------------------------------------- 재보정
def test_offset_logistic_shrinks_to_v6_and_learns_signal():
    rng = np.random.default_rng(0)
    n = 4000
    off = rng.normal(-1.0, 0.8, n)
    x = rng.normal(size=n)
    y = (rng.random(n) < lab.sigmoid(off + 1.0 * x)).astype(float)
    X = np.column_stack([off, x])
    f = lab.fit_offset_logistic(X, off, y, ridge=50.0)
    assert f["beta"][2] > 0.6 and abs(f["beta"][1]) < 0.2                                       # 입력의 신호는 배우고, 이미 맞는 logit p6 의 기울기는 그대로
    g = lab.fit_offset_logistic(X, off, y, ridge=1e9)
    assert np.allclose(g["beta"], 0.0, atol=1e-5)
    assert np.allclose(lab.apply_fit(g, X, off), lab.sigmoid(off), atol=1e-5)                     # 아주 강한 능형이면 6판 그대로
    assert lab.fit_offset_logistic(X, off, y, beta0=f["beta"])["iters"] <= f["iters"]            # 앞 계수에서 시작하면 더 빨리 끝난다


def _toy(n_dates=400, per=3, seed=1):
    """기준일 n_dates 개 × 자산 per 개, 기간 4개. END = 기준일 + 기간(일). 사건은 6판 확률보다 x 에 따라 더 자주 일어난다."""
    rng = np.random.default_rng(seed)
    d0 = np.datetime64("2000-01-03")
    dates = np.repeat(d0 + np.arange(n_dates) * 7, per).astype("datetime64[D]")
    n = len(dates)
    hd = np.array(lab.HORIZONS) * 7 // 5
    END = dates[:, None] + hd[None, :].astype("timedelta64[D]")
    x = rng.normal(size=n)
    p6 = np.full((n, lab.H, len(lab.EVENTS)), 0.3)
    lat = lab.logit(p6[:, :, 0]) + 1.2 * x[:, None]
    RET = np.where(rng.random((n, lab.H)) < lab.sigmoid(lat), 0.05, -0.05)
    MN = np.where(rng.random((n, lab.H)) < 0.3, -0.5, -0.01)
    EX = np.where(rng.random((n, lab.H)) < 0.3, 0.02, -0.02)
    P = {"date": dates, "END": END, "RET": RET, "MN": MN, "EX": EX}
    return P, p6, x[:, None]


def test_recal_walk_uses_only_resolved_outcomes():
    P, p6, X = _toy()
    rec = lab.recal_walk(P, p6, X)
    fp7, act = rec["FP7"].astype(float), rec["active"]
    assert not act[: lab.MIN_ROWS].any() and np.array_equal(fp7[~act], p6.astype(np.float32).astype(float)[~act])   # 켜지기 전·안 쓴 칸은 6판 그대로(float32)
    assert act[:, 0, 0].mean() > 0.5
    up = act[:, 0, 0]
    corr = np.corrcoef(fp7[up, 0, 0], X[up, 0])[0, 1]
    assert corr > 0.5                                                                               # x 를 배웠다
    # 어느 기준일 D 의 예측은 D 까지 실현되지 않은 결과를 바꿔도 같아야 한다
    k = 250 * 3
    D = P["date"][k]
    P2 = {kk: v.copy() for kk, v in P.items()}
    late = P["END"][:, 0] > D
    P2["RET"][late] *= -1
    P2["MN"][late] = -0.01
    rec2 = lab.recal_walk(P2, p6, X)
    same = P["date"] <= D
    assert np.array_equal(rec2["FP7"][same], rec["FP7"][same])
    assert not np.array_equal(rec2["FP7"][~same], rec["FP7"][~same])


def test_extend7_keeps_v6_quantiles_and_scores_v7_probabilities():
    P, p6, X = _toy(n_dates=300)
    n = len(P["date"])
    rng = np.random.default_rng(2)
    out = {"FQ": rng.normal(size=(n, lab6.M6, lab.H, len(lab.TAUS))).astype(np.float32), "FP": np.repeat(p6[:, None], lab6.M6, 1).astype(np.float32),
           "LQ": rng.random((n, lab6.M6, lab.H)), "LB": rng.random((n, lab6.M6, lab.H, len(lab.EVENTS)))}
    rec = lab.recal_walk(P, out["FP"][:, lab.I_V6], X)
    o = lab.extend7(out, rec)
    assert o["FQ"].shape[1] == lab.M7 and np.array_equal(o["FQ"][:, lab.I_V7], out["FQ"][:, lab.I_V6])
    assert np.array_equal(o["LQ"][:, lab.I_V7], out["LQ"][:, lab.I_V6]) and np.array_equal(o["FP"][:, lab.I_V7], rec["FP7"])
    truth = lab.V.event_truth(P["RET"], P["MN"], P["EX"])
    assert np.allclose(o["LB"][:, lab.I_V7], (rec["FP7"].astype(float) - truth) ** 2, equal_nan=True)
    assert np.array_equal(o["LB"][:, : lab6.M6], out["LB"])
    st = lab.recal_stats("market", rec)
    f = st["fits"]["21:up"]
    assert f["feats"] == list(lab.FEATS_MKT) and len(f["beta"]) == 3 and st["ridge"]["252"] == 600.0     # 절편 + z + x(가짜 자료는 입력 하나)
    row = p6[-1]
    live = lab.recal_live(row, X[-1], st["fits"])
    i = n - 1
    assert live[0, 0] == pytest.approx(float(rec["FP7"][i, 0, 0]), abs=1e-5) or not rec["active"][i, 0, 0]
    assert np.array_equal(lab.recal_live(row, X[-1], {}), row)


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
    mp.setattr(lab, "MIN_ROWS", 60)
    mp.setattr(lab, "MIN_CLASS", 5)
    d = tmp_path_factory.mktemp("v7")
    walk0, recal0 = lab.walk_one, lab.recal_walk
    try:
        # 첫 실행은 종목 층 재보정에서 끊긴다 — 종목 걸음은 모두 저장돼 있어야 한다
        def flaky(P, FP6, static, progress=None):
            if len(P["names"]) == len(stock["names"]) and len(stock["names"]) > 1:
                raise KeyboardInterrupt
            return recal0(P, FP6, static, progress)

        mp.setattr(lab, "recal_walk", flaky)
        with pytest.raises(KeyboardInterrupt):
            run.main(["--smoke", "--out", str(d / "o0"), "--checkpoint", str(d / "c")])
        saved = sorted(p.name for p in (d / "c").iterdir())
        mp.setattr(lab, "recal_walk", recal0)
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
    assert res["layers"]["industry"] is None and res["layers"]["market"]["feats"] == list(lab.FEATS_MKT)
    assert res["layers"]["stock"]["feats"] == list(lab.FEATS_XS) and "cells" not in res
    share = res["layers"]["stock"]["recal"]["active_share"]
    assert max(share.values()) > 0.2                                                                  # 재보정이 실제로 켜졌다
    cs = json.loads((out / "cells_stock.json").read_text(encoding="utf-8"))
    c = cs["cells"]["63:q"]
    assert c["vs_v6"]["skill"] == pytest.approx(0.0, abs=1e-12)                                     # 분위수는 6판 그대로
    assert set(cs["cells"]["63:dd15"]) >= {nm for nm, _, _ in lab.COMPARES} | {"expert_skill"}
    assert set(cs["cells"]["63:dd15"]["expert_skill"]) == set(lab.MODELS7[1:])
    assert res["now"] and len(res["now"]["rows"]) == 4 and all(len(r["p_v7"]) == 3 for r in res["now"]["rows"])
    rep = (out / "REPORT.md").read_text(encoding="utf-8")
    assert "스모크" in rep and "## 판정 (V7 대 1판)" in rep and "마지막 재보정 계수" in rep and "지금 읽기" in rep and "평가 불가" in rep
    assert len(res["limits"]) == len(run.LIMITS) and "일곱 번째" in res["limits"][0]
    for name in ("results.json", "model.json", "cells_market.json", "cells_stock.json"):
        assert (out / name).stat().st_size < 256 * 1024, name
    for name in ("results.json", "model.json", "REPORT.md", "cells_stock.json", "cells_market.json", "library_stock.csv"):
        assert (out / name).read_bytes() == (d / "o3" / name).read_bytes(), name                    # 이어받은 결과 = 처음부터
    assert sorted(p.name for p in (d / "c").iterdir()) == ["layer_market.pkl", "layer_stock.pkl", "walk_seconds.json"]


def test_small_model_carries_recal_coefficients(small):
    d, _ = small
    model = json.loads((d / "o" / "model.json").read_text(encoding="utf-8"))
    assert model["study"] == STUDY and set(model["layers"]) == {"market", "stock"}
    for name, layer in model["layers"].items():
        fits = layer["recal"]["fits"]
        assert fits and all(len(f["beta"]) == len(lab.feats_of(name)) + 1 == len(f["mu"]) + 1 for f in fits.values())
        assert {"short", "long", "calibrate", "dd_harx"} <= set(layer)


def test_ledger_has_hypothesis():
    led = json.loads((ROOT / "research" / "frontier" / "hypotheses.json").read_text(encoding="utf-8"))
    hit = [h for h in led["hypotheses"] if h.get("study_id") == STUDY]
    assert len(hit) == 1 and hit[0]["id"] == "H-044" and hit[0]["parent"] == "desk-engine-v6"
    assert [h["status"] for h in led["hypotheses"] if h["id"] == "H-043"] == ["passed"]
