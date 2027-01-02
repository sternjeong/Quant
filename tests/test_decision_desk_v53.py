"""판단판 53판 모형 읽기 — 설정(MODEL_STUDY = desk-engine-v53), lab_version 으로 엔진 고르기, 금리차 규칙(model.json regime_rule.term_rule),
그날 금리차 배율 g = 연구 term_mult(업종 1·종목 1.2, 역전 뒤 다시 가팔라진 때만), V53 확률 = 연구 실시간 경로(층마다 c̃·g), 금리차를 모르면 48판과 같은 판단, 화면 설명."""

from __future__ import annotations

import importlib.util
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


t53 = _mod("desk_engine_v53_tests", "tests/test_desk_engine_v53.py")     # 작은 가짜 53판 모형(전 경로)을 빌려 쓴다
small = t53.small


@pytest.fixture(scope="module")
def world53(small):
    d = small[0]
    m, assets = t53.t6._panel()
    lv = t53.t6._lvix(m)
    prices = {"SPY": m, **{f"T{k}": lp for k, lp in enumerate(assets.values())}}
    closes = {t: float(math.exp(s.iloc[-1])) for t, s in prices.items()}
    credit = t53.run.credit_spread(True, {"mlp": m})
    term = pd.Series(1.0, index=credit.index)
    term.iloc[-30:-20] = -0.3                                                                          # 지난 한 달 안에 곡선이 잠깐 역전
    return {"dir": d / "o", "prices": prices, "closes": closes, "lvix": lv, "credit": credit, "term": term, "model": dd.load_model(d / "o")}


def _snap(w, term, credit="same"):
    holdings = [{"ticker": "T0", "quantity": 10, "purchase_price": 0.5}]
    return dd.build_snapshot(w["model"], w["prices"], w["closes"], holdings, ["T1"], cash=5.0, crash_lines=[],
                             now=datetime(2026, 12, 29, tzinfo=timezone.utc), lvix=w["lvix"], credit=w["credit"] if credit == "same" else credit, term=term)


def test_setting_is_v53():
    assert dd.MODEL_STUDY in ("desk-engine-v53", "desk-engine-v56", "desk-engine-v58", "desk-engine-v59", "desk-engine-v63", "desk-engine-v64", "desk-engine-v65", "desk-engine-v68", "desk-engine-v70", "desk-engine-v72", "desk-engine-v73", "desk-engine-v74", "desk-engine-v76", "desk-engine-v77") and dd.MODEL_DIR.name == dd.MODEL_STUDY   # 2026-12-30 판단판은 77판(tests/test_decision_desk_v77.py)
    assert dd.engine_of({"lab_version": "desk-engine-lab/v53"})[1] is dd._predict_v53
    v53 = {"lab_version": "desk-engine-lab/v53"}
    assert dd.side_by_side(v53) and dd.uses_regime(v53) and dd.uses_credit(v53) and dd.uses_term(v53) and not dd.uses_term({"lab_version": "desk-engine-lab/v48"})
    assert dd._regime_lab(v53) is dd.lab53() and (dd.lab53().W_REG_IND, dd.lab53().W_REG_STK) == (0.65, 0.9)
    assert dd.credit_windows48(v53) == {"industry": (756, 600), "stock": (252, 200)}
    assert dd.term_rule53(v53) == ({"industry": 1.0, "stock": 1.2}, (252, 200))
    assert dd.term_rule53({"regime_rule": {"term_rule": {"win": [100, 80], "mult": {"industry": 1.1, "stock": 1.5}}}}) == ({"industry": 1.1, "stock": 1.5}, (100, 80))


def test_model_has_term_rule(world53):
    assert world53["model"]["lab_version"] == "desk-engine-lab/v53"
    assert dd.term_rule53(world53["model"]) == ({"industry": 1.0, "stock": 1.2}, (252, 200))


def test_term_mult_now_is_the_research_multiplier(world53):
    t = world53["term"]
    asof = world53["prices"]["SPY"].index[-1]
    d = np.array([np.datetime64(asof, "ns")])
    assert dd.term_mult_now(t, asof, 1.2) == 1.2 == float(dd.lab53().term_mult(t, d, mult=1.2)[0])
    assert dd.term_mult_now(t, asof, 1.0) == 1.0                                                       # 업종 배율 1
    assert dd.term_mult_now(None, asof, 1.2) == 1.0 and dd.term_mult_now(t, asof + pd.Timedelta(days=40), 1.2) == 1.0   # 모르거나 10일 넘게 묵으면 1
    assert dd.term_mult_now(pd.Series(1.0, index=t.index), asof, 1.2) == 1.0                         # 역전이 없으면 1
    inv = t.copy()
    inv.iloc[-5:] = -0.1
    assert dd.term_mult_now(inv, asof, 1.2) == 1.0 and dd.term_mult_now(inv, asof, 1.2, steep=False) == 1.2   # 역전 중에는 1(53판), 50·51판 규칙이면 1.2
    assert dd.term_steep53(world53["model"]) is True and dd.term_steep53({}) is True and dd.term_steep53({"regime_rule": {"term_rule": {"steep": False}}}) is False


def test_prediction_uses_credit_times_term(world53):
    model = {**world53["model"], "lvix": world53["lvix"]}
    mlp = world53["prices"]["SPY"]
    model.update(regime35=dd.market_regime35(model, mlp, world53["lvix"]), credit48={"industry": 1.1, "stock": 1.3 * 1.2})
    s = world53["prices"]["T0"]
    seen, real = {}, dd._predict_regime
    dd._predict_regime = lambda model_, layer_, s_, mlp_, m_, cs_, wreg_=None: seen.setdefault(layer_, (cs_, wreg_, m_))
    try:
        dd._predict_v53(model, "industry", s, mlp, "X"), dd._predict_v53(model, "stock", s, mlp, "X")
    finally:
        dd._predict_regime = real
    assert seen["industry"][:2] == (1.1, 0.65) and seen["stock"][:2] == (1.3 * 1.2, 0.9) and seen["stock"][2] is dd.lab53()
    f53 = dd._predict_v53(model, "stock", s, mlp, "X")
    f48 = dd._predict_v48(model, "stock", s, mlp, "X")
    assert np.allclose(f53["p"], f48["p"], equal_nan=True) and np.allclose(f53["q"], f48["q"])       # 같은 c̃·g 면 48판 계산과 같다


def test_snapshot_records_term_and_raises_stock_drawdown(world53):
    snap = _snap(world53, world53["term"])
    assert snap["status"] == "ok" and snap["model"]["lab_version"] == "desk-engine-lab/v53"
    assert snap["model"]["term"]["mult"] == {"industry": 1.0, "stock": 1.2} and snap["model"]["term"]["steep"] is True and snap["model"]["term"]["last"] == str(world53["term"].index[-1].date())
    by = snap["model"]["credit"]["by_layer"]
    assert set(by) == {"industry", "stock"}                                                            # 기록하는 c̃ 는 g 를 곱하기 전 값
    none = _snap(world53, None)
    assert none["model"]["term"]["mult"] == {"industry": 1.0, "stock": 1.0} and none["model"]["term"]["last"] is None
    assert "credit48" not in world53["model"] and "regime35" not in world53["model"]                  # 받은 모형을 바꾸지 않는다
    a = next(r for r in snap["positions"][0]["horizons"] if r["h"] == 63)["p"]["dd15"]
    b = next(r for r in none["positions"][0]["horizons"] if r["h"] == 63)["p"]["dd15"]
    assert np.isfinite(by["stock"]) and a > b                                                          # 역전이면 종목 낙폭 확률이 오른다
    nc = _snap(world53, world53["term"], credit=None)
    nn = _snap(world53, None, credit=None)
    pa = next(r for r in nc["positions"][0]["horizons"] if r["h"] == 63)["p"]["dd15"]
    pb = next(r for r in nn["positions"][0]["horizons"] if r["h"] == 63)["p"]["dd15"]
    assert pa == pb                                                                                    # c̃ 를 모르면 g 도 쓰지 않는다
    html = desk_page.render_body({"snap": snap})
    assert "53판 모형으로 읽는 중" in html and "48판 모형으로 읽는 중" not in html
