"""판단판 48판 모형 읽기 — 설정(MODEL_STUDY = desk-engine-v48), lab_version 으로 엔진 고르기, 층마다 신용 배율 창(model.json regime_rule.credit_window),
V48 확률 = 연구 실시간 경로(reg_live, 층마다 c̃, wreg), 업종 c̃ = 756일 창·종목 c̃ = 252일 창(44판과 같음), 시장 층 = V10, 같은 자리 ENS1 기록, 화면 설명."""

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


t48 = _mod("desk_engine_v48_tests", "tests/test_desk_engine_v48.py")     # 작은 가짜 48판 모형(전 경로)을 빌려 쓴다
small = t48.small


@pytest.fixture(scope="module")
def world48(small):
    d = small[0]
    m, assets = t48.t6._panel()
    lv = t48.t6._lvix(m)
    prices = {"SPY": m, **{f"T{k}": lp for k, lp in enumerate(assets.values())}}
    closes = {t: float(math.exp(s.iloc[-1])) for t, s in prices.items()}
    credit = t48.run.credit_spread(True, {"mlp": m})
    credit = credit * np.where(np.arange(len(credit)) >= len(credit) - 5, 1.6, 1.0)                # 마지막 며칠 스프레드가 벌어짐
    return {"dir": d / "o", "prices": prices, "closes": closes, "lvix": lv, "credit": credit, "model": dd.load_model(d / "o")}


def _snap(w, credit):
    holdings = [{"ticker": "T0", "quantity": 10, "purchase_price": 0.5}]
    return dd.build_snapshot(w["model"], w["prices"], w["closes"], holdings, ["T1"], cash=5.0, crash_lines=[],
                             now=datetime(2026, 12, 28, tzinfo=timezone.utc), lvix=w["lvix"], credit=credit)


def test_setting_is_v48():
    assert dd.MODEL_STUDY in ("desk-engine-v48", "desk-engine-v53", "desk-engine-v56", "desk-engine-v58", "desk-engine-v59", "desk-engine-v63", "desk-engine-v64", "desk-engine-v65", "desk-engine-v68", "desk-engine-v70", "desk-engine-v72", "desk-engine-v73", "desk-engine-v74", "desk-engine-v76", "desk-engine-v77")                       # 2026-12-29 판단판은 77판(tests/test_decision_desk_v77.py)
    assert dd.engine_of({"lab_version": "desk-engine-lab/v48"})[1] is dd._predict_v48
    v48 = {"lab_version": "desk-engine-lab/v48"}
    assert dd.side_by_side(v48) and dd.uses_regime(v48) and dd.uses_credit(v48) and not dd.uses_credit({"lab_version": "desk-engine-lab/v35"})
    assert dd._regime_lab(v48) is dd.lab48() and (dd.lab48().W_REG_IND, dd.lab48().W_REG_STK) == (0.65, 0.9)
    assert dd.credit_windows48(v48) == {"industry": (756, 600), "stock": (252, 200)}
    assert dd.credit_windows48({"regime_rule": {"credit_window": {"industry": [500, 400], "stock": [100, 80]}}}) == {"industry": (500, 400), "stock": (100, 80)}


def test_credit_ratio_now_is_the_research_ratio(world48):
    c = world48["credit"]
    lab = dd.lab40()
    asof = world48["prices"]["SPY"].index[-1]
    r = dd.credit_ratio_now(c, asof)
    assert np.isclose(r, lab.credit_ratio(c, np.array([np.datetime64(asof, "ns")]))[0]) and r > 1.2
    assert math.isnan(dd.credit_ratio_now(None, asof)) and math.isnan(dd.credit_ratio_now(c, asof + pd.Timedelta(days=40)))   # 10일 넘게 묵으면 모름
    d = np.array([np.datetime64(asof, "ns")])
    assert np.isclose(dd.credit_ratio_now(c, asof, 252, 200), r)                                       # 종목 창 = 44판
    ri = dd.credit_ratio_now(c, asof, 756, 600)
    assert np.isclose(ri, dd.lab48().credit_ratio(c, d, 756, 600)[0], equal_nan=True) and np.allclose(dd.lab48().credit_ratio(c, d, 756, 600), t48.lab47.credit_ratio(c, d), equal_nan=True)   # 업종 창 = 47판


def test_prediction_is_the_research_live_path(world48):
    lab = dd.lab48()
    model = {**world48["model"], "lvix": world48["lvix"]}
    mlp = world48["prices"]["SPY"]
    reg = dd.market_regime35(model, mlp, world48["lvix"])
    cs = dd.credit_ratio_now(world48["credit"], mlp.index[-1])
    csi = cs * 1.3                                                                                     # 업종 c̃ 를 다르게 두어 층마다 읽는지 본다
    model.update(regime35=reg, credit40=cs, credit48={"industry": csi, "stock": cs})
    s = world48["prices"]["T0"]
    assert model["dd_rule"]["reg_weight"] == {"industry": 0.65, "stock": 0.9}
    f = dd._predict_v48(model, "stock", s, mlp, "X")
    L = model["layers"]["stock"]
    st = lab.L6.latest_state6(s, mlp if len(L["short"]["feats"]) > len(lab.V.OWN) else None, world48["lvix"])
    g = lab.L6.forecast_live6(model["libs"]["stock"], L, st, None)
    kt = lab.combine_ratio(np.asarray(reg["kr"])[None], np.asarray(reg["ks"])[None])[0]
    w = lab.share_inputs(pd.DataFrame({"a": np.expm1(s.diff())}), mlp, ["a"], np.array([0]), np.array([np.datetime64(s.index[-1], "ns")]))[0]
    _, p44 = lab.reg_live(g["q"]["V6"], g["p"]["V6"], w, kt, down=True, cs=cs, wreg=0.9)
    _, p41 = lab.reg_live(g["q"]["V6"], g["p"]["V6"], w, kt, down=True, cs=cs)
    _, p35 = lab.reg_live(g["q"]["V6"], g["p"]["V6"], w, kt, down=True, wreg=0.9)
    e = lab.I_DD
    assert np.allclose(f["q"], g["q"]["V6"]) and np.allclose(f["p"], p44, equal_nan=True)
    assert np.abs(np.nan_to_num(p44[:, e] - p41[:, e])).max() > 1e-6                                  # 무게가 실제로 바꾼다
    assert np.array_equal(np.delete(f["p"], e, axis=1), np.delete(p41, e, axis=1), equal_nan=True)   # 낙폭만 바뀐다
    assert np.allclose(dd.lab41().reg_live(g["q"]["V6"], g["p"]["V6"], w, kt, down=True, cs=cs)[1], p41, equal_nan=True)   # 무게 0.5 = 41판 식
    assert np.allclose(dd._predict_v44(model, "stock", s, mlp, "X")["p"], f["p"], equal_nan=True)     # 종목 = 44판(같은 252일 c̃)
    seen, real = {}, dd._predict_regime
    dd._predict_regime = lambda model_, layer_, s_, mlp_, m_, cs_, wreg_=None: seen.setdefault(layer_, (cs_, wreg_, m_))
    try:
        dd._predict_v48(model, "industry", s, mlp, "X"), dd._predict_v48(model, "stock", s, mlp, "X")
    finally:
        dd._predict_regime = real
    assert seen["industry"][:2] == (csi, 0.65) and seen["stock"][:2] == (cs, 0.9) and seen["industry"][2] is lab   # 층마다 c̃·무게
    fn = dd._predict_v48({**model, "credit40": math.nan, "credit48": {"stock": math.nan}}, "stock", s, mlp, "X")                       # 신용을 모르면 κ 그대로
    assert np.allclose(fn["p"], p35, equal_nan=True)
    fd = dd._predict_v48({k: v for k, v in model.items() if k != "dd_rule"}, "stock", s, mlp, "X")   # 모형에 무게가 없으면 연구 상수
    assert np.allclose(fd["p"], p44, equal_nan=True)
    fm = dd._predict_v48(model, "market", mlp, None, "SPY")                                            # 시장 층은 10판 그대로
    gm = lab.L6.forecast_live6(model["libs"]["market"], model["layers"]["market"], lab.L6.latest_state6(mlp, None, world48["lvix"]), None)
    assert np.allclose(fm["p"], lab.L10.v10_live(gm["q"]["V6"], gm["p"]["V6"])[1], equal_nan=True)


def test_snapshot_records_v48_and_credit(world48, tmp_path):
    snap = _snap(world48, world48["credit"])
    assert snap["status"] == "ok" and snap["model"]["lab_version"] == "desk-engine-lab/v48" and snap["model"]["compare"] == "ENS1"
    assert snap["model"]["regime"]["n_origins"] == dd.REGIME_ORIGINS and snap["model"]["credit"]["ratio"] > 1.2
    by = snap["model"]["credit"]["by_layer"]
    assert set(by) == {"industry", "stock"} and np.isclose(by["stock"], snap["model"]["credit"]["ratio"])
    assert "credit40" not in world48["model"] and "credit48" not in world48["model"] and "regime35" not in world48["model"]                 # 받은 모형을 바꾸지 않는다
    none = _snap(world48, None)
    assert none["status"] == "ok" and none["model"]["credit"]["ratio"] is None and none["model"]["credit"]["last"] is None
    a = next(r for r in snap["positions"][0]["horizons"] if r["h"] == 63)["p"]["dd15"]
    b = next(r for r in none["positions"][0]["horizons"] if r["h"] == 63)["p"]["dd15"]
    assert a > b                                                                                       # 스프레드가 벌어지면 낙폭 확률이 오른다
    n = dd.write_snapshot(snap, tmp_path)
    rows = dd.read_history(tmp_path)
    assert n == len(rows) >= 3 and all(r["lab_version"] == "desk-engine-lab/v48" for r in rows)
    json.dumps(dd.read_snapshot(tmp_path))
    html = desk_page.render_body({"snap": snap})
    assert "48판 모형으로 읽는 중" in html and "44판 모형으로 읽는 중" not in html
