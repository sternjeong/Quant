"""판단판 56판 모형 읽기 — 설정(MODEL_STUDY = desk-engine-v56), lab_version 으로 엔진 고르기, 산업 생산 규칙(model.json regime_rule.industrial_rule),
그날 산업 생산 배율 h = 연구 ip_mult(업종 1·종목 1.2), V56 확률 = 연구 실시간 경로(층마다 c̃·g·h), 산업 생산을 모르면 53판과 같은 판단, 화면 설명."""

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


t56 = _mod("desk_engine_v56_tests", "tests/test_desk_engine_v56.py")     # 작은 가짜 56판 모형(전 경로)을 빌려 쓴다
small = t56.small


def _ip_down(asof) -> pd.Series:
    """기준일에 아는 가장 최근 달(기준일 달 − 2)의 산업 생산이 1년 전보다 낮은 월 시계열."""
    last = pd.Timestamp(asof).to_period("M") - 2
    idx = pd.period_range(end=last, periods=24, freq="M").to_timestamp(how="start")
    v = pd.Series(100.0, index=idx)
    v.iloc[-1] = 95.0
    return v


@pytest.fixture(scope="module")
def world56(small):
    d = small[0]
    m, assets = t56.t6._panel()
    lv = t56.t6._lvix(m)
    prices = {"SPY": m, **{f"T{k}": lp for k, lp in enumerate(assets.values())}}
    closes = {t: float(math.exp(s.iloc[-1])) for t, s in prices.items()}
    credit = t56.run.credit_spread(True, {"mlp": m})
    term = pd.Series(1.0, index=credit.index)                                                          # 역전 없음 — g = 1
    return {"dir": d / "o", "prices": prices, "closes": closes, "lvix": lv, "credit": credit, "term": term, "ip": _ip_down(m.index[-1]), "model": dd.load_model(d / "o")}


def _snap(w, ip, credit="same"):
    holdings = [{"ticker": "T0", "quantity": 10, "purchase_price": 0.5}]
    return dd.build_snapshot(w["model"], w["prices"], w["closes"], holdings, ["T1"], cash=5.0, crash_lines=[],
                             now=datetime(2026, 12, 30, tzinfo=timezone.utc), lvix=w["lvix"], credit=w["credit"] if credit == "same" else credit, term=w["term"], ip=ip)


def test_setting_is_v56():
    assert dd.MODEL_STUDY in ("desk-engine-v56", "desk-engine-v58", "desk-engine-v59", "desk-engine-v63", "desk-engine-v64", "desk-engine-v65", "desk-engine-v68", "desk-engine-v70", "desk-engine-v72", "desk-engine-v73", "desk-engine-v74", "desk-engine-v76", "desk-engine-v77") and dd.MODEL_DIR.name == dd.MODEL_STUDY   # 2026-12-31 판단판은 77판(tests/test_decision_desk_v77.py)
    assert dd.engine_of({"lab_version": "desk-engine-lab/v56"})[1] is dd._predict_v56
    v56 = {"lab_version": "desk-engine-lab/v56"}
    assert dd.side_by_side(v56) and dd.uses_regime(v56) and dd.uses_credit(v56) and dd.uses_term(v56) and dd.uses_ip(v56) and not dd.uses_ip({"lab_version": "desk-engine-lab/v53"})
    assert dd._regime_lab(v56) is dd.lab56() and (dd.lab56().W_REG_IND, dd.lab56().W_REG_STK) == (0.65, 0.9)
    assert dd.credit_windows48(v56) == {"industry": (756, 600), "stock": (252, 200)} and dd.term_rule53(v56) == ({"industry": 1.0, "stock": 1.2}, (252, 200))
    assert dd.ip_rule56(v56) == {"industry": 1.0, "stock": 1.2}
    assert dd.ip_rule56({"regime_rule": {"industrial_rule": {"mult": {"industry": 1.1, "stock": 1.5}}}}) == {"industry": 1.1, "stock": 1.5}


def test_model_has_industrial_rule(world56):
    assert world56["model"]["lab_version"] == "desk-engine-lab/v56"
    assert dd.ip_rule56(world56["model"]) == {"industry": 1.0, "stock": 1.2}


def test_ip_mult_now_is_the_research_multiplier(world56):
    ip = world56["ip"]
    asof = world56["prices"]["SPY"].index[-1]
    d = np.array([np.datetime64(asof, "ns")])
    assert dd.ip_mult_now(ip, asof, 1.2) == 1.2 == float(dd.lab56().ip_mult(ip, d, mult=1.2)[0])
    assert dd.ip_mult_now(ip, asof, 1.0) == 1.0                                                        # 업종 배율 1
    assert dd.ip_mult_now(None, asof, 1.2) == 1.0 and dd.ip_mult_now(ip, asof + pd.Timedelta(days=70), 1.2) == 1.0   # 모르거나 묵으면 1
    assert dd.ip_mult_now(pd.Series(100.0, index=ip.index), asof, 1.2) == 1.0                         # 줄지 않으면 1


def test_prediction_uses_credit_times_ip(world56):
    model = {**world56["model"], "lvix": world56["lvix"]}
    mlp = world56["prices"]["SPY"]
    model.update(regime35=dd.market_regime35(model, mlp, world56["lvix"]), credit48={"industry": 1.1, "stock": 1.3 * 1.2})
    s = world56["prices"]["T0"]
    seen, real = {}, dd._predict_regime
    dd._predict_regime = lambda model_, layer_, s_, mlp_, m_, cs_, wreg_=None: seen.setdefault(layer_, (cs_, wreg_, m_))
    try:
        dd._predict_v56(model, "industry", s, mlp, "X"), dd._predict_v56(model, "stock", s, mlp, "X")
    finally:
        dd._predict_regime = real
    assert seen["industry"][:2] == (1.1, 0.65) and seen["stock"][:2] == (1.3 * 1.2, 0.9) and seen["stock"][2] is dd.lab56()
    f56 = dd._predict_v56(model, "stock", s, mlp, "X")
    f53 = dd._predict_v53(model, "stock", s, mlp, "X")
    assert np.allclose(f56["p"], f53["p"], equal_nan=True) and np.allclose(f56["q"], f53["q"])       # 같은 c̃·g·h 면 53판 계산과 같다


def test_snapshot_records_ip_and_raises_stock_drawdown(world56):
    snap = _snap(world56, world56["ip"])
    assert snap["status"] == "ok" and snap["model"]["lab_version"] == "desk-engine-lab/v56"
    assert snap["model"]["industrial"]["mult"] == {"industry": 1.0, "stock": 1.2} and snap["model"]["industrial"]["last"] == str(world56["ip"].index[-1].date())
    assert snap["model"]["term"]["mult"] == {"industry": 1.0, "stock": 1.0}
    none = _snap(world56, None)
    assert none["model"]["industrial"]["mult"] == {"industry": 1.0, "stock": 1.0} and none["model"]["industrial"]["last"] is None
    assert "credit48" not in world56["model"] and "regime35" not in world56["model"]                  # 받은 모형을 바꾸지 않는다
    a = next(r for r in snap["positions"][0]["horizons"] if r["h"] == 63)["p"]["dd15"]
    b = next(r for r in none["positions"][0]["horizons"] if r["h"] == 63)["p"]["dd15"]
    assert a > b                                                                                       # 산업 생산이 줄면 종목 낙폭 확률이 오른다
    nc = _snap(world56, world56["ip"], credit=None)
    nn = _snap(world56, None, credit=None)
    pa = next(r for r in nc["positions"][0]["horizons"] if r["h"] == 63)["p"]["dd15"]
    pb = next(r for r in nn["positions"][0]["horizons"] if r["h"] == 63)["p"]["dd15"]
    assert pa > pb                                                                                     # c̃ 를 몰라도 h > 1 이면 1·h(연구 ip_cs)
    html = desk_page.render_body({"snap": snap})
    assert "56판 모형으로 읽는 중" in html and "53판 모형으로 읽는 중" not in html
