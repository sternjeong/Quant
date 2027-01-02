"""판단판 35판 모형 읽기 — 설정(MODEL_STUDY = desk-engine-v35), lab_version 으로 엔진 고르기, 시장 국면 배율(market_regime35 = 연구 market_ratio·
market_tail_ratio), V35 확률 = 연구 실시간 경로(reg_live), 시장 층 = V10, 같은 자리 ENS1 기록, 화면 설명."""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from core import decision_desk as dd
from hub import desk_page


def _mod(name, rel):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, dd.PROJECT_ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


t35 = _mod("desk_engine_v35_tests", "tests/test_desk_engine_v35.py")     # 작은 가짜 35판 모형(전 경로)을 빌려 쓴다
small = t35.small


@pytest.fixture(scope="module")
def world35(small):
    d = small[0]
    m, assets = t35.t6._panel()
    lv = t35.t6._lvix(m)
    prices = {"SPY": m, **{f"T{k}": lp for k, lp in enumerate(assets.values())}}
    closes = {t: float(math.exp(s.iloc[-1])) for t, s in prices.items()}
    return {"dir": d / "o", "prices": prices, "closes": closes, "lvix": lv, "model": dd.load_model(d / "o")}


def _snap(w, lvix):
    holdings = [{"ticker": "T0", "quantity": 10, "purchase_price": 0.5}]
    return dd.build_snapshot(w["model"], w["prices"], w["closes"], holdings, ["T1"], cash=5.0, crash_lines=[],
                             now=datetime(2026, 12, 28, tzinfo=timezone.utc), lvix=lvix)


def test_setting_is_v35():
    assert dd.MODEL_STUDY in ("desk-engine-v35", "desk-engine-v40", "desk-engine-v41", "desk-engine-v44", "desk-engine-v48", "desk-engine-v53", "desk-engine-v56", "desk-engine-v58", "desk-engine-v59", "desk-engine-v63", "desk-engine-v64", "desk-engine-v65", "desk-engine-v68", "desk-engine-v70", "desk-engine-v72", "desk-engine-v73", "desk-engine-v74", "desk-engine-v76", "desk-engine-v77")  # 2026-12-29 판단판은 77판(tests/test_decision_desk_v77.py)
    assert dd.engine_of({"lab_version": "desk-engine-lab/v35"})[1] is dd._predict_v35
    assert dd.side_by_side({"lab_version": "desk-engine-lab/v35"}) and dd.uses_regime({"lab_version": "desk-engine-lab/v35"})
    assert not dd.uses_regime({"lab_version": "desk-engine-lab/v10"}) and dd.REGIME_STEP == dd.lab35().V.STEP
    assert dd.REGIME_ORIGINS == dd.lab35().NORM_WIN + 1


def test_load_model_builds_both_bundles(world35):
    model = world35["model"]
    assert model is not None and model["lab_version"] == "desk-engine-lab/v35" and dd.uses_vix(model)
    for name, libs in model["libs"].items():
        assert set(libs) == {"short", "long"}


def test_market_regime_is_the_research_ratio(world35):
    model, lab = {**world35["model"], "lvix": world35["lvix"]}, dd.lab35()
    mlp = world35["prices"]["SPY"]
    reg = dd.market_regime35(model, mlp, world35["lvix"])
    assert reg is not None and reg["n_origins"] == dd.REGIME_ORIGINS and reg["date"] == str(mlp.index[-1].date())
    L = model["layers"]["market"]
    uses_m = len(L["short"]["feats"]) > len(lab.V.OWN)
    md, mq, mp = [], [], []
    for end in range(len(mlp) - 1 - (dd.REGIME_ORIGINS - 1) * dd.REGIME_STEP, len(mlp), dd.REGIME_STEP):   # 오래된 쪽부터 다시 계산
        lp = mlp.iloc[:end + 1]
        st = lab.L6.latest_state6(lp, lp if uses_m else None, world35["lvix"])
        f = lab.L6.forecast_live6(model["libs"]["market"], L, st, None)
        _, p10 = lab.L10.v10_live(f["q"]["V6"], f["p"]["V6"])
        md.append(np.datetime64(lp.index[-1], "ns")), mq.append(f["q"]["V6"]), mp.append(p10[:, lab.I_DD])
    _, kt = lab.market_ratio(np.array(md), np.asarray(mq), mlp)
    _, ks = lab.market_tail_ratio(np.array(md), np.asarray(mq), np.asarray(mp))
    assert np.allclose(reg["kr"], kt[-1], equal_nan=True) and np.allclose(reg["ks"], ks[-1], equal_nan=True)
    raw = np.isfinite(kt[-1]).any()
    assert np.isfinite(reg["kr"]).any() and raw
    assert np.all((reg["kr"][np.isfinite(reg["kr"])] >= lab.K_LO) & (reg["kr"][np.isfinite(reg["kr"])] <= lab.K_HI))
    assert dd.market_regime35(model, None) is None and dd.market_regime35({"layers": {}, "libs": {}}, mlp) is None


def test_prediction_is_the_research_live_path(world35):
    lab = dd.lab35()
    model = {**world35["model"], "lvix": world35["lvix"]}
    mlp = world35["prices"]["SPY"]
    reg = dd.market_regime35(model, mlp, world35["lvix"])
    model["regime35"] = reg
    s = world35["prices"]["T0"]
    f = dd._predict_v35(model, "stock", s, mlp, "X")
    L = model["layers"]["stock"]
    st = lab.L6.latest_state6(s, mlp if len(L["short"]["feats"]) > len(lab.V.OWN) else None, world35["lvix"])
    g = lab.L6.forecast_live6(model["libs"]["stock"], L, st, None)
    kt = lab.combine_ratio(np.asarray(reg["kr"])[None], np.asarray(reg["ks"])[None])[0]
    w = lab.share_inputs(pd.DataFrame({"a": np.expm1(s.diff())}), mlp, ["a"], np.array([0]), np.array([np.datetime64(s.index[-1], "ns")]))[0]
    assert np.isfinite(w) and 0 <= w <= 1
    _, p35 = lab.reg_live(g["q"]["V6"], g["p"]["V6"], w, kt, down=True)
    _, p10 = lab.L10.v10_live(g["q"]["V6"], g["p"]["V6"])
    e = lab.I_DD
    assert np.allclose(f["q"], g["q"]["V6"]) and np.allclose(f["p"], p35, equal_nan=True)
    assert np.allclose(f["q_v1"], g["q"]["ENS1"]) and np.allclose(f["p_v1"], g["p"]["ENS1"], equal_nan=True)
    assert np.array_equal(np.delete(f["p"], e, axis=1), np.delete(p10, e, axis=1), equal_nan=True)   # 낙폭만 바뀐다
    assert np.abs(np.nan_to_num(f["p"][:, e] - p10[:, e])).max() > 1e-6
    fm = dd._predict_v35(model, "market", mlp, None, "SPY")                                         # 시장 층은 10판 그대로
    gm = lab.L6.forecast_live6(model["libs"]["market"], model["layers"]["market"], lab.L6.latest_state6(mlp, None, world35["lvix"]), None)
    assert np.allclose(fm["p"], lab.L10.v10_live(gm["q"]["V6"], gm["p"]["V6"])[1], equal_nan=True)
    fu = dd._predict_v35({**model, "regime35": None}, "stock", s, mlp, "X")                         # 국면을 모르면 κ = 1(35판)
    _, pu = lab.reg_live(g["q"]["V6"], g["p"]["V6"], w, np.full(lab.H, np.nan), down=True)
    assert np.allclose(fu["p"], pu, equal_nan=True)


def test_snapshot_records_v35_and_v1(world35, tmp_path):
    snap = _snap(world35, world35["lvix"])
    assert snap["status"] == "ok" and snap["model"]["lab_version"] == "desk-engine-lab/v35" and snap["model"]["compare"] == "ENS1"
    rg = snap["model"]["regime"]
    assert rg is not None and rg["n_origins"] == dd.REGIME_ORIGINS and "regime35" not in world35["model"]   # 받은 모형을 바꾸지 않는다
    r63 = next(r for r in snap["positions"][0]["horizons"] if r["h"] == 63)
    assert "v1" in r63 and 0 <= r63["p"]["dd15"] <= 1
    n = dd.write_snapshot(snap, tmp_path)
    rows = dd.read_history(tmp_path)
    assert n == len(rows) >= 3 and all(r["lab_version"] == "desk-engine-lab/v35" for r in rows)
    json.dumps(dd.read_snapshot(tmp_path))
    html = desk_page.render_body({"snap": snap})
    assert "35판 모형으로 읽는 중" in html and "10판 모형으로 읽는 중" not in html and "40판 모형으로 읽는 중" not in html
