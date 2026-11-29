"""desk-engine-v6 — 공용 코드(lab v6)의 성질, 사전 등록 상수·job.json, 판정·제안 규칙, 작은 가짜 층으로 전 경로(결과·보고서·모형 → 실시간 예측),
걸음·층 체크포인트에서 이어받기, 장부.

스모크 전체 실행(약 6분)은 여기서 돌리지 않는다."""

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
STUDY = "desk-engine-v6"


def _mod(name, rel):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


lab1 = _mod("desk_engine_lab", "research/jobs/desk-engine-lab/lab.py")
lab2 = _mod("desk_engine_lab_v2", "research/jobs/desk-engine-lab-v2/lab.py")
lab3 = _mod("desk_engine_lab_v3", "research/jobs/desk-engine-lab-v3/lab.py")
lab5 = _mod("desk_engine_lab_v5", "research/jobs/desk-engine-lab-v5/lab.py")
lab = _mod("desk_engine_lab_v6", "research/jobs/desk-engine-lab-v6/lab.py")
run = _mod("desk_engine_v6", f"research/jobs/{STUDY}/run.py")
run3 = _mod("desk_engine_v3", "research/jobs/desk-engine-v3/run.py")
run5 = _mod("desk_engine_v5", "research/jobs/desk-engine-v5/run.py")


# ---------------------------------------------------------------- 사전 등록 상수
def test_constants_and_job_json():
    from core.research_jobs import validate_job

    assert run.FAMILY == run5.FAMILY and run.ALPHA == 0.05 / 8 and run.LABELS == run5.LABELS
    assert (run.JUDGED_END, run.DATA_END) == (run5.JUDGED_END, run5.DATA_END)              # 앞선 판과 같은 자료·판정 기간
    assert (run.SWITCH_MIN_PASS, run.SWITCH_WORST, run.PREFER_WORST_VS_V5) == (run5.SWITCH_MIN_PASS, run5.SWITCH_WORST, run5.PREFER_WORST_VS_V3)
    assert lab.ADD5 == lab5.HX_ADD and lab.VIX_ADD == ("vgap", "vknown") and lab.LONG_ADD == ("ddp",) and lab.VIX_CLIP == 2.0
    assert lab.SHORT_ADD == {"market": lab5.HX_ADD + ("vgap", "vknown"), "industry": lab5.HX_ADD, "stock": lab5.HX_ADD}
    assert [lab.HORIZONS[i] for i in lab.SHORT_H] == [21, 63] and [lab.HORIZONS[i] for i in lab.LONG_H] == [126, 252]
    assert lab.CALIBRATE == lab5.CALIBRATE and lab.DD_FROM_HARX == {"market": False, "industry": True, "stock": True}
    assert lab.MODELS6 == ("CLIM", "ENS1", "HAR", "V3", "HARX5", "ENS5", "V3X5", "V5", "HARX6", "ENS6", "V3X6", "V6")
    data = json.loads((ROOT / "research" / "jobs" / STUDY / "job.json").read_text(encoding="utf-8"))
    job, err = validate_job(data, STUDY, ROOT)
    assert not err and job is not None and data["resumable"] is True
    assert {"results.json", "REPORT.md", "model.json", "cells_market.json", "cells_industry.json", "cells_stock.json"} <= set(data["outputs"])


def _verdict(label="BEATS_V1", skill=0.01, vs5=0.001, v5="BEATS_V1"):
    return {"label": label, "skill": skill, "skill_vs_v5": vs5, "v5_label": v5, "v3_label": "FAIL"}


def test_verdict_rule_needs_every_era_positive():
    d = {"p": 0.001, "eras": {"A": {"skill": 0.01}, "B": {"skill": 0.02}}}
    assert run._passes(d)
    assert not run._passes(dict(d, p=0.01)) and not run._passes(dict(d, p=None))
    assert not run._passes(dict(d, eras={"A": {"skill": -0.0001}, "B": {"skill": 0.02}}))


def test_switch_and_prefer_advice():
    v = {f"K{i}": _verdict() for i in range(4)} | {f"F{i}": _verdict("FAIL", 0.0, 0.0, "FAIL") for i in range(4)}
    a = run.switch_advice(v)
    assert a["propose_switch"] and a["prefer_v6_over_v5"] and (a["n_pass"], a["n_pass_v5"], a["n_judged"]) == (4, 4, 8)
    assert not run.switch_advice(v | {"F0": _verdict("FAIL", -0.006, 0.0, "FAIL")})["propose_switch"]                # 한 열쇠가 1판보다 뚜렷이 나쁨
    b = run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, -0.006, "FAIL")})
    assert b["propose_switch"] and not b["prefer_v6_over_v5"]                                                       # 5판보다 뚜렷이 나쁜 열쇠
    c = run.switch_advice(v | {"F0": _verdict("FAIL", 0.0, 0.0, "BEATS_V1")})
    assert c["propose_switch"] and not c["prefer_v6_over_v5"]                                                       # 5판이 더 많이 통과
    assert not run.switch_advice({k: dict(x, skill_vs_v5=-0.001) for k, x in v.items()})["prefer_v6_over_v5"]       # 5판 대비 평균 음수


# ---------------------------------------------------------------- 입력
def _panel():
    return lab1.synthetic_panel(n_assets=6, n_days=2200, seed=3)


def _lvix(m):
    """가짜 VIX(ln 일 단위): 뒤쪽 3분의 2 에만 있고, 군데군데 빠진 날이 있다."""
    r = m.diff()
    v = 0.5 * np.log(r.pow(2).rolling(21, min_periods=15).mean()) + 0.2
    v = v.iloc[len(v) // 3:].dropna()
    return v.drop(v.index[::17])


def test_vix_frame_uses_only_known_values():
    m, _ = _panel()
    lv = _lvix(m)
    assert lab.vix_log_daily(pd.Series([20.0, 0.0, np.nan], index=m.index[:3])).tolist() == pytest.approx([math.log(0.2 / math.sqrt(252))])
    f = lab.extra_frame6(m, lv)
    assert np.allclose(f[["x5", "xneg"]], lab5.extra_frame(m), equal_nan=True)                    # 5판 값 그대로
    assert f["xvix"].iloc[: len(m) // 3].isna().all()                                            # VIX 가 생기기 전에는 모름
    missing = m.index[(m.index > lv.index[0]) & ~m.index.isin(lv.index)][0]
    assert f.loc[missing, "xvix"] == pytest.approx(lv[lv.index < missing].iloc[-1])              # 빠진 날은 앞 값(그날까지 알려진 것)
    late = lv.copy()
    late.iloc[-100:] += 5.0                                                                       # 뒤쪽 VIX 를 바꿔도 앞쪽 값은 그대로
    g = lab.extra_frame6(m, late)
    cut = late.index[-100]
    assert np.allclose(f.loc[f.index < cut, "xvix"], g.loc[g.index < cut, "xvix"], equal_nan=True)
    assert lab.extra_frame6(m, None)["xvix"].isna().all()


def test_add_columns_match_v5_and_fill_vix():
    hx = ("h21", "h63", "h252", "hew")
    HX = np.array([[-4.0, -4.1, -4.2, -4.0], [-4.0, -4.1, -4.2, -4.0], [-4.0, -4.1, -4.2, -4.0]])
    XE = np.array([[-3.5, -4.6, -3.7], [np.nan, np.nan, np.nan], [-3.5, -4.6, 1.0]])
    XRAW = np.full((3, len(lab2.XS)), np.nan)
    XRAW[0, lab2.XS.index("rev")], XRAW[0, lab2.XS.index("dd")] = -9.0, -3.0
    cols = lab.add_columns(HX, hx, XE, XRAW)
    five = lab5.hx_extend(HX, hx, XE[:, :2], XRAW)[:, 4:]
    assert np.array_equal(np.column_stack([cols[n] for n in lab.ADD5]), five)
    assert cols["vgap"].tolist() == pytest.approx([0.3, 0.0, lab.VIX_CLIP]) and cols["vknown"].tolist() == [1.0, 0.0, 1.0]


def _layers(lvix=None):
    m, assets = _panel()
    ms2 = lab2.market_state2(m)
    f2 = {}
    for k, lp in assets.items():
        f2[k] = lab2.asset_frame2(lp, m)
        f2[k][["mdd", "mvolr", "m21", "m252"]] = ms2
    P2 = lab2.attach(lab1.build_points(f2, m.index[252::lab1.STEP], with_market=True), f2, True)
    raw = np.random.default_rng(4).normal(size=(len(P2["date"]), len(lab3.FX)))
    raw[P2["date"] < P2["date"][len(P2["date"]) // 4]] = np.nan
    stock = lab3.attach3(P2, raw)
    fm = {"MKT": lab2.asset_frame2(m)}
    mkt = lab3.attach3(lab2.attach(lab1.build_points(fm, m.index[252::5], with_market=False), fm, False, borrow=stock))
    return m, assets, mkt, stock


def test_extended_frames6_only_add_columns_and_restore_the_lab():
    frame0, attach0 = lab2.asset_frame2, lab2.attach
    _, _, mkt0, stock0 = _layers()
    m, _ = _panel()
    with lab.extended_frames6(_lvix(m)):
        _, _, mkt1, stock1 = _layers()
    assert lab2.asset_frame2 is frame0 and lab2.attach is attach0
    for a, b in ((mkt0, mkt1), (stock0, stock1)):
        assert "XE" not in a and b["XE"].shape == (len(b["date"]), 3) and np.isfinite(b["XE"][:, :2]).mean() > 0.95
        assert 0.3 < np.isfinite(b["XE"][:, 2]).mean() < 0.9                                     # VIX 는 뒤쪽 점에서만 안다
        for k, v in a.items():
            if isinstance(v, np.ndarray) and v.dtype.kind in "fiMb":
                assert np.array_equal(v, b[k], equal_nan=v.dtype.kind in "fM"), k


@pytest.fixture(scope="module")
def sets():
    m, assets = _panel()
    lv = _lvix(m)
    with lab.extended_frames6(lv):
        _, _, mkt, stock = _layers()
    s_stock = lab.variants("stock", stock)
    s_mkt = lab.variants("market", mkt, s_stock)
    return m, assets, lv, s_mkt, s_stock


def test_variants_hold_the_right_inputs(sets):
    _, _, _, s_mkt, s_stock = sets
    base = tuple(s_stock["base"]["hx"])
    assert s_stock["short"] is s_stock["v5"] and s_stock["v5"]["hx"] == base + lab5.HX_ADD and s_stock["long"]["hx"] == base + ("ddp",)
    assert s_mkt["short"]["hx"] == tuple(s_mkt["base"]["hx"]) + lab5.HX_ADD + ("vgap", "vknown") and s_mkt["short"] is not s_mkt["v5"]
    v5 = lab5.extend_points(dict(s_stock["base"], XE=s_stock["base"]["XE"][:, :2]), False)
    assert np.array_equal(v5["HX"], s_stock["v5"]["HX"], equal_nan=True)                         # 5판 점 표 그대로
    assert s_mkt["short"]["borrow"] is s_stock["short"] and s_mkt["long"]["borrow"] is s_stock["long"] and s_mkt["v5"]["borrow"] is s_stock["v5"]
    assert s_mkt["short"]["calibrate"] is True and s_stock["long"]["calibrate"] is False and np.isnan(s_stock["long"]["FR"]).all()
    for s in (s_mkt, s_stock):                                                                     # 회귀를 쓸 수 있는 점은 3판과 같다
        for t in ("short", "long"):
            assert np.array_equal(np.isfinite(s[t]["HX"]).all(axis=1), np.isfinite(s["base"]["HX"]).all(axis=1)), t
    vk = s_mkt["short"]["HX"][:, list(s_mkt["short"]["hx"]).index("vknown")]
    assert 0 < vk.mean() < 1 and set(np.unique(vk)) <= {0.0, 1.0}


def test_latest_state_matches_the_backtest_row(sets):
    m, assets, lv, s_mkt, s_stock = sets
    k = s_stock["base"]["names"].index("A01")
    i = np.where(s_stock["base"]["asset"] == k)[0][-1]
    D = pd.Timestamp(s_stock["base"]["date"][i])
    st = lab.latest_state6(assets["A01"].loc[:D], m.loc[:D], lv[lv.index <= D])
    for t in ("short", "long"):
        Q = s_stock[t]
        assert np.allclose([st["hx_all"][n] for n in Q["hx"]], Q["HX"][i], atol=1e-9), t
    j = len(s_mkt["base"]["date"]) - 1
    D = pd.Timestamp(s_mkt["base"]["date"][j])
    st = lab.latest_state6(m.loc[:D], None, lv[lv.index <= D])
    assert np.allclose([st["hx_all"][n] for n in s_mkt["short"]["hx"]], s_mkt["short"]["HX"][j], atol=1e-9)
    assert st["hx_all"]["vknown"] == 1.0


@pytest.fixture(scope="module")
def walked(sets):
    _, _, _, _, s_stock = sets
    seen = []
    return s_stock, lab.walk6("stock", s_stock, progress=lambda tag, i, n: seen.append(tag)), seen


def test_walk6_reproduces_v3_v5_and_splices_horizons(walked):
    s, out, seen = walked
    assert set(seen) == {"base", "v5", "long"}                                                     # 종목 층의 짧은 묶음은 5판 묶음과 같아 한 번만
    o3 = lab3.walk3(s["base"])
    for m6, m3 in ((lab.I_CLIM, 0), (lab.I_ENS1, lab3.I_ENS1), (lab.I_HAR, lab3.I_HAR), (lab.I_V3, lab3.I_V3)):
        assert np.array_equal(out["FQ"][:, m6], o3["FQ"][:, m3], equal_nan=True) and np.array_equal(out["LB"][:, m6], o3["LB"][:, m3], equal_nan=True)
    o5 = lab5.walk5(s["base"], s["v5"])                                                           # 5판 lab 의 걸음과 같다
    for m6, m5 in ((lab.I_HARX5, lab5.I_HARX), (lab.I_ENS5, lab5.I_ENS5), (lab.I_V3X5, lab5.I_V3X), (lab.I_V5, lab5.I_V5)):
        for key in ("FQ", "FP", "LQ", "LB"):
            assert np.array_equal(out[key][:, m6], o5[key][:, m5], equal_nan=True), (key, m6)
    ol = lab3.walk3(s["long"])
    S, L = list(lab.SHORT_H), list(lab.LONG_H)
    assert np.array_equal(out["FQ"][:, lab.I_ENS6][:, S], out["FQ"][:, lab.I_ENS5][:, S], equal_nan=True)
    assert np.array_equal(out["FQ"][:, lab.I_ENS6][:, L], ol["FQ"][:, lab3.I_ENS3][:, L], equal_nan=True)
    assert np.array_equal(out["FQ"][:, lab.I_HARX6][:, L], ol["FQ"][:, lab3.I_HAR][:, L], equal_nan=True)
    assert np.array_equal(out["S_HARX6"][:, L], ol["S3"][:, L], equal_nan=True) and np.array_equal(out["S_HARX6"][:, S], o5["S_HARX"][:, S], equal_nan=True)
    # 종목 층 V6: 분포는 보정 전 ENS6, 낙폭 확률만 HARX6, 나머지 사건은 ENS6
    assert np.array_equal(out["FQ"][:, lab.I_V6], out["FQ"][:, lab.I_ENS6], equal_nan=True)
    assert np.array_equal(out["FP"][:, lab.I_V6, :, lab.I_DD], out["FP"][:, lab.I_HARX6, :, lab.I_DD], equal_nan=True)
    assert np.array_equal(out["LB"][:, lab.I_V6, :, lab.I_DD], out["LB"][:, lab.I_HARX6, :, lab.I_DD], equal_nan=True)
    other = [k for k in range(len(lab.EVENTS)) if k != lab.I_DD]
    assert np.array_equal(out["FP"][:, lab.I_V6][..., other], out["FP"][:, lab.I_ENS6][..., other], equal_nan=True)
    q = out["FQ"][:, lab.I_V6].astype(float)
    ok = np.isfinite(q).all(axis=(1, 2))
    assert ok.sum() > 100 and (np.diff(q[ok], axis=-1) >= -1e-6).all()


def test_merge6_market_rule_and_mismatch(sets, walked):
    s, out, _ = walked
    w = {t: lab.walk_one(s[t], t) for t in ("base", "v5", "long")}
    mk = lab.merge6("market", w)                                                                  # 보정을 쓰고 낙폭도 최종 앙상블
    assert np.array_equal(mk["FQ"][:, lab.I_V6], mk["FQ"][:, lab.I_V3X6], equal_nan=True)
    assert np.array_equal(mk["FP"][:, lab.I_V6], mk["FP"][:, lab.I_V3X6], equal_nan=True)
    assert np.array_equal(mk["FQ"][:, lab.I_V5], mk["FQ"][:, lab.I_V3X5], equal_nan=True)
    bad = dict(w, long={k: (v.copy() if k in ("FQ", "FP") else v) for k, v in w["long"].items()})
    bad["long"]["FQ"][:, 0] += 0.01
    with pytest.raises(RuntimeError):
        lab.merge6("stock", bad)


def test_scale_cells6_report_all_pairs(walked):
    s, out, _ = walked
    P = s["base"]
    eras = [("S1", str(P["date"][0])[:10], str(P["date"][-1])[:10])]
    res = lab.scale_cells6(P, out, eras, "2100-01-01", 0.00625)
    assert set(res) == {str(h) for h in lab.HORIZONS}
    for h, r in res.items():
        assert set(r["log2"]) == {"harx6_vs_harx5", "harx5_vs_har", "harx6_vs_har", "har_vs_v1"}
    assert res["21"]["log2"]["harx6_vs_harx5"]["skill"] == pytest.approx(0.0)                     # 종목 21일: 같은 입력
    assert res["252"]["log2"]["harx6_vs_harx5"]["skill"] != pytest.approx(0.0)


# ---------------------------------------------------------------- 작은 가짜 층으로 전 경로
@pytest.fixture(scope="module")
def small(tmp_path_factory):
    m, assets = _panel()
    lv = _lvix(m)
    with lab.extended_frames6(lv):
        _, _, mkt, stock = _layers()
    info = {"french": {"source": "test"}, "stock": {"reason": "test"}, "fundamentals": None}
    mp = pytest.MonkeyPatch()
    mp.setattr(run3, "build_layers", lambda smoke: ({"mlp": m}, {"market": mkt, "industry": None, "stock": stock}, info))
    mp.setattr(run, "load_vix", lambda smoke, mlp=None: (lv, {"source": "test", "n": len(lv)}))
    mp.setattr(lab, "extended_frames6", lambda lvix: __import__("contextlib").nullcontext())
    d = tmp_path_factory.mktemp("v6")
    calls = {"n": 0}
    walk0 = lab.walk_one
    try:
        # 첫 실행은 종목 층 긴 묶음에서 끊긴다(메모리 양보를 흉내) — 끝난 걸음은 저장돼 있어야 한다
        def flaky(Q, tag, progress=None):
            if tag == "long" and Q["names"] == stock["names"]:
                raise KeyboardInterrupt
            return walk0(Q, tag, progress)

        mp.setattr(lab, "walk_one", flaky)
        with pytest.raises(KeyboardInterrupt):
            run.main(["--smoke", "--out", str(d / "o0"), "--checkpoint", str(d / "c")])
        saved = sorted(p.name for p in (d / "c").iterdir())

        def counted(Q, tag, progress=None):
            calls["n"] += 1
            assert not (Q["names"] == stock["names"] and tag in ("base", "v5")), "끝난 걸음을 다시 계산함"
            return walk0(Q, tag, progress)

        mp.setattr(lab, "walk_one", counted)
        assert run.main(["--smoke", "--out", str(d / "o"), "--checkpoint", str(d / "c")]) == 0
        # 같은 체크포인트로 다시 실행 — 끝난 층은 다시 걷지 않고, 결과는 같아야 한다
        mp.setattr(lab, "walk_one", lambda *a, **k: pytest.fail("끝난 층을 다시 계산함"))
        assert run.main(["--smoke", "--out", str(d / "o2"), "--checkpoint", str(d / "c")]) == 0
        # 체크포인트 없이 처음부터 — 이어받은 결과와 같아야 한다
        mp.setattr(lab, "walk_one", walk0)
        assert run.main(["--smoke", "--out", str(d / "o3"), "--checkpoint", str(d / "c3")]) == 0
    finally:
        mp.undo()
    return d, m, assets, lv, saved, calls["n"]


def test_small_end_to_end(small):
    d, _, _, _, _, _ = small
    out = d / "o"
    res = json.loads((out / "results.json").read_text(encoding="utf-8"))
    assert res["study"] == STUDY and res["lab_version"] == lab.LAB_VERSION and set(res["verdicts"]) == {k for k, _, _ in run.FAMILY}
    assert all(v["label"] == "NOT_EVALUABLE" for v in res["verdicts"].values()) and res["switch_advice"]["propose_switch"] is False
    assert res["layers"]["industry"] is None and res["layers"]["market"]["calibrate"] is True and res["layers"]["stock"]["dd_harx"] is True
    assert res["layers"]["market"]["hx_short"][-2:] == ["vgap", "vknown"] and res["layers"]["stock"]["hx_long"][-1] == "ddp"
    assert "cells" not in res
    cs = json.loads((out / "cells_stock.json").read_text(encoding="utf-8"))
    assert set(cs["scales"]) == {str(h) for h in lab.HORIZONS}
    c = cs["cells"]["63:dd15"]
    assert set(c) >= {nm for nm, _, _ in lab.COMPARES} | {"expert_skill"} and set(c["expert_skill"]) == set(lab.MODELS6[1:])
    assert json.loads((out / "cells_industry.json").read_text(encoding="utf-8")) is None
    assert res["now"] and len(res["now"]["rows"]) == 4 and all(len(r["q_v6"]) == 5 for r in res["now"]["rows"]) and res["now"]["vknown"] == 1.0
    rep = (out / "REPORT.md").read_text(encoding="utf-8")
    assert "스모크" in rep and "## 판정 (V6 대 1판)" in rep and "변동성 예측 자체의 오차" in rep and "지금 읽기" in rep and "## 한계" in rep and "평가 불가" in rep
    assert len(res["limits"]) == len(run.LIMITS) and "여섯 번째" in res["limits"][0]
    for name in ("results.json", "model.json", "cells_market.json", "cells_stock.json"):
        assert (out / name).stat().st_size < 256 * 1024, name                                     # 실행기가 저장소에 올리는 크기


def test_resume_from_walk_and_layer_checkpoints_gives_same_outputs(small):
    d, _, _, _, saved, n_after = small
    assert saved == ["layer_market.pkl", "walk_seconds.json", "walk_stock_base.pkl", "walk_stock_v5.pkl"]               # 끊길 때 끝난 걸음만 남았다
    assert n_after == 1                                                                            # 이어받을 때 긴 묶음 하나만 걸었다
    for name in ("results.json", "model.json", "REPORT.md", "cells_stock.json", "cells_market.json", "library_stock.csv", "library_market.csv"):
        a = (d / "o" / name).read_bytes()
        assert a == (d / "o2" / name).read_bytes() and a == (d / "o3" / name).read_bytes(), name
    assert sorted(p.name for p in (d / "c").iterdir()) == ["layer_market.pkl", "layer_stock.pkl", "walk_seconds.json"]   # 층이 끝나면 걸음 저장은 지운다


def test_small_model_drives_live_forecast(small):
    d, m, assets, lv, _, _ = small
    out = d / "o"
    model = json.loads((out / "model.json").read_text(encoding="utf-8"))
    assert model["study"] == STUDY and model["short_horizons"] == [21, 63] and model["long_horizons"] == [126, 252]
    frames = {n: pd.read_csv(out / layer["library"]) for n, layer in model["layers"].items()}
    assert set(frames) == {"market", "stock"}
    for name, layer in model["layers"].items():
        libs = {t: lab.library_from_frame6(frames[name], layer[t]["hx"]) for t in ("short", "long")}
        assert all(libs[t]["HX"].shape[1] == len(layer[t]["hx"]) for t in libs)
        assert layer["uses_vix"] is (name == "market") and layer["dd_harx"] is (name != "market") and layer["calibrate"] is (name == "market")
        blibs = None
        if layer["borrow_library"]:
            sl = model["layers"]["stock"]
            blibs = {t: lab.library_from_frame6(frames["stock"], sl[t]["hx"]) for t in ("short", "long")}
        st = lab.latest_state6(assets["A01"] if name != "market" else m, m if name != "market" else None, lv)
        f = lab.forecast_live6(libs, layer, st, blibs)
        for e in ("V6", "ENS6", "ENS1", "HARX6", "CLIM"):
            assert f["q"][e].shape == (4, 5) and np.isfinite(f["q"][e]).all() and (np.diff(f["q"][e], axis=-1) >= -1e-12).all(), e
        p = f["p"]["V6"][:, :2]
        assert ((p >= 0) & (p <= 1)).all()
        assert np.array_equal(f["p"]["V6"][:, lab.I_DD], f["p"]["HARX6"][:, lab.I_DD]) == (name != "market")
        assert np.array_equal(f["q"]["V6"], f["q"]["ENS6"]) == (name != "market")
        assert set(layer["cells"]["63:q"]) >= {"grade", "skill", "grade_vs_v1", "grade_vs_v5", "v1_grade", "coverage80"}


def test_ledger_has_hypothesis():
    led = json.loads((ROOT / "research" / "frontier" / "hypotheses.json").read_text(encoding="utf-8"))
    hit = [h for h in led["hypotheses"] if h.get("study_id") == STUDY]
    assert len(hit) == 1 and hit[0]["id"] == "H-043" and hit[0]["parent"] == "desk-engine-v5"
