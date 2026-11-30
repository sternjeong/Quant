"""desk-engine-v11 — 반사 원리 낙폭 확률(lab v11)의 성질(자기 분포 F 의 연속·단조·꼬리, 정규 분위수면 10판 식과 가깝고 두꺼운 꼬리면 더 큼,
배우는 값 없음·6판이 모르는 점은 모름), 사전 등록 상수·job.json, 판정·제안 규칙(10판과 견줌), 작은 가짜 층으로 전 경로와 체크포인트 이어받기, 장부.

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
STUDY = "desk-engine-v11"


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
lab = _mod("desk_engine_lab_v11", "research/jobs/desk-engine-lab-v11/lab.py")
run6 = _mod("desk_engine_v6", "research/jobs/desk-engine-v6/run.py")
run10 = _mod("desk_engine_v10", "research/jobs/desk-engine-v10/run.py")
run = _mod("desk_engine_v11", f"research/jobs/{STUDY}/run.py")
t6 = _mod("desk_engine_v6_tests", "tests/test_desk_engine_v6.py")       # 가짜 자료 만들기(_panel·_lvix·_layers)만 빌려 쓴다
Z = np.array([-1.2815515655446004, -0.6744897501960817, 0.0, 0.6744897501960817, 1.2815515655446004])


def test_constants_and_job_json():
    from core.research_jobs import validate_job

    assert run.FAMILY == run10.FAMILY == run6.FAMILY and run.ALPHA == 0.05 / 8 and run.LABELS == run6.LABELS
    assert (run.JUDGED_END, run.DATA_END) == (run10.JUDGED_END, run10.DATA_END)
    assert (run.SWITCH_MIN_PASS, run.SWITCH_WORST, run.PREFER_WORST_VS_V6) == (run10.SWITCH_MIN_PASS, run10.SWITCH_WORST, run10.PREFER_WORST_VS_V6)
    assert (lab.MIX, lab.BETA_DISCRETE) == (0.5, 0.5826) and lab.TAIL_LO == pytest.approx(math.log(2.5))
    assert lab.MODELS11 == lab10.MODELS10 + ("BAR11", "V11") and (lab.I_BAR10, lab.I_V10, lab.I_BAR11, lab.I_V11) == (12, 13, 14, 15)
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
    assert a["propose_switch"] and a["prefer_v11_over_v10"] and (a["n_pass"], a["n_pass_v10"], a["n_judged"]) == (4, 4, 8)
    assert a["mean_skill_vs_v6"] == pytest.approx(-0.5)                                           # 6판 대비는 보고만(권함에 안 쓴다)
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", -0.006, 0.0, "FAIL")})["propose_switch"]
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, -0.006, "FAIL")})["prefer_v11_over_v10"]
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, 0.0, "BEATS_V1")})["prefer_v11_over_v10"]


def test_verdicts_read_every_compare_key():
    stub = {"skill": 0.01, "p": 0.001, "grade": "강함", "evaluable": True, "eras": {"A": {"skill": 0.01}, "B": {"skill": 0.02}}}
    cells = {"cells": {cell: {nm: dict(stub) for nm, _, _ in lab.COMPARES} for _, _, cell in run.FAMILY}}
    v = run.verdicts_of({"market": cells, "industry": cells, "stock": cells})
    assert all(x["label"] == "BEATS_V1" and x["v10_label"] == "BEATS_V1" and x["skill_vs_v10"] == 0.01 for x in v.values())
    assert run.switch_advice(v)["n_pass"] == 8


def test_cdf_from_quantiles():
    q = np.array([-0.2, -0.1, 0.0, 0.1, 0.2])
    x = np.array([-0.2, -0.15, 0.0, 0.05, 0.2])
    assert np.allclose(lab.cdf_from_q(q, x), [0.10, 0.175, 0.5, 0.625, 0.90])
    xs = np.linspace(-1, 1, 401)
    F = lab.cdf_from_q(np.broadcast_to(q, (401, 5)), xs)
    assert np.all(np.diff(F) >= 0) and F[0] > 0 and F[-1] < 1 and np.max(np.abs(np.diff(F))) < 0.02            # 연속·단조, 꼬리는 0·1 에 닿지 않음
    lam = 0.1 / math.log(2.5)
    assert lab.cdf_from_q(q, np.array(-0.3)) == pytest.approx(0.1 * math.exp(-0.1 / lam))
    assert lab.cdf_from_q(q, np.array(0.3)) == pytest.approx(1 - 0.1 * math.exp(-0.1 / lam))
    flat = np.array([-0.1, -0.1, 0.0, 0.1, 0.1])
    assert lab.cdf_from_q(flat, np.array(-0.2)) == 0.0 and lab.cdf_from_q(flat, np.array(0.2)) == 1.0          # 간격 0 이면 계단
    assert np.isnan(lab.cdf_from_q(np.array([np.nan, -0.1, 0, 0.1, 0.2]), np.array(0.0)))
    from statistics import NormalDist
    nd = NormalDist()
    tail = lab.cdf_from_q(Z, np.array(-2.5))
    assert tail > nd.cdf(-2.5)                                                                                    # 지수 꼬리는 정규보다 두껍다


def _q(mu_d, sd_d):
    hd = np.asarray(lab.HORIZONS, float)
    return mu_d * hd[:, None] + sd_d * np.sqrt(hd)[:, None] * Z[None, :]


def test_reflection_vs_normal_formula():
    q = _q(0.0003, 0.012)
    p11, p10 = lab.reflect_dd(q), lab10.barrier_dd(q)
    assert np.all(p11 >= p10 - 0.02) and np.all((p11 >= 0) & (p11 <= 1)) and np.all(np.diff(p11) > 0)
    hi = lab.HORIZONS.index(252)
    assert abs(p11[hi] - p10[hi]) < 0.03                                                                         # 문턱이 분위수 안쪽이면 정규 식과 가깝다
    assert p11[0] > p10[0]                                                                                        # 문턱이 꼬리 밖이면 두꺼운 꼬리로 더 크다
    bad = q.copy()
    bad[1, 0] = np.nan
    assert np.isnan(lab.reflect_dd(bad)[1]) and np.isfinite(lab.reflect_dd(bad)[[0, 2, 3]]).all()


def test_reflection_tracks_fat_tailed_simulation_better_than_normal():
    rng = np.random.default_rng(0)
    err10, err11 = [], []
    for h in (21, 63):
        sd = np.where(rng.random(20000) < 0.8, 0.009, 0.025)[:, None]
        c = np.cumsum(rng.normal(0.0003, 1, (20000, h)) * sd, axis=1)
        emp = (c.min(axis=1) <= lab.V.DD_LOG).mean()
        Q = np.full((lab.H, 5), np.nan)
        hi = lab.HORIZONS.index(h)
        Q[hi] = np.quantile(c[:, -1], lab.TAUS)
        err10.append(abs(lab10.barrier_dd(Q)[hi] - emp))
        err11.append(abs(lab.reflect_dd(Q)[hi] - emp))
    assert all(a < b for a, b in zip(err11, err10))


def _out(n=60, seed=2):
    rng = np.random.default_rng(seed)
    dates = (np.datetime64("2000-01-03") + np.arange(n) * 30).astype("datetime64[D]")
    END = dates[:, None] + (np.array(lab.HORIZONS) * 7 // 5)[None, :].astype("timedelta64[D]")
    FQ = np.broadcast_to(_q(0.0003, 0.012), (n, lab6.M6, lab.H, 5)).astype(np.float32).copy()
    FP = rng.random((n, lab6.M6, lab.H, len(lab.EVENTS))).astype(np.float32)
    FP[:5, lab.I_V6, :, lab.I_DD] = np.nan
    P = {"date": dates, "END": END, "RET": rng.normal(0, 0.1, (n, lab.H)), "MN": -np.abs(rng.normal(0, 0.12, (n, lab.H))),
         "EX": rng.normal(0, 0.05, (n, lab.H))}
    out = {"FQ": FQ, "FP": FP, "LQ": rng.random((n, lab6.M6, lab.H)), "LB": rng.random((n, lab6.M6, lab.H, len(lab.EVENTS)))}
    return P, out


def test_extend11_keeps_v10_and_changes_only_drawdown():
    P, out = _out()
    o = lab.extend11(out, P)
    o10 = lab10.extend10(out, P)
    assert o["FP"].shape[1] == o["LB"].shape[1] == o["FQ"].shape[1] == lab.M11
    assert np.array_equal(o["FP"][:, :lab10.M10], o10["FP"], equal_nan=True)
    for i in (lab.I_BAR11, lab.I_V11):
        assert np.array_equal(o["LQ"][:, i], out["LQ"][:, lab.I_V6])
        for e in range(len(lab.EVENTS)):
            if e != lab.I_DD:
                assert np.array_equal(o["FP"][:, i, :, e], out["FP"][:, lab.I_V6, :, e], equal_nan=True)
    assert np.isnan(o["FP"][:5, lab.I_BAR11, :, lab.I_DD]).all()
    assert np.allclose(o["FP"][5:, lab.I_BAR11, :, lab.I_DD], lab.reflect_dd(out["FQ"][5:, lab.I_V6].astype(float)), atol=1e-6)
    assert np.all(np.diff(o["FP"][5:, lab.I_V11, :, lab.I_DD], axis=-1) >= 0)
    st = lab.dd_stats11(P, o, [("A", "2000-01-01", "2002-12-31"), ("B", "2003-01-01", "2030-12-31")], "2030-01-01")
    assert set(st) == {str(h) for h in lab.HORIZONS} and {"V6", "BAR10", "BAR11", "V10", "V11", "rate"} <= set(st["63"])
    assert "v6_below_shorter" in st["63"] and "v6_below_shorter" not in st["21"]
    pr, p11 = lab.v11_live(out["FQ"][-1, lab.I_V6], out["FP"][-1, lab.I_V6])
    assert np.allclose(p11, o["FP"][-1, lab.I_V11], atol=1e-6, equal_nan=True)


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
    d = tmp_path_factory.mktemp("v11")
    walk0, ext0 = lab.walk_one, lab.extend11
    try:
        def flaky(out, P):
            if len(P["names"]) == len(stock["names"]) and len(stock["names"]) > 1:
                raise KeyboardInterrupt
            return ext0(out, P)

        mp.setattr(lab, "extend11", flaky)
        with pytest.raises(KeyboardInterrupt):
            run.main(["--smoke", "--out", str(d / "o0"), "--checkpoint", str(d / "c")])
        saved = sorted(p.name for p in (d / "c").iterdir())
        mp.setattr(lab, "extend11", ext0)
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
    assert "prefer_v11_over_v10" in res["switch_advice"] and res["layers"]["industry"] is None
    cs = json.loads((out / "cells_stock.json").read_text(encoding="utf-8"))
    c = cs["cells"]["63:dd15"]
    assert set(c) >= {nm for nm, _, _ in lab.COMPARES} | {"expert_skill"} and set(c["expert_skill"]) == set(lab.MODELS11[1:])
    assert cs["cells"]["63:q"]["vs_v10"]["skill"] in (0.0, None)
    assert res["now"] and all(len(r["p_v11"]) == 3 and len(r["p_v10"]) == 3 for r in res["now"]["rows"])
    rep = (out / "REPORT.md").read_text(encoding="utf-8")
    assert "스모크" in rep and "## 판정 (V11 대 1판)" in rep and "낙폭 확률의 눈금" in rep and "10판보다 11판을 권하는 기준" in rep and "평가 불가" in rep
    assert len(res["limits"]) == len(run.LIMITS) and "열한 번째" in res["limits"][0]
    for name in ("results.json", "model.json", "cells_market.json", "cells_stock.json"):
        assert (out / name).stat().st_size < 256 * 1024, name
    for name in ("results.json", "model.json", "REPORT.md", "cells_stock.json", "cells_market.json", "library_stock.csv"):
        assert (out / name).read_bytes() == (d / "o3" / name).read_bytes(), name
    model = json.loads((out / "model.json").read_text(encoding="utf-8"))
    assert model["dd_rule"]["kind"].startswith("reflection") and set(model["layers"]) == {"market", "stock"}


def test_ledger_has_hypothesis():
    led = json.loads((ROOT / "research" / "frontier" / "hypotheses.json").read_text(encoding="utf-8"))
    hit = [h for h in led["hypotheses"] if h.get("study_id") == STUDY]
    assert len(hit) == 1 and hit[0]["id"] == "H-048" and hit[0]["parent"] == "desk-engine-v10"
    assert [h["status"] for h in led["hypotheses"] if h["id"] == "H-047"] == ["passed"]
