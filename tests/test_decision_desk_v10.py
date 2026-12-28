"""판단판 10판 모형 읽기 — 설정(MODEL_STUDY = desk-engine-v10), lab_version 으로 엔진 고르기, 묶음(짧은·긴) 서고, V10 확률 = 연구 실시간 경로,
같은 자리 ENS1 기록, 시장 층 VIX(있을 때·없을 때), 화면 설명."""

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


t10 = _mod("desk_engine_v10_tests", "tests/test_desk_engine_v10.py")     # 작은 가짜 10판 모형(전 경로)을 빌려 쓴다
small = t10.small


@pytest.fixture(scope="module")
def world10(small):
    d, _ = small
    m, assets = t10.t6._panel()
    lv = t10.t6._lvix(m)
    prices = {"SPY": m, **{f"T{k}": lp for k, lp in enumerate(assets.values())}}
    closes = {t: float(math.exp(s.iloc[-1])) for t, s in prices.items()}
    return {"dir": d / "o", "prices": prices, "closes": closes, "lvix": lv, "model": dd.load_model(d / "o")}


def _snap(w, lvix):
    holdings = [{"ticker": "T0", "quantity": 10, "purchase_price": 0.5}]
    return dd.build_snapshot(w["model"], w["prices"], w["closes"], holdings, ["T1"], cash=5.0, crash_lines=[],
                             now=datetime(2026, 12, 3, tzinfo=timezone.utc), lvix=lvix)


def test_setting_is_v10():
    assert dd.MODEL_STUDY.startswith("desk-engine-v")                                       # 2026-12-28 판단판은 41판(tests/test_decision_desk_v41.py)
    assert dd.engine_of({"lab_version": "desk-engine-lab/v10"})[1] is dd._predict_v10
    assert dd.side_by_side({"lab_version": "desk-engine-lab/v10"})


def test_load_model_builds_both_bundles(world10):
    model = world10["model"]
    assert model is not None and model["lab_version"] == "desk-engine-lab/v10" and dd.uses_vix(model)
    for name, libs in model["libs"].items():
        assert set(libs) == {"short", "long"}
        for t in ("short", "long"):
            assert libs[t]["HX"].shape[1] == len(model["layers"][name][t]["hx"])
    assert not dd.uses_vix({"layers": {"stock": model["layers"]["stock"]}})


def test_prediction_is_the_research_live_path(world10):
    model, lab = world10["model"], dd.lab10()
    s, mlp = world10["prices"]["T0"], world10["prices"]["SPY"]
    m = {**model, "lvix": world10["lvix"]}
    for layer, lp, mk in (("stock", s, mlp), ("market", mlp, None)):
        f = dd._predict_v10(m, layer, lp, mk, "X")
        L = model["layers"][layer]
        st = lab.L6.latest_state6(lp, mk if len(L["short"]["feats"]) > len(lab.V.OWN) else None, world10["lvix"])
        g = lab.L6.forecast_live6(model["libs"][layer], L, st, None)
        _, p10 = lab.v10_live(g["q"]["V6"], g["p"]["V6"])
        assert np.allclose(f["q"], g["q"]["V6"]) and np.allclose(f["p"], p10, equal_nan=True)
        assert np.allclose(f["q_v1"], g["q"]["ENS1"]) and np.allclose(f["p_v1"], g["p"]["ENS1"], equal_nan=True)
        e = lab.I_DD
        assert np.array_equal(np.delete(f["p"], e, axis=1), np.delete(g["p"]["V6"], e, axis=1), equal_nan=True)   # 낙폭만 바뀐다


def test_snapshot_records_v10_and_v1(world10, tmp_path):
    snap = _snap(world10, world10["lvix"])
    assert snap["status"] == "ok" and snap["model"]["lab_version"] == "desk-engine-lab/v10" and snap["model"]["compare"] == "ENS1"
    assert snap["model"]["vix_known"] is True and "lvix" not in world10["model"]               # 받은 모형을 바꾸지 않는다
    r63 = next(r for r in snap["market"]["horizons"] if r["h"] == 63)
    assert "v1" in r63 and "beat" not in r63["p"] and 0 <= r63["p"]["dd15"] <= 1
    n = dd.write_snapshot(snap, tmp_path)
    rows = dd.read_history(tmp_path)
    assert n == len(rows) >= 3 and all(r["lab_version"] == "desk-engine-lab/v10" for r in rows)
    json.dumps(dd.read_snapshot(tmp_path))


def test_without_vix_market_still_reads(world10):
    a, b = _snap(world10, world10["lvix"]), _snap(world10, None)
    assert b["status"] == "ok" and b["model"]["vix_known"] is False and b["market"].get("horizons")
    pa = [r["p"]["dd15"] for r in a["market"]["horizons"]]
    pb = [r["p"]["dd15"] for r in b["market"]["horizons"]]
    assert pa != pb                                                                            # 시장 층은 VIX 를 쓴다
    assert [r["q"] for r in a["positions"][0]["horizons"]] == [r["q"] for r in b["positions"][0]["horizons"]]   # 종목 층은 쓰지 않는다
    html = desk_page.render_body({"snap": b})
    assert "10판 모형으로 읽는 중" in html and "VIX 를 받지 못해" in html and "3판 모형" not in html
    assert "VIX 를 받지 못해" not in desk_page.render_body({"snap": a})


def test_vix_log_matches_lab():
    close = pd.Series([20.0, 0.0, 25.0], index=pd.date_range("2026-01-01", periods=3))
    v = dd.vix_log(close)
    assert len(v) == 2 and v.iloc[0] == pytest.approx(math.log(0.20 / math.sqrt(252)))
    assert dd.vix_log(None) is None and dd.vix_log(pd.Series(dtype=float)) is None
