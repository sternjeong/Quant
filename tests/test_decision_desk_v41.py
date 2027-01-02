"""판단판 41판 모형 읽기 — 설정(MODEL_STUDY = desk-engine-v41), lab_version 으로 엔진 고르기, 신용 스프레드 배율(credit_ratio_now = 연구 credit_ratio),
V41 확률 = 연구 실시간 경로(reg_live, cs), 신용을 모르면 35판 식과 같음, 시장 층 = V10, 같은 자리 ENS1 기록, 화면 설명."""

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


t41 = _mod("desk_engine_v41_tests", "tests/test_desk_engine_v41.py")     # 작은 가짜 41판 모형(전 경로)을 빌려 쓴다
small = t41.small


@pytest.fixture(scope="module")
def world41(small):
    d = small[0]
    m, assets = t41.t6._panel()
    lv = t41.t6._lvix(m)
    prices = {"SPY": m, **{f"T{k}": lp for k, lp in enumerate(assets.values())}}
    closes = {t: float(math.exp(s.iloc[-1])) for t, s in prices.items()}
    credit = t41.run.credit_spread(True, {"mlp": m})
    credit = credit * np.where(np.arange(len(credit)) >= len(credit) - 5, 1.6, 1.0)                # 마지막 며칠 스프레드가 벌어짐
    return {"dir": d / "o", "prices": prices, "closes": closes, "lvix": lv, "credit": credit, "model": dd.load_model(d / "o")}


def _snap(w, credit):
    holdings = [{"ticker": "T0", "quantity": 10, "purchase_price": 0.5}]
    return dd.build_snapshot(w["model"], w["prices"], w["closes"], holdings, ["T1"], cash=5.0, crash_lines=[],
                             now=datetime(2026, 12, 28, tzinfo=timezone.utc), lvix=w["lvix"], credit=credit)


def test_setting_is_v41():
    assert dd.MODEL_STUDY in ("desk-engine-v41", "desk-engine-v44", "desk-engine-v48", "desk-engine-v53", "desk-engine-v56", "desk-engine-v58", "desk-engine-v59", "desk-engine-v63", "desk-engine-v64", "desk-engine-v65", "desk-engine-v68", "desk-engine-v70", "desk-engine-v72", "desk-engine-v73", "desk-engine-v74", "desk-engine-v76", "desk-engine-v77")  # 2026-12-29 판단판은 77판(tests/test_decision_desk_v77.py)
    assert dd.engine_of({"lab_version": "desk-engine-lab/v41"})[1] is dd._predict_v41
    v41 = {"lab_version": "desk-engine-lab/v41"}
    assert dd.side_by_side(v41) and dd.uses_regime(v41) and dd.uses_credit(v41) and not dd.uses_credit({"lab_version": "desk-engine-lab/v35"})
    assert dd._regime_lab(v41) is dd.lab41() and dd.lab41().CS_POW == 1.0 and dd.lab40().CS_POW == 0.5


def test_credit_ratio_now_is_the_research_ratio(world41):
    c = world41["credit"]
    lab = dd.lab40()
    asof = world41["prices"]["SPY"].index[-1]
    r = dd.credit_ratio_now(c, asof)
    assert np.isclose(r, lab.credit_ratio(c, np.array([np.datetime64(asof, "ns")]))[0]) and r > 1.2
    assert math.isnan(dd.credit_ratio_now(None, asof)) and math.isnan(dd.credit_ratio_now(c, asof + pd.Timedelta(days=40)))   # 10일 넘게 묵으면 모름


def test_prediction_is_the_research_live_path(world41):
    lab = dd.lab41()
    model = {**world41["model"], "lvix": world41["lvix"]}
    mlp = world41["prices"]["SPY"]
    reg = dd.market_regime35(model, mlp, world41["lvix"])
    cs = dd.credit_ratio_now(world41["credit"], mlp.index[-1])
    model.update(regime35=reg, credit40=cs)
    s = world41["prices"]["T0"]
    f = dd._predict_v41(model, "stock", s, mlp, "X")
    L = model["layers"]["stock"]
    st = lab.L6.latest_state6(s, mlp if len(L["short"]["feats"]) > len(lab.V.OWN) else None, world41["lvix"])
    g = lab.L6.forecast_live6(model["libs"]["stock"], L, st, None)
    kt = lab.combine_ratio(np.asarray(reg["kr"])[None], np.asarray(reg["ks"])[None])[0]
    w = lab.share_inputs(pd.DataFrame({"a": np.expm1(s.diff())}), mlp, ["a"], np.array([0]), np.array([np.datetime64(s.index[-1], "ns")]))[0]
    _, p41 = lab.reg_live(g["q"]["V6"], g["p"]["V6"], w, kt, down=True, cs=cs)
    _, p35 = lab.reg_live(g["q"]["V6"], g["p"]["V6"], w, kt, down=True)
    e = lab.I_DD
    assert np.allclose(f["q"], g["q"]["V6"]) and np.allclose(f["p"], p41, equal_nan=True)
    assert np.abs(np.nan_to_num(p41[:, e] - p35[:, e])).max() > 1e-6                                  # 신용 배율이 실제로 바꾼다
    assert np.array_equal(np.delete(f["p"], e, axis=1), np.delete(p35, e, axis=1), equal_nan=True)   # 낙폭만 바뀐다
    fn = dd._predict_v41({**model, "credit40": math.nan}, "stock", s, mlp, "X")                       # 신용을 모르면 35판 식
    assert np.allclose(fn["p"], p35, equal_nan=True)
    fm = dd._predict_v41(model, "market", mlp, None, "SPY")                                            # 시장 층은 10판 그대로
    gm = lab.L6.forecast_live6(model["libs"]["market"], model["layers"]["market"], lab.L6.latest_state6(mlp, None, world41["lvix"]), None)
    assert np.allclose(fm["p"], lab.L10.v10_live(gm["q"]["V6"], gm["p"]["V6"])[1], equal_nan=True)


def test_snapshot_records_v41_and_credit(world41, tmp_path):
    snap = _snap(world41, world41["credit"])
    assert snap["status"] == "ok" and snap["model"]["lab_version"] == "desk-engine-lab/v41" and snap["model"]["compare"] == "ENS1"
    assert snap["model"]["regime"]["n_origins"] == dd.REGIME_ORIGINS and snap["model"]["credit"]["ratio"] > 1.2
    assert "credit40" not in world41["model"] and "regime35" not in world41["model"]                 # 받은 모형을 바꾸지 않는다
    none = _snap(world41, None)
    assert none["status"] == "ok" and none["model"]["credit"]["ratio"] is None and none["model"]["credit"]["last"] is None
    a = next(r for r in snap["positions"][0]["horizons"] if r["h"] == 63)["p"]["dd15"]
    b = next(r for r in none["positions"][0]["horizons"] if r["h"] == 63)["p"]["dd15"]
    assert a > b                                                                                       # 스프레드가 벌어지면 낙폭 확률이 오른다
    n = dd.write_snapshot(snap, tmp_path)
    rows = dd.read_history(tmp_path)
    assert n == len(rows) >= 3 and all(r["lab_version"] == "desk-engine-lab/v41" for r in rows)
    json.dumps(dd.read_snapshot(tmp_path))
    html = desk_page.render_body({"snap": snap})
    assert "41판 모형으로 읽는 중" in html and "40판 모형으로 읽는 중" not in html
