"""판단판 59판 모형 읽기 — 설정(MODEL_STUDY = desk-engine-v59), lab_version 으로 엔진 고르기, 시장 추세 규칙(model.json regime_rule.industrial_rule.trend_win·trend_asof),
종목 층 h 는 그날 SPY 로그 종가 < 직전 200 거래일 평균인 날만(연구 trend_down·trend_confirm — 모르면 1; 신용 확인은 쓰지 않음), V59 확률 = 연구 실시간 경로, 화면 설명."""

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


t59 = _mod("desk_engine_v59_tests", "tests/test_desk_engine_v59.py")     # 작은 가짜 59판 모형(전 경로)을 빌려 쓴다
small = t59.small


def _ip_down(asof) -> pd.Series:
    """기준일에 아는 가장 최근 달(기준일 달 − 2)의 산업 생산이 1년 전보다 낮은 월 시계열."""
    last = pd.Timestamp(asof).to_period("M") - 2
    idx = pd.period_range(end=last, periods=24, freq="M").to_timestamp(how="start")
    v = pd.Series(100.0, index=idx)
    v.iloc[-1] = 95.0
    return v


def _credit(idx, last: float) -> pd.Series:
    """평소 1%p, 마지막 날만 last — 종목 c̃(252일 바탕) = last."""
    c = pd.Series(1.0, index=idx)
    c.iloc[-1] = last
    return c


@pytest.fixture(scope="module")
def world59(small):
    d = small[0]
    m, assets = t59.t6._panel()
    lv = t59.t6._lvix(m)
    prices = {"SPY": m, **{f"T{k}": lp for k, lp in enumerate(assets.values())}}
    closes = {t: float(math.exp(s.iloc[-1])) for t, s in prices.items()}
    return {"dir": d / "o", "prices": prices, "closes": closes, "lvix": lv, "term": pd.Series(1.0, index=m.index),   # 역전 없음 — g = 1
            "ip": _ip_down(m.index[-1]), "model": dd.load_model(d / "o")}


def _snap(w, credit, ip="same"):
    holdings = [{"ticker": "T0", "quantity": 10, "purchase_price": 0.5}]
    return dd.build_snapshot(w["model"], w["prices"], w["closes"], holdings, ["T1"], cash=5.0, crash_lines=[],
                             now=datetime(2026, 12, 31, tzinfo=timezone.utc), lvix=w["lvix"], credit=credit, term=w["term"],
                             ip=w["ip"] if ip == "same" else ip)


def _dd63(snap) -> float:
    return next(r for r in snap["positions"][0]["horizons"] if r["h"] == 63)["p"]["dd15"]


def _mlp_trend(m: pd.Series, down: bool) -> pd.Series:
    """마지막 날 값만 바꿔 200일 평균보다 확실히 낮게(down) 또는 높게 만든 SPY 로그 종가."""
    x = m.copy()
    avg = x.iloc[-200:].mean()
    x.iloc[-1] = avg - 0.5 if down else avg + 0.5
    return x


def _snap_m(w, mlp, credit, ip="same"):
    prices = {**w["prices"], "SPY": mlp}
    holdings = [{"ticker": "T0", "quantity": 10, "purchase_price": 0.5}]
    return dd.build_snapshot(w["model"], prices, w["closes"], holdings, ["T1"], cash=5.0, crash_lines=[],
                             now=datetime(2026, 12, 31, tzinfo=timezone.utc), lvix=w["lvix"], credit=credit, term=w["term"],
                             ip=w["ip"] if ip == "same" else ip)


def test_setting_is_v59():
    assert dd.MODEL_STUDY in ("desk-engine-v59", "desk-engine-v63", "desk-engine-v64", "desk-engine-v65", "desk-engine-v68", "desk-engine-v70", "desk-engine-v72", "desk-engine-v73", "desk-engine-v74", "desk-engine-v76", "desk-engine-v77") and dd.MODEL_DIR.name == dd.MODEL_STUDY   # 2026-12-31 판단판은 77판(tests/test_decision_desk_v77.py)
    v59 = {"lab_version": "desk-engine-lab/v59"}
    assert dd.engine_of(v59)[1] is dd._predict_v59
    assert dd.side_by_side(v59) and dd.uses_regime(v59) and dd.uses_credit(v59) and dd.uses_term(v59) and dd.uses_ip(v59)
    assert dd._regime_lab(v59) is dd.lab59() and (dd.lab59().W_REG_IND, dd.lab59().W_REG_STK) == (0.65, 0.9)
    assert dd.credit_windows48(v59) == {"industry": (756, 600), "stock": (252, 200)} and dd.term_rule53(v59) == ({"industry": 1.0, "stock": 1.2}, (252, 200))
    assert dd.ip_rule56(v59) == {"industry": 1.0, "stock": 1.2} and dd.trend_rule59(v59) == (200, 200, 10)
    assert dd.trend_rule59({"regime_rule": {"industrial_rule": {"trend_win": [100, 80], "trend_asof": 5}}}) == (100, 80, 5)


def test_model_has_trend_rule(world59):
    assert world59["model"]["lab_version"] == "desk-engine-lab/v59"
    assert dd.ip_rule56(world59["model"]) == {"industry": 1.0, "stock": 1.2} and dd.trend_rule59(world59["model"]) == (200, 200, 10)


def test_trend_down_now_is_the_research_rule(world59):
    m = world59["prices"]["SPY"]
    asof = m.index[-1]
    d = np.array([np.datetime64(asof, "ns")])
    for down in (True, False):
        x = _mlp_trend(m, down)
        assert dd.trend_down_now(x, asof, 200, 200, 10) == float(down) == float(dd.lab59().trend_down(x, d)[0])
    assert math.isnan(dd.trend_down_now(None, asof, 200, 200, 10)) and math.isnan(dd.trend_down_now(m.iloc[-100:], asof, 200, 200, 10))   # 모르거나 200일보다 짧으면 모름


def test_prediction_uses_layer_credit(world59):
    model = {**world59["model"], "lvix": world59["lvix"]}
    mlp = world59["prices"]["SPY"]
    model.update(regime35=dd.market_regime35(model, mlp, world59["lvix"]), credit48={"industry": 1.1, "stock": 1.3 * 1.2})
    s = world59["prices"]["T0"]
    f59 = dd._predict_v59(model, "stock", s, mlp, "X")
    f58 = dd._predict_v58(model, "stock", s, mlp, "X")
    assert np.allclose(f59["p"], f58["p"], equal_nan=True) and np.allclose(f59["q"], f58["q"])       # 같은 c̃·g·h 면 58판 계산과 같다


def test_snapshot_ip_only_when_trend_is_down(world59):
    m = world59["prices"]["SPY"]
    tight = _credit(m.index, 0.8)                                                                      # 스프레드가 좁아도(58판이면 h 꺼짐) 추세가 꺾이면 건다
    dn, up = _mlp_trend(m, True), _mlp_trend(m, False)
    on = _snap_m(world59, dn, tight)
    assert on["status"] == "ok" and on["model"]["lab_version"] == "desk-engine-lab/v59"
    assert on["model"]["industrial"]["mult"] == {"industry": 1.0, "stock": 1.2} and on["model"]["industrial"]["trend_down"] == 1.0
    off = _snap_m(world59, up, _credit(m.index, 1.5))
    assert off["model"]["industrial"]["mult"] == {"industry": 1.0, "stock": 1.0} and off["model"]["industrial"]["trend_down"] == 0.0   # 스프레드가 넓어도 시장이 위면 1
    assert "credit48" not in world59["model"] and "regime35" not in world59["model"]                  # 받은 모형을 바꾸지 않는다
    assert _dd63(on) > _dd63(_snap_m(world59, dn, tight, ip=None))                                     # 추세가 꺾인 날 산업 생산이 줄면 종목 낙폭 확률이 오른다
    assert _dd63(off) == pytest.approx(_dd63(_snap_m(world59, up, _credit(m.index, 1.5), ip=None)))  # 시장이 위면 산업 생산과 무관
    html = desk_page.render_body({"snap": on})
    assert "59판 모형으로 읽는 중" in html and "58판 모형으로 읽는 중" not in html
